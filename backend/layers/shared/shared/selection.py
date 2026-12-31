"""Which places suit a room, and in what order. Used by the deck and solo lists."""

from typing import Iterable

from shared.places import extract_card, haversine_miles

METERS_PER_MILE = 1609.344


def suitable_cards(found: list[dict], origin: dict, radius_m: int,
                   price_levels: set) -> list[dict]:
    """Cards for the places Google found that fit the room's radius and budget."""
    cards = (extract_card(place, origin) for place in found)
    return [
        c for c in cards
        if c and _within_radius(c, origin, radius_m) and _within_budget(c, price_levels)
    ]


def best_first(cards: Iterable[dict]) -> list[dict]:
    """Rating first, gently penalized by distance."""
    return sorted(cards, key=_score, reverse=True)


def _within_radius(card: dict, origin: dict, radius_m: int) -> bool:
    """Google should already respect the radius; this makes it a guarantee."""
    if card["lat"] is None or card["lng"] is None:
        return True
    miles = haversine_miles(origin["lat"], origin["lng"], card["lat"], card["lng"])
    return miles * METERS_PER_MILE <= radius_m * 1.01  # rounding differences


def _within_budget(card: dict, price_levels: set) -> bool:
    """Unknown prices pass, and so do free places: $0 is within any budget."""
    return (
        not price_levels
        or card["price_level"] in (None, 0)
        or card["price_level"] in price_levels
    )


def _score(card: dict) -> float:
    """Rating blended with proximity; unknown-rating places sink."""
    rating = card.get("rating") or 0
    distance = card.get("distance_mi")
    penalty = 0.15 * distance if distance is not None else 0.5
    return rating - penalty
