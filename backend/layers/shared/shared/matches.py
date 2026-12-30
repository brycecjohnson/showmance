"""Helpers for shaping MATCH items into API responses.

A stored match is a place ID plus our own dates. Everything a person sees about
the restaurant is looked up when they ask, because Google does not allow storing it.
"""

from typing import Optional

from shared import places


def describe_matches(items: list[dict], origin: Optional[dict]) -> list[dict]:
    """Add current restaurant details to stored matches.

    Raises PlacesUnavailable if none could be looked up. If only some fail, those
    keep their place in the list with a link to Google Maps.
    """
    if not items:
        return []

    details = places.get_details([item["place_id"] for item in items])
    if not any(details.values()):
        raise places.PlacesUnavailable("No match details could be loaded")

    cards = {}
    for place_id, place in details.items():
        card = places.extract_card(place, origin) if place else None
        if card:
            cards[place_id] = card

    # Visited places are history, so they don't use up the photo allowance
    places.add_photos([
        cards[item["place_id"]] for item in items
        if item["place_id"] in cards and not item.get("visited")
    ])
    return [_to_response(item, cards.get(item["place_id"])) for item in items]


def match_summary(item: dict) -> dict:
    """The part of a match that needs no lookup."""
    return {
        "place_id": item["place_id"],
        "matched_at": item.get("matched_at", ""),
        "visited": bool(item.get("visited", False)),
        "visited_at": item.get("visited_at"),
    }


def _to_response(item: dict, card: Optional[dict]) -> dict:
    if card is None:
        card = {
            "name": "Details unavailable",
            "photo_url": None,
            "photo_credits": [],
            "provider_credits": [],
            "rating": 0,
            "rating_count": 0,
            "price_level": None,
            "cuisines": [],
            "address": "",
            "distance_mi": None,
            "maps_url": "https://www.google.com/maps/search/?api=1&query=restaurant"
                        f"&query_place_id={item['place_id']}",
        }
    return {**places.public_card(card), **match_summary(item)}
