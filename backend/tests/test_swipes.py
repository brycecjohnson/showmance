"""Swipe recording and group-ready match detection."""

from conftest import load_handler, make_event, body_of

def swipe(code, member_id, place_id, direction):
    handler = load_handler("record_swipe")
    body = {
        "room_code": code,
        "place_id": place_id,
        "direction": direction,
    }
    return handler(make_event(body=body, member_id=member_id), None)


def test_couple_match_requires_both_right(room, table):
    code, member_a, member_b = room

    resp = body_of(swipe(code, member_a, "place-1", "right"))
    assert resp["matched"] is False

    resp = body_of(swipe(code, member_b, "place-1", "right"))
    assert resp["matched"] is True

    match = table.get_item(Key={"PK": f"ROOM#{code}", "SK": "MATCH#restaurant#place-1"})["Item"]
    assert match["GSI1PK"] == f"ROOM#{code}#MATCHES#restaurant"
    assert match["visited"] is False


def test_left_swipes_never_match(room, table):
    code, member_a, member_b = room

    swipe(code, member_a, "place-2", "right")
    resp = body_of(swipe(code, member_b, "place-2", "left"))
    assert resp["matched"] is False

    item = table.get_item(Key={"PK": f"ROOM#{code}", "SK": "MATCH#restaurant#place-2"})
    assert "Item" not in item


def test_solo_right_swipe_auto_matches(table):
    create = load_handler("create_room")
    data = body_of(create(make_event(body={"solo": True}), None))
    code, member = data["room_code"], data["partner_id"]

    resp = body_of(swipe(code, member, "place-3", "right"))
    assert resp["matched"] is True


def test_couples_room_does_not_auto_match_before_partner_joins(table):
    # A couples room (is_solo=False) where only the creator has joined yet
    # (member_count == 1) must NOT behave like a solo room — there's no
    # partner to mutually agree with.
    create = load_handler("create_room")
    data = body_of(create(make_event(body={}), None))
    code, member_a = data["room_code"], data["partner_id"]

    resp = body_of(swipe(code, member_a, "place-lonely", "right"))
    assert resp["matched"] is False

    # Once the partner joins and also swipes right, it matches normally
    join = load_handler("join_room")
    member_b = body_of(join(make_event(path_params={"code": code}), None))["partner_id"]
    resp = body_of(swipe(code, member_b, "place-lonely", "right"))
    assert resp["matched"] is True


def test_swiped_set_accumulates(room, table):
    code, member_a, _b = room

    swipe(code, member_a, "place-4", "left")
    swipe(code, member_a, "place-5", "right")

    item = table.get_item(Key={"PK": f"ROOM#{code}", "SK": f"SWIPED#restaurant#{member_a}"})["Item"]
    assert item["swiped_ids"] == {"place-4", "place-5"}


def test_swipe_validation(room):
    code, member_a, _b = room
    handler = load_handler("record_swipe")

    resp = handler(make_event(body={"room_code": code, "place_id": "p", "direction": "up"},
                              member_id=member_a), None)
    assert resp["statusCode"] == 400

    resp = handler(make_event(body={"room_code": code, "direction": "right"},
                              member_id=member_a), None)
    assert resp["statusCode"] == 400

    resp = swipe(code, "intruder", "place-6", "right")
    assert resp["statusCode"] == 403


def test_resending_a_swipe_keeps_the_match_as_it_was(room, table):
    code, member_a, member_b = room
    swipe(code, member_a, "place-1", "right")
    swipe(code, member_b, "place-1", "right")
    key = {"PK": f"ROOM#{code}", "SK": "MATCH#restaurant#place-1"}
    load_handler("update_match")(
        make_event(body={"visited": True},
                   path_params={"code": code, "place_id": "place-1"},
                   member_id=member_a), None)
    before = table.get_item(Key=key)["Item"]

    resp = body_of(swipe(code, member_b, "place-1", "right"))

    assert resp["matched"] is True
    after = table.get_item(Key=key)["Item"]
    assert after == before
    assert after["visited"] is True
