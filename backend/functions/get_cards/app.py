"""GET /cards/{code} — Build the restaurant swipe deck.

Pipeline:
1. Load room (must have a location) + all members' cuisine preferences
2. Pick cuisines: intersection of members' likes, falling back to the
   union, falling back to a generic spread
3. Leave out cuisines this member has finished, going by the place IDs that
   earlier searches returned
4. Search the rest a few at a time (cost control), live, moving on to the next
   few only if the member has no cards left from those
5. Drop places outside the radius or budget, or that everyone's dislikes rule
   out, and ones this member already swiped or already holds (?exclude=)
6. Rank (rating blended with distance) and return a batch of 20 with photos

If a search fails and there are no cards to show, the reply is an error, never
an empty deck: "no restaurants left" must not be how an outage looks.
"""

import hashlib
import json
import time

from shared.dynamo import get_item, put_item, query_pk
from shared.response import success, error, not_found, server_error, unavailable
from shared.validation import (
    get_path_param, get_partner_id, get_query_param, is_valid_room_code, is_member,
    VALID_CUISINES,
)
from shared import places

BATCH_SIZE = 20
METERS_PER_MILE = 1609.344
CUISINES_PER_ROUND = 6  # cost control: cuisines searched before checking for cards
SEEN_TTL = 24 * 3600  # how long a search's place IDs stand in for searching again
# Default spread when nobody has liked cuisines yet
DEFAULT_CUISINES = ["pizza", "mexican", "burgers", "sushi", "italian", "bbq"]


def handler(event, context):
    code = get_path_param(event, "code")
    if not code or not is_valid_room_code(code):
        return error("Invalid room code. Expected format: EATS-XXXXXX")

    member_id = get_partner_id(event)
    if not member_id:
        return error("Missing X-Partner-Id header")

    try:
        room = get_item(f"ROOM#{code}", "METADATA")
        if not room:
            return not_found(f"Room {code} not found")

        if not is_member(room, member_id):
            return error("You are not a member of this room", status_code=403)

        origin = places.parse_stored_location(room.get("location"))
        if not origin:
            return error("Room has no location set", status_code=409)

        radius_m = int(room.get("radius_m", 8047))
        price_levels = {int(p) for p in room.get("price_levels", [])}

        cuisine_ids, disliked = _choose_cuisines(code)
        disliked_types = _types_for(disliked)

        # Skip what this member already swiped, plus what their phone says it
        # is holding or has just dismissed (that swipe may still be saving)
        swiped_item = get_item(f"ROOM#{code}", f"SWIPED#restaurant#{member_id}")
        skip_ids = set(swiped_item.get("swiped_ids", [])) if swiped_item else set()
        skip_ids |= set((get_query_param(event, "exclude") or "").split(","))

        # Place IDs each cuisine's last search returned. IDs are the one thing
        # Google lets us keep, and enough to tell when a cuisine is used up.
        seen_key = _seen_key(origin, radius_m, price_levels, disliked)
        seen = _load_seen(code, seen_key)
        remaining = [
            c for c in cuisine_ids if c not in seen or set(seen[c]) - skip_ids
        ]

        pool = {}
        failed = False
        while not pool and remaining and not failed:
            round_ids = remaining[:CUISINES_PER_ROUND]
            remaining = remaining[CUISINES_PER_ROUND:]
            results = places.search_nearby(
                origin["lat"], origin["lng"], radius_m, round_ids
            )
            for cuisine_id, found in results.items():
                if found is None:
                    failed = True
                    continue
                cards = [
                    c for c in (places.extract_card(p, origin) for p in found)
                    if c and _within_radius(c, origin, radius_m)
                    and _within_budget(c, price_levels)
                    # Match dislikes on the raw Places API types, not the display
                    # "cuisines" labels, which are capped to 3 for the card UI
                    and not c["_types"] & disliked_types
                ]
                seen[cuisine_id] = [c["place_id"] for c in cards]
                pool.update(
                    {c["place_id"]: c for c in cards if c["place_id"] not in skip_ids}
                )
            _save_seen(code, seen_key, seen)

        if failed and not pool:
            return unavailable()

        # Rank: rating first, gently penalized by distance
        ranked = sorted(pool.values(), key=_score, reverse=True)
        batch = ranked[:BATCH_SIZE]
        places.add_photos(batch)

        return success({
            "cards": [places.public_card(c) for c in batch],
            "has_more": len(ranked) > BATCH_SIZE or bool(remaining) or failed,
        })

    except places.PlacesUnavailable as e:
        print(f"Error building deck: {e}")
        return unavailable()
    except Exception as e:
        print(f"Error building deck: {e}")
        return server_error("Failed to load restaurants")


