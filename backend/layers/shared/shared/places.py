"""Google Places API (New) client.

What Google allows us to keep (see docs/specs/first-deploy.md): place IDs, and
nothing else that this module returns. Names, ratings, prices and photos are
fetched when a screen needs them and must never be written to the database.
There is deliberately no cache here.

Cost control:
  - Every request declares a field mask (fields determine the billing SKU)
  - Calls are counted per month and refused just under the free allowance
"""

import json
import math
import os
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone
from typing import Callable, Optional
from urllib.error import HTTPError, URLError
from urllib.parse import quote, urlencode
from urllib.request import Request, urlopen

from shared.dynamo import add_within_limit

PLACES_BASE_URL = "https://places.googleapis.com/v1"
GEOCODE_URL = "https://maps.googleapis.com/maps/api/geocode/json"

# Calls allowed per calendar month, just under Google's free allowance for each
# price group (1,000 / 1,000 / 1,000 / 10,000 as of 2026-12-30).
MONTHLY_LIMITS = {
    "search": 950,
    "details": 950,
    "photo": 950,
    "geocode": 9500,
}

MAX_PARALLEL_CALLS = 10

PHOTO_MAX_WIDTH_PX = 640

# Requested fields determine the price. Rating, price level and opening hours put
# both of these in the Enterprise group; the other fields then cost nothing extra.
NEARBY_FIELD_MASK = ",".join([
    "places.id",
    "places.displayName",
    "places.types",
    "places.location",
    "places.rating",
    "places.userRatingCount",
    "places.priceLevel",
    "places.photos",
    "places.shortFormattedAddress",
    "places.currentOpeningHours.openNow",
    "places.googleMapsUri",
    "places.attributions",
])

DETAILS_FIELD_MASK = ",".join([
    "id",
    "displayName",
    "types",
    "location",
    "rating",
    "userRatingCount",
    "priceLevel",
    "photos",
    "shortFormattedAddress",
    "googleMapsUri",
    "attributions",
])

# Cuisine ids (must match frontend CUISINES) -> Places API (New) place types.
# All checked against Table A of Google's place types on 2026-12-30. An
# unrecognized type makes searchNearby return 400.
CUISINE_PLACE_TYPES: dict[str, list[str]] = {
    "italian": ["italian_restaurant"],
    "mexican": ["mexican_restaurant"],
    "chinese": ["chinese_restaurant"],
    "sushi": ["sushi_restaurant", "japanese_restaurant"],
    "thai": ["thai_restaurant"],
    "indian": ["indian_restaurant"],
    "pizza": ["pizza_restaurant"],
    "burgers": ["hamburger_restaurant", "american_restaurant"],
    "bbq": ["barbecue_restaurant"],
    "mediterranean": ["mediterranean_restaurant", "greek_restaurant", "middle_eastern_restaurant"],
    "korean": ["korean_restaurant"],
    "vietnamese": ["vietnamese_restaurant"],
    "seafood": ["seafood_restaurant"],
    "breakfast": ["breakfast_restaurant", "brunch_restaurant"],
    "steakhouse": ["steak_house"],
    "ramen": ["ramen_restaurant"],
    "vegetarian": ["vegetarian_restaurant", "vegan_restaurant"],
    "cafe": ["cafe", "bakery", "coffee_shop"],
    "wings": ["bar_and_grill", "pub"],
    "dessert": ["dessert_shop", "ice_cream_shop"],
}

# Stands for "any kind of food" in a search, at the price of one call
ANY_CUISINE = "any"

# Reverse map: place type -> display tag shown on cards
TYPE_DISPLAY_NAMES = {
    "italian_restaurant": "Italian",
    "mexican_restaurant": "Mexican",
    "chinese_restaurant": "Chinese",
    "sushi_restaurant": "Sushi",
    "japanese_restaurant": "Japanese",
    "thai_restaurant": "Thai",
    "indian_restaurant": "Indian",
    "pizza_restaurant": "Pizza",
    "hamburger_restaurant": "Burgers",
    "american_restaurant": "American",
    "barbecue_restaurant": "BBQ",
    "mediterranean_restaurant": "Mediterranean",
    "greek_restaurant": "Greek",
    "middle_eastern_restaurant": "Middle Eastern",
    "korean_restaurant": "Korean",
    "vietnamese_restaurant": "Vietnamese",
    "seafood_restaurant": "Seafood",
    "breakfast_restaurant": "Breakfast",
    "brunch_restaurant": "Brunch",
    "steak_house": "Steakhouse",
    "ramen_restaurant": "Ramen",
    "vegetarian_restaurant": "Vegetarian",
    "vegan_restaurant": "Vegan",
    "cafe": "Café",
    "bakery": "Bakery",
    "coffee_shop": "Coffee",
    "bar_and_grill": "Bar & Grill",
    "pub": "Pub",
    "dessert_shop": "Dessert",
    "ice_cream_shop": "Ice Cream",
    "restaurant": "Restaurant",
}

