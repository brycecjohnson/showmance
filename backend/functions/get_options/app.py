"""GET /options/{code}?cuisine={id or "any"} — Nearby places as a list.

For solo mode. Unlike the deck, a list isn't used up: places that were swiped or
saved before still appear, and saved ones are marked. See docs/specs/solo-mode.md.
"""

from shared import places
from shared.dynamo import get_item, query_gsi1
from shared.response import success, error, not_found, server_error, unavailable
from shared.selection import best_first, suitable_cards
from shared.validation import (
    get_path_param, get_partner_id, get_query_param, is_valid_room_code, is_member,
    VALID_CUISINES,
)

PHOTO_COUNT = 10  # cost control: only the best places get a photo


def handler(event, context):
    code = get_path_param(event, "code")
    if not code or not is_valid_room_code(code):
        return error("Invalid room code. Expected format: EATS-XXXXXX")

    member_id = get_partner_id(event)
    if not member_id:
        return error("Missing X-Partner-Id header")

    cuisine = get_query_param(event, "cuisine")
    if cuisine != places.ANY_CUISINE and cuisine not in VALID_CUISINES:
        return error("Unknown cuisine")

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

        found = places.search_nearby(
            origin["lat"], origin["lng"], radius_m, [cuisine]
        )[cuisine]
        if found is None:
            return unavailable()

        options = best_first(suitable_cards(found, origin, radius_m, price_levels))
        places.add_photos(options[:PHOTO_COUNT])

        saved = {m["place_id"] for m in query_gsi1(f"ROOM#{code}#MATCHES#restaurant")}
        return success({
            "options": [
                {**places.public_card(c), "saved": c["place_id"] in saved}
                for c in options
            ],
        })

    except places.PlacesUnavailable as e:
        print(f"Error listing options: {e}")
        return unavailable()
    except Exception as e:
        print(f"Error listing options: {e}")
        return server_error("Failed to load restaurants")
