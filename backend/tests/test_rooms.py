"""Room lifecycle: create, join, capacity, membership, get_room shape."""

from conftest import load_handler, make_event, body_of


def test_create_room_returns_eats_code_and_member(table):
    handler = load_handler("create_room")
    resp = handler(make_event(body={}), None)
    assert resp["statusCode"] == 201

    data = body_of(resp)
    assert data["room_code"].startswith("EATS-")
    assert len(data["room_code"]) == len("EATS-XXXXXX")
    assert data["partner_id"]

    item = table.get_item(Key={"PK": f"ROOM#{data['room_code']}", "SK": "METADATA"})["Item"]
    assert item["member_count"] == 1
    assert item["max_members"] == 2
    assert data["partner_id"] in item["members"]
    assert item["location"] is None


def test_join_room_fills_and_rejects_third(room):
    code, _a, _b = room
    join = load_handler("join_room")

    resp = join(make_event(path_params={"code": code}), None)
    assert resp["statusCode"] == 409


def test_solo_room_rejects_join(table):
    create = load_handler("create_room")
    join = load_handler("join_room")

    code = body_of(create(make_event(body={"solo": True}), None))["room_code"]
    resp = join(make_event(path_params={"code": code}), None)
    assert resp["statusCode"] == 409


def test_join_missing_room_404(table):
    join = load_handler("join_room")
    resp = join(make_event(path_params={"code": "EATS-ZZZZZZ"}), None)
    assert resp["statusCode"] == 404


def test_get_room_membership_and_shape(room):
    code, member_a, member_b = room
    get_room = load_handler("get_room")

    resp = get_room(make_event(path_params={"code": code}, member_id=member_a), None)
    assert resp["statusCode"] == 200
    data = body_of(resp)
    assert data["partner_number"] == 1
    assert data["other_partner_joined"] is True
    assert data["location"] is None
    assert data["radius_m"] == 8047
    assert data["price_levels"] == []

    data_b = body_of(get_room(make_event(path_params={"code": code}, member_id=member_b), None))
    assert data_b["partner_number"] == 2

    # Non-member is rejected
    resp = get_room(make_event(path_params={"code": code}, member_id="intruder"), None)
    assert resp["statusCode"] == 403


def test_invalid_room_code_format(table):
    get_room = load_handler("get_room")
    resp = get_room(make_event(path_params={"code": "SHOW-AAAA"}, member_id="x"), None)
    assert resp["statusCode"] == 400


def call(function, code, member_id=None, body=None):
    return load_handler(function)(
        make_event(body=body, path_params={"code": code}, member_id=member_id), None)


def swipe_right(code, member_id, place_id="place-1"):
    return body_of(load_handler("record_swipe")(
        make_event(body={"room_code": code, "place_id": place_id, "direction": "right",
                         "name": "Kaiyo"}, member_id=member_id), None))


def test_leaving_frees_the_slot(room, table):
    code, member_a, member_b = room
    assert call("join_room", code).get("statusCode") == 409

    assert call("leave_room", code, member_a)["statusCode"] == 200
    assert call("get_room", code, member_a)["statusCode"] == 403
    assert body_of(call("get_room", code, member_b))["other_partner_joined"] is False

    rejoined = call("join_room", code)
    assert rejoined["statusCode"] == 200
    # Takes the free number instead of doubling up with the remaining partner
    new_id = body_of(rejoined)["partner_id"]
    assert body_of(call("get_room", code, new_id))["partner_number"] == 1
    assert body_of(call("get_room", code, member_b))["partner_number"] == 2
    assert call("join_room", code)["statusCode"] == 409


def test_leaving_twice_frees_only_one_slot(room, table):
    code, member_a, _b = room
    call("leave_room", code, member_a)
    assert call("leave_room", code, member_a)["statusCode"] == 403
    item = table.get_item(Key={"PK": f"ROOM#{code}", "SK": "METADATA"})["Item"]
    assert item["member_count"] == 1


def test_racing_leaves_free_only_one_slot(room, table, monkeypatch):
    """Two taps that both read the room before either has left."""
    code, member_a, _b = room
    load_handler("leave_room")
    from conftest import _module_cache
    app = _module_cache["leave_room"]
    before = app.get_item(f"ROOM#{code}", "METADATA")
    monkeypatch.setattr(app, "get_item", lambda *_: before)

    assert call("leave_room", code, member_a)["statusCode"] == 200
    assert call("leave_room", code, member_a)["statusCode"] == 200
    item = table.get_item(Key={"PK": f"ROOM#{code}", "SK": "METADATA"})["Item"]
    assert item["member_count"] == 1


def test_only_members_can_leave(room, table):
    code, _a, _b = room
    assert call("leave_room", code, "intruder")["statusCode"] == 403
    assert call("leave_room", code)["statusCode"] == 400
    assert call("leave_room", "EATS-ZZZZZZ", "intruder")["statusCode"] == 404
    assert call("join_room", code)["statusCode"] == 409


def test_solo_owner_can_come_back(table):
    data = body_of(load_handler("create_room")(make_event(body={"solo": True}), None))
    code = data["room_code"]
    call("leave_room", code, data["partner_id"])
    assert call("join_room", code)["statusCode"] == 200
    assert call("join_room", code)["statusCode"] == 409


def test_leaving_removes_tastes(room, table):
    code, member_a, _b = room
    call("save_preferences", code, member_a, {"cuisines_liked": ["thai"]})
    call("leave_room", code, member_a)
    assert "Item" not in table.get_item(Key={"PK": f"ROOM#{code}", "SK": f"PREFS#{member_a}"})


def test_former_members_swipes_do_not_make_matches(room):
    code, member_a, member_b = room
    swipe_right(code, member_a)
    call("leave_room", code, member_a)
    new_id = body_of(call("join_room", code))["partner_id"]

    assert swipe_right(code, member_b)["matched"] is False
    assert swipe_right(code, new_id)["matched"] is True


def test_onboarding_complete_is_per_member(room):
    code, member_a, member_b = room
    # A budget-only save is not a finished setup
    call("save_preferences", code, member_a, {"price_levels": [1]})
    assert body_of(call("get_room", code, member_a))["onboarding_complete"] is False
    call("save_preferences", code, member_a, {"cuisines_liked": []})
    assert body_of(call("get_room", code, member_a))["onboarding_complete"] is True
    assert body_of(call("get_room", code, member_b))["onboarding_complete"] is False
