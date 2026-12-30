"""Match list, visited flow, tonight's pick, live details."""

import shared.places as places
from conftest import load_handler, make_event, body_of, google_place, PHOTO_URL
from test_swipes import swipe


def make_match(code, member_a, member_b, place_id="place-1"):
    swipe(code, member_a, place_id, "right")
    swipe(code, member_b, place_id, "right")


def test_get_matches_shape_and_distance(located_room, google):
    code, member_a, member_b = located_room
    make_match(code, member_a, member_b)

    handler = load_handler("get_matches")
    data = body_of(handler(make_event(path_params={"code": code}, member_id=member_a), None))

    assert data["count"] == 1
    match = data["matches"][0]
    assert match["place_id"] == "place-1"
    assert match["name"] == "Terra Rossa"
    assert match["rating"] == 4.6
    assert match["price_level"] == 3
    assert match["visited"] is False
    assert match["distance_mi"] is not None
    assert match["distance_mi"] < 1
    assert match["photo_url"] == PHOTO_URL
    assert match["photo_credits"] == [
        {"name": "Ana Photographer", "url": "https://maps.google.com/maps/contrib/1"},
    ]


def test_update_match_visited_roundtrip(located_room, google):
    code, member_a, member_b = located_room
    make_match(code, member_a, member_b)

    update = load_handler("update_match")
    resp = update(
        make_event(body={"visited": True},
                   path_params={"code": code, "place_id": "place-1"},
                   member_id=member_a),
        None,
    )
    assert resp["statusCode"] == 200
    assert body_of(resp)["visited"] is True

    get_matches = load_handler("get_matches")
    data = body_of(get_matches(make_event(path_params={"code": code}, member_id=member_a), None))
    assert data["matches"][0]["visited"] is True
    assert data["matches"][0]["visited_at"]

    resp = update(
        make_event(body={"visited": False},
                   path_params={"code": code, "place_id": "place-1"},
                   member_id=member_a),
        None,
    )
    assert body_of(resp)["visited"] is False


def test_tonights_pick_skips_visited(located_room, google):
    code, member_a, member_b = located_room
    make_match(code, member_a, member_b, "place-1")
    make_match(code, member_a, member_b, "place-2")

    update = load_handler("update_match")
    update(make_event(body={"visited": True},
                      path_params={"code": code, "place_id": "place-1"},
                      member_id=member_a), None)

    pick_handler = load_handler("tonights_pick")
    data = body_of(pick_handler(make_event(path_params={"code": code}, member_id=member_a), None))
    assert data["match"]["place_id"] == "place-2"

    update(make_event(body={"visited": True},
                      path_params={"code": code, "place_id": "place-2"},
                      member_id=member_a), None)
    resp = pick_handler(make_event(path_params={"code": code}, member_id=member_a), None)
    assert resp["statusCode"] == 404


def get_matches(code, member_id, query=None):
    return load_handler("get_matches")(
        make_event(path_params={"code": code}, member_id=member_id, query=query), None)


def test_summary_makes_no_google_calls(located_room, google):
    code, member_a, member_b = located_room
    make_match(code, member_a, member_b)

    data = body_of(get_matches(code, member_a, {"summary": "1"}))

    assert google == []
    assert data["matches"][0]["place_id"] == "place-1"
    assert data["matches"][0]["visited"] is False
    assert data["matches"][0]["matched_at"]
    assert "name" not in data["matches"][0]


def test_no_matches_makes_no_google_calls(located_room, google):
    code, member_a, _b = located_room
    assert body_of(get_matches(code, member_a))["matches"] == []
    assert google == []


def test_visited_matches_use_no_photos(located_room, google):
    code, member_a, member_b = located_room
    make_match(code, member_a, member_b)
    load_handler("update_match")(
        make_event(body={"visited": True},
                   path_params={"code": code, "place_id": "place-1"},
                   member_id=member_a), None)

    match = body_of(get_matches(code, member_a))["matches"][0]
    assert match["name"] == "Terra Rossa"
    assert match["photo_url"] is None
    assert not [u for u in google if "/media" in u]


def test_outage_is_an_error_not_an_empty_list(located_room, monkeypatch):
    code, member_a, member_b = located_room
    make_match(code, member_a, member_b)
    monkeypatch.setattr(places, "_http_json", lambda *a, **k: None)

    assert get_matches(code, member_a)["statusCode"] == 503
    pick = load_handler("tonights_pick")(
        make_event(path_params={"code": code}, member_id=member_a), None)
    assert pick["statusCode"] == 503


def test_one_missing_place_does_not_hide_the_others(located_room, monkeypatch):
    code, member_a, member_b = located_room
    make_match(code, member_a, member_b, "place-1")
    make_match(code, member_a, member_b, "place-gone")

    def fake_http(url, **_k):
        if "/media" in url:
            return {"photoUri": PHOTO_URL}
        return None if url.endswith("place-gone") else google_place("place-1")

    monkeypatch.setattr(places, "_http_json", fake_http)

    matches = {m["place_id"]: m for m in body_of(get_matches(code, member_a))["matches"]}
    assert matches["place-1"]["name"] == "Terra Rossa"
    assert matches["place-gone"]["name"] == "Details unavailable"
    assert "place-gone" in matches["place-gone"]["maps_url"]
    assert set(matches["place-1"]) - {"lat", "lng"} == set(matches["place-gone"])