PRICE_LEVEL_VALUES = {
    "PRICE_LEVEL_FREE": 0,
    "PRICE_LEVEL_INEXPENSIVE": 1,
    "PRICE_LEVEL_MODERATE": 2,
    "PRICE_LEVEL_EXPENSIVE": 3,
    "PRICE_LEVEL_VERY_EXPENSIVE": 4,
}


class PlacesUnavailable(Exception):
    """Google could not answer, or this month's allowance is used up."""


def _get_api_key() -> str:
    return os.environ.get("GOOGLE_API_KEY", "")


# --- Geometry helpers -------------------------------------------------------

def haversine_miles(lat1: float, lng1: float, lat2: float, lng2: float) -> float:
    """Great-circle distance in miles."""
    r = 3958.8
    p1, p2 = math.radians(lat1), math.radians(lat2)
    dp = math.radians(lat2 - lat1)
    dl = math.radians(lng2 - lng1)
    h = math.sin(dp / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2
    return 2 * r * math.asin(math.sqrt(h))


# --- HTTP and spending limit --------------------------------------------------

def _http_json(url: str, method: str = "GET", body: Optional[dict] = None,
               headers: Optional[dict] = None) -> Optional[dict]:
    """Single choke point for all Google HTTP calls (stubbed in tests)."""
    data = json.dumps(body).encode() if body is not None else None
    req = Request(url, data=data, method=method,
                  headers={"Accept": "application/json", **(headers or {})})
    if body is not None:
        req.add_header("Content-Type", "application/json")
    try:
        with urlopen(req, timeout=8) as resp:
            return json.loads(resp.read().decode())
    except (HTTPError, URLError, TimeoutError, json.JSONDecodeError) as e:
        print(f"Google API request failed: {e}")
        return None


def _reserve(kind: str, calls: int) -> None:
    """Count calls before making them; raise if they would pass the limit."""
    if not _get_api_key():
        raise PlacesUnavailable("No Google API key is configured")
    # Google bills by calendar month in Pacific time. A fixed offset is at most
    # an hour out in summer, which the gap below the free allowance absorbs.
    month = (datetime.now(timezone.utc) - timedelta(hours=8)).strftime("%Y-%m")
    if not add_within_limit("USAGE#GOOGLE", month, kind, calls, MONTHLY_LIMITS[kind]):
        raise PlacesUnavailable(f"Monthly limit reached for Google {kind} calls")


def _in_parallel(fetch: Callable, keys: list) -> dict:
    """{key: fetch(key)}, running several requests at once."""
    if not keys:
        return {}
    with ThreadPoolExecutor(max_workers=MAX_PARALLEL_CALLS) as pool:
        return dict(zip(keys, pool.map(fetch, keys)))


def _places_headers(field_mask: str) -> dict:
    return {"X-Goog-Api-Key": _get_api_key(), "X-Goog-FieldMask": field_mask}


# --- Public API -------------------------------------------------------------

def search_nearby(lat: float, lng: float, radius_m: int,
                  cuisine_ids: list[str]) -> dict[str, Optional[list[dict]]]:
    """Search each cuisine around a point: {cuisine_id: places}.

    A cuisine whose search failed maps to None, so that callers can tell an
    outage from a neighborhood without that food.
    """
    _reserve("search", len(cuisine_ids))

    def fetch(cuisine_id):
        resp = _http_json(
            f"{PLACES_BASE_URL}/places:searchNearby",
            method="POST",
            body={
                "includedTypes": (
                    ["restaurant"] if cuisine_id == ANY_CUISINE
                    else CUISINE_PLACE_TYPES[cuisine_id]
                ),
                "maxResultCount": 20,
                "locationRestriction": {
                    "circle": {
                        "center": {"latitude": lat, "longitude": lng},
                        "radius": float(radius_m),
                    }
                },
            },
            headers=_places_headers(NEARBY_FIELD_MASK),
        )
        return None if resp is None else resp.get("places", [])

    return _in_parallel(fetch, cuisine_ids)


def get_details(place_ids: list[str]) -> dict[str, Optional[dict]]:
    """Current details for each place: {place_id: place, or None if it failed}."""
    if not place_ids:
        return {}
    _reserve("details", len(place_ids))
    return _in_parallel(
        lambda place_id: _http_json(
            f"{PLACES_BASE_URL}/places/{quote(place_id, safe='')}",
            headers=_places_headers(DETAILS_FIELD_MASK),
        ),
        place_ids,
    )


def add_photos(cards: list[dict]) -> None:
    """Fill in photo_url on cards from extract_card.

    Photos are a nicety: cards stay usable without them, so running out of
    allowance or a failed request leaves photo_url empty instead of raising.
    """
    names = list({c["_photo_name"] for c in cards if c.get("_photo_name")})
    if not names:
        return
    try:
        _reserve("photo", len(names))
    except PlacesUnavailable as e:
        print(f"Skipping photos: {e}")
        return

    def fetch(photo_name):
        # skipHttpRedirect makes Google return JSON instead of a redirect
        resp = _http_json(
            f"{PLACES_BASE_URL}/{photo_name}/media"
            f"?maxWidthPx={PHOTO_MAX_WIDTH_PX}&skipHttpRedirect=true",
            headers={"X-Goog-Api-Key": _get_api_key()},
        )
        return (resp or {}).get("photoUri")

    urls = _in_parallel(fetch, names)
    for card in cards:
        card["photo_url"] = urls.get(card.get("_photo_name"))


def geocode(address: str) -> Optional[dict]:
    """Address -> {lat, lng, label}, or None if there is no such address."""
    _reserve("geocode", 1)
    resp = _http_json(
        f"{GEOCODE_URL}?{urlencode({'address': address, 'key': _get_api_key()})}"
    )
    # A rejected key also arrives as a normal reply, with an error status
    status = (resp or {}).get("status")
    if status == "ZERO_RESULTS":
        return None
    if status != "OK" or not resp.get("results"):
        raise PlacesUnavailable(f"Geocoding failed: {status}")
    top = resp["results"][0]
    loc = top["geometry"]["location"]
    return {
        "lat": loc["lat"],
        "lng": loc["lng"],
        "label": top.get("formatted_address", address),
    }


def parse_stored_location(stored) -> Optional[dict]:
    """Convert a room's stored location (string/Decimal coords) to floats."""
    if not stored:
        return None
    try:
        return {
            "lat": float(stored["lat"]),
            "lng": float(stored["lng"]),
            "label": stored.get("label", ""),
        }
    except (KeyError, TypeError, ValueError):
        return None


def _credits(entries: Optional[list], name_key: str, url_key: str) -> list[dict]:
    """Google's attribution lists, as [{name, url}] for display."""
    credits = []
    for entry in entries or []:
        name, url = entry.get(name_key), entry.get(url_key)
        if name:
            # Google sends some of these links without the "https:"
            credits.append({"name": name, "url": f"https:{url}" if (url or "").startswith("//") else url})
    return credits


def extract_card(place: dict, origin: Optional[dict]) -> Optional[dict]:
    """Convert a Places API (New) place into the frontend RestaurantCard shape.

    Photo resolution is deferred — the caller decides which cards are worth
    a photo call (cost control).
    """
    place_id = place.get("id")
    name = (place.get("displayName") or {}).get("text")
    if not place_id or not name:
        return None

    location = place.get("location") or {}
    lat = location.get("latitude")
    lng = location.get("longitude")
    distance = (
        round(haversine_miles(origin["lat"], origin["lng"], lat, lng), 1)
        if origin and lat is not None and lng is not None
        else None
    )

    cuisines = []
    for t in place.get("types", []):
        label = TYPE_DISPLAY_NAMES.get(t)
        if label and label not in cuisines and label != "Restaurant":
            cuisines.append(label)
    if not cuisines:
        cuisines = ["Restaurant"]

    photo = (place.get("photos") or [{}])[0]
    open_now = ((place.get("currentOpeningHours") or {}).get("openNow"))

    card = {
        "place_id": place_id,
        "name": name,
        "photo_url": None,  # filled in by add_photos
        "photo_credits": _credits(photo.get("authorAttributions"), "displayName", "uri"),
        "provider_credits": _credits(place.get("attributions"), "provider", "providerUri"),
        "cuisines": cuisines[:3],
        "rating": float(place.get("rating") or 0),
        "rating_count": int(place.get("userRatingCount") or 0),
        "price_level": PRICE_LEVEL_VALUES.get(place.get("priceLevel")),
        "address": place.get("shortFormattedAddress", ""),
        "lat": lat,
        "lng": lng,
        "distance_mi": distance,
        "maps_url": place.get("googleMapsUri"),
        "_photo_name": photo.get("name"),
        # Full, untruncated place types for server-side filtering (e.g.
        # dislike matching) — "cuisines" above is display-only and capped
        # to 3 labels, so filters must not key off it. Stripped before the
        # card reaches the frontend, same as _photo_name.
        "_types": set(place.get("types", [])),
    }
    if open_now is not None:
        card["open_now"] = bool(open_now)
    return card


def public_card(card: dict) -> dict:
    """The card without the fields that only the server uses."""
    return {k: v for k, v in card.items() if not k.startswith("_")}