def _seen_key(origin: dict, radius_m: int, price_levels: set, disliked: set) -> str:
    """Identifies the settings that decide which places a search can return."""
    settings = [origin["lat"], origin["lng"], radius_m,
                sorted(price_levels), sorted(disliked)]
    return "SEEN#" + hashlib.sha256(json.dumps(settings).encode()).hexdigest()[:16]


def _load_seen(code: str, seen_key: str) -> dict[str, list[str]]:
    item = get_item(f"ROOM#{code}", seen_key)
    # DynamoDB can take days to remove expired items
    if not item or int(item["ttl"]) < time.time():
        return {}
    return item["place_ids"]


def _save_seen(code: str, seen_key: str, seen: dict[str, list[str]]) -> None:
    put_item({
        "PK": f"ROOM#{code}",
        "SK": seen_key,
        "place_ids": seen,
        "ttl": int(time.time()) + SEEN_TTL,
    })


def _within_radius(card: dict, origin: dict, radius_m: int) -> bool:
    """Google should already respect the radius; this makes it a guarantee."""
    if card["lat"] is None or card["lng"] is None:
        return True
    miles = places.haversine_miles(origin["lat"], origin["lng"], card["lat"], card["lng"])
    return miles * METERS_PER_MILE <= radius_m * 1.01  # rounding differences


def _within_budget(card: dict, price_levels: set) -> bool:
    """Unknown prices pass, and so do free places: $0 is within any budget."""
    return (
        not price_levels
        or card["price_level"] in (None, 0)
        or card["price_level"] in price_levels
    )


def _choose_cuisines(code: str) -> tuple[list[str], set]:
    """Pick cuisine groups from members' preferences.

    Returns (cuisine ids in search order, cuisines disliked by every member).
    """
    prefs_items = query_pk(f"ROOM#{code}", sk_prefix="PREFS#")

    likes = [set(p.get("cuisines_liked", [])) & VALID_CUISINES for p in prefs_items]
    dislikes = [set(p.get("cuisines_disliked", [])) & VALID_CUISINES for p in prefs_items]
    likes = [s for s in likes if s]

    if likes:
        overlap = set.intersection(*likes)
        chosen = overlap if overlap else set.union(*likes)
    else:
        chosen = set()

    # Unanimous dislikes are excluded from results (and never searched)
    disliked_by_all = set.intersection(*dislikes) if dislikes else set()
    chosen -= disliked_by_all

    if not chosen:
        chosen = set(DEFAULT_CUISINES) - disliked_by_all

    # Mixed order rather than alphabetical, so early decks aren't always BBQ
    # and breakfast. Keyed on the room so that both partners work through the
    # cuisines in the same order and can match on the same places.
    def room_order(cuisine_id: str) -> str:
        return hashlib.sha256(f"{code}:{cuisine_id}".encode()).hexdigest()

    return sorted(chosen, key=room_order), disliked_by_all


def _types_for(cuisine_ids: set) -> set:
    """Raw Places API types produced by the given cuisine ids."""
    types = set()
    for cuisine_id in cuisine_ids:
        types.update(places.CUISINE_PLACE_TYPES.get(cuisine_id, []))
    return types


def _score(card: dict) -> float:
    """Rating blended with proximity; unknown-rating places sink."""
    rating = card.get("rating") or 0
    distance = card.get("distance_mi")
    penalty = 0.15 * distance if distance is not None else 0.5
    return rating - penalty
