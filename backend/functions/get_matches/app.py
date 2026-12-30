"""GET /matches/{code} — Get all matches for a room, newest first.

Restaurant details are looked up on every call. With ?summary=1 the reply holds
only place IDs, dates and visited state, and costs no Google calls.
"""

from shared.dynamo import get_item, query_gsi1
from shared.response import success, error, not_found, server_error, unavailable
from shared.validation import (
    get_path_param, get_partner_id, get_query_param, is_valid_room_code, is_member,
)
from shared import places
from shared.matches import describe_matches, match_summary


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

        items = query_gsi1(f"ROOM#{code}#MATCHES#restaurant", scan_forward=False)

        if get_query_param(event, "summary"):
            matches = [match_summary(item) for item in items]
        else:
            origin = places.parse_stored_location(room.get("location"))
            matches = describe_matches(items, origin)

        return success({
            "room_code": code,
            "matches": matches,
            "count": len(matches),
        })

    except places.PlacesUnavailable as e:
        print(f"Error getting matches: {e}")
        return unavailable()
    except Exception as e:
        print(f"Error getting matches: {e}")
        return server_error("Failed to get matches")
