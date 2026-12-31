"""Solo mode: pick a cuisine, get a list. See docs/specs/solo-mode.md."""

import json

import pytest

import shared.places as places
from conftest import PHOTO_URL, body_of, google_place, load_handler, make_event


@pytest.fixture()
def solo(table):
    """A solo room in Austin with a $ to $$$ budget and a 1-mile radius."""
    made = body_of(load_handler("create_room")(make_event(body={"solo": True}), None))
    code, me = made["room_code"], made["partner_id"]
    load_handler("set_location")(
        make_event(body={"lat": 30.2672, "lng": -97.7431, "radius_m": 1609},
                   path_params={"code": code}, member_id=me), None)
    load_handler("save_preferences")(
        make_event(body={"cuisines_liked": [], "cuisines_disliked": [],
                         "price_levels": [1, 2, 3]},
                   path_params={"code": code}, member_id=me), None)
    return code, me


def get_options(code, member_id, cuisine="thai"):
    return load_handler("get_options")(
        make_event(path_params={"code": code}, member_id=member_id,
                   query={"cuisine": cuisine} if cuisine else None), None)


def stub_search(monkeypatch, found):
    """Google finds these places. Returns the searches and photos requested."""
    searches, photos = [], []

    def fake_http(url, method="GET", body=None, headers=None):
        if "searchNearby" in url:
            searches.append(body["includedTypes"])
            return None if found is None else {"places": found}
        photos.append(url)
        return {"photoUri": PHOTO_URL}

    monkeypatch.setattr(places, "_http_json", fake_http)
    return searches, photos


def test_lists_what_fits_best_first(solo, monkeypatch):
    searches, _photos = stub_search(monkeypatch, [
        google_place("good", rating=4.2),
        google_place("best", rating=4.8),
        google_place("too-far", rating=5.0, lat=30.3106),
        google_place("too-dear", rating=5.0, price="PRICE_LEVEL_VERY_EXPENSIVE"),
    ])
    options = body_of(get_options(*solo))["options"]

    assert [o["place_id"] for o in options] == ["best", "good"]
    assert searches == [["thai_restaurant"]]
    assert options[0]["photo_url"] == PHOTO_URL
    assert options[0]["photo_credits"][0]["name"] == "Ana Photographer"
    assert not [k for k in options[0] if k.startswith("_")]


def test_anything_is_a_single_search(solo, monkeypatch):
    searches, _photos = stub_search(monkeypatch, [google_place("one")])
    assert len(body_of(get_options(*solo, "any"))["options"]) == 1
    assert searches == [["restaurant"]]


def test_only_the_ten_best_get_photos(solo, monkeypatch):
    _searches, photos = stub_search(
        monkeypatch, [google_place(f"place-{i}", rating=3 + i / 20) for i in range(20)])
    options = body_of(get_options(*solo))["options"]
    assert len(options) == 20
    assert len(photos) == 10
    assert [bool(o["photo_url"]) for o in options] == [True] * 10 + [False] * 10


def test_saved_places_stay_listed_and_marked(solo, monkeypatch):
    code, me = solo
    stub_search(monkeypatch, [google_place("place-1"), google_place("place-2")])
    load_handler("record_swipe")(
        make_event(body={"room_code": code, "place_id": "place-1", "direction": "right"},
                   member_id=me), None)

    saved = {o["place_id"]: o["saved"] for o in body_of(get_options(code, me))["options"]}
    assert saved == {"place-1": True, "place-2": False}


def test_nothing_found_and_outage_are_different(solo, monkeypatch):
    stub_search(monkeypatch, [])
    resp = get_options(*solo)
    assert resp["statusCode"] == 200 and body_of(resp)["options"] == []

    stub_search(monkeypatch, None)
    assert get_options(*solo)["statusCode"] == 503

    monkeypatch.setitem(places.MONTHLY_LIMITS, "search", 0)
    searches, _photos = stub_search(monkeypatch, [google_place("place-1")])
    assert get_options(*solo)["statusCode"] == 503
    assert searches == []


def test_validation(solo, room, monkeypatch):
    searches, _photos = stub_search(monkeypatch, [])
    code, me = solo
    assert get_options(code, me, "haggis")["statusCode"] == 400
    assert get_options(code, me, None)["statusCode"] == 400
    assert get_options(code, "intruder")["statusCode"] == 403
    assert get_options("EATS-ZZZZZZ", me)["statusCode"] == 404
    couple, member_a, _b = room  # has no location yet
    assert get_options(couple, member_a)["statusCode"] == 409
    assert searches == []


def test_stores_no_restaurant_data(solo, google, table):
    assert body_of(get_options(*solo))["options"][0]["name"] == "Terra Rossa"
    stored = json.dumps(table.scan()["Items"], default=str)
    for forbidden in ("Terra Rossa", "Congress", PHOTO_URL, "secret-name"):
        assert forbidden not in stored
