"""What we may store, and what we may spend. See docs/specs/first-deploy.md."""

import json

import shared.dynamo as dynamo
import shared.places as places
from conftest import PHOTO_URL, body_of, load_handler, make_event
from test_cards import get_cards, save_prefs, searches
from test_matches import get_matches, make_match


def test_no_restaurant_data_is_ever_stored(located_room, google, table):
    """R1: a whole swipe-to-match run leaves only place IDs behind."""
    code, member_a, member_b = located_room
    save_prefs(code, member_a, ["thai"])
    save_prefs(code, member_b, ["thai"])
    assert body_of(get_cards(code, member_a))["cards"][0]["name"] == "Terra Rossa"
    make_match(code, member_a, member_b)
    assert body_of(get_matches(code, member_a))["matches"][0]["name"] == "Terra Rossa"
    load_handler("tonights_pick")(
        make_event(path_params={"code": code}, member_id=member_a), None)

    stored = json.dumps(table.scan()["Items"], default=str)
    assert "place-1" in stored
    for forbidden in ("Terra Rossa", "4.6", "Congress", PHOTO_URL, "secret-name",
                      "Ana Photographer", "30.2663", "EXPENSIVE"):
        assert forbidden not in stored, f"{forbidden} was stored"


def test_searches_stop_at_the_monthly_limit(located_room, google, monkeypatch):
    code, member_a, member_b = located_room
    save_prefs(code, member_a, ["thai"])
    save_prefs(code, member_b, ["thai"])
    monkeypatch.setitem(places.MONTHLY_LIMITS, "search", 2)

    assert get_cards(code, member_a)["statusCode"] == 200
    assert get_cards(code, member_a)["statusCode"] == 200
    assert get_cards(code, member_a)["statusCode"] == 503
    assert searches(google) == 2


def test_cards_still_work_when_photos_run_out(located_room, google, monkeypatch):
    code, member_a, member_b = located_room
    save_prefs(code, member_a, ["thai"])
    save_prefs(code, member_b, ["thai"])
    monkeypatch.setitem(places.MONTHLY_LIMITS, "photo", 0)

    cards = body_of(get_cards(code, member_a))["cards"]
    assert cards[0]["name"] == "Terra Rossa"
    assert cards[0]["photo_url"] is None
    assert not [u for u in google if "/media" in u]


def test_details_and_geocoding_are_limited_too(located_room, google, monkeypatch):
    code, member_a, member_b = located_room
    make_match(code, member_a, member_b)
    monkeypatch.setitem(places.MONTHLY_LIMITS, "details", 0)
    monkeypatch.setitem(places.MONTHLY_LIMITS, "geocode", 0)

    assert get_matches(code, member_a)["statusCode"] == 503
    resp = load_handler("set_location")(
        make_event(body={"address": "austin", "radius_m": 8047},
                   path_params={"code": code}, member_id=member_a), None)
    assert resp["statusCode"] == 503
    assert google == []


def test_counter_never_passes_its_limit(table):
    def add(n):
        return dynamo.add_within_limit("USAGE#T", "2026-12", "photo", n, 10)

    assert [add(6), add(6), add(4), add(1)] == [True, False, True, False]
    assert table.get_item(Key={"PK": "USAGE#T", "SK": "2026-12"})["Item"]["photo"] == 10


def test_limits_stay_under_the_free_allowance():
    free = {"search": 1000, "details": 1000, "photo": 1000, "geocode": 10000}
    assert places.MONTHLY_LIMITS.keys() == free.keys()
    assert all(places.MONTHLY_LIMITS[k] < free[k] for k in free)
