"""POST /rooms/{code}/leave — Leave a room and free the member's slot.

Matches stay with the room. The member's tastes are removed so they no longer
shape the deck, and their old swipes stop counting towards new matches (see
record_swipe). Coming back means joining again with the room code.
"""

from botocore.exceptions import ClientError

from shared.dynamo import delete_item, get_item, update_item
from shared.response import success, error, not_found, server_error
from shared.validation import (
    get_path_param, get_partner_id, is_valid_room_code, is_member,
)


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

        # The condition keeps a double tap from freeing two slots
        try:
            update_item(
                pk=f"ROOM#{code}",
                sk="METADATA",
                update_expr="REMOVE members.#pid SET member_count = member_count - :one",
                expr_values={":one": 1},
                expr_names={"#pid": member_id},
                condition_expr="attribute_exists(members.#pid)",
            )
        except ClientError as e:
            if e.response["Error"]["Code"] != "ConditionalCheckFailedException":
                raise

        delete_item(f"ROOM#{code}", f"PREFS#{member_id}")

        return success({"message": "Left room", "room_code": code})

    except Exception as e:
        print(f"Error leaving room: {e}")
        return server_error("Failed to leave room")
