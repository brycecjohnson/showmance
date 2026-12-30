"""GET /cards/{code} — Build the restaurant swipe deck.

Pipeline:
1. Load room (must have a location) + all members' cuisine preferences
2. Pick cuisines: intersection of members' likes, falling back to the
   union, falling back to a generic spread
3. Search them a few at a time (cost control), one cached nearby search per
   cuisine (geohash-bucketed, 24h TTL), moving on to the next few only once
   the member has no cards left from the earlier ones
4. Merge + dedupe by place_id
5. Drop places anyone's dislikes rule out, filter by room price levels,
   exclude places this member already swiped or already holds (?exclude=)
6. Rank (rating blended with distance) and return a batch of 20 with photos
"""

import hashlib

from shared.dynamo import get_item, query_pk
from shared.response import success, error, not_found, server_error
from shared.validation import (
    get_path_param, get_partner_id, get_query_param, is_valid_room_code, is_member,
    VALID_CUISINES,
)
from shared import places

BATCH_SIZE = 20
CUISINES_PER_ROUND = 6  # cost control: cuisines searched before checking for cards
# Default spread when nobody has liked cuisines yet
DEFAULT_CUISINES = ["pizza", "mexican", "burgers", "sushi", "italian", "bbq"]


def handler(event, context):
    code = get_path_param(event, "code")
    if not code or not is_valid_room_code(code):
        return error("Invalid room code. Expected format: EATS-XXXX")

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

        # Work through the cuisines a round at a time until one has cards left
        pool = []
        searched = 0
        while not pool and searched < len(cuisine_ids):
            round_ids = cuisine_ids[searched:searched + CUISINES_PER_ROUND]
            searched += len(round_ids)
            pool = [
                c for c in _search(round_ids, origin, radius_m)
                if c["place_id"] not in skip_ids
                and _within_budget(c, price_levels)
                # Match dislikes on the raw Places API types, not the display
                # "cuisines" labels — those are capped to 3 entries for the
                # card UI, so a disliked type on a place with 4+ types could
                # be truncated off before a label-based filter ever saw it.
                and not c["_types"] & disliked_types
            ]

        # Rank: rating first, gently penalized by distance
        pool.sort(key=_score, reverse=True)

        batch = pool[:BATCH_SIZE]

        # Resolve photos only for the cards we actually return (cached per photo);
        # strip internal fields before they reach the frontend
        for card in batch:
            photo_name = card.pop("_photo_name", None)
            if photo_name:
                card["photo_url"] = places.resolve_photo_url(photo_name)
            card.pop("_types", None)

        return success({
            "cards": batch,
            "has_more": len(pool) > BATCH_SIZE or searched < len(cuisine_ids),
        })

    except Exception as e:
        print(f"Error building deck: {e}")
        return server_error("Failed to load restaurants")


def _search(cuisine_ids: list[str], origin: dict, radius_m: int) -> list[dict]:
    """One cached nearby search per cuisine, merged and deduped by place_id."""
    seen: dict[str, dict] = {}
    for cuisine_id in cuisine_ids:
        for place in places.nearby_search(
            origin["lat"], origin["lng"], radius_m, cuisine_id
        ):
            card = places.extract_card(place, origin["lat"], origin["lng"])
            if card and card["place_id"] not in seen:
                seen[card["place_id"]] = card
    return list(seen.values())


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
