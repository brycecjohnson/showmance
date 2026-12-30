"""Location endpoint: GPS coords, server-side geocoding, validation."""

import shared.places as places
from conftest import load_handler, make_event, body_of


def test_set_location_with_coords(room):
    code, member_a, _b = room
    set_location = load_handler("set_location")
    get_room = load_handler("get_room")

    resp = set_location(
        make_event(
            body={"lat": 30.25, "lng": -97.75, "radius_m": 4828},
            path_params={"code": code},
            member_id=member_a,
        ),
        None,
    )
    assert resp["statusCode"] == 200
    data = body_of(resp)
    assert data["location"] == {"lat": 30.25, "lng": -97.75, "label": "Current location"}
    assert data["radius_m"] == 4828

    # get_room returns floats, not stored strings
    room_data = body_of(get_room(make_event(path_params={"code": code}, member_id=member_a), None))
    assert room_data["location"]["lat"] == 30.25
    assert isinstance(room_data["location"]["lat"], float)
    assert room_data["radius_m"] == 4828


def test_radius_only_edit_preserves_a_passed_through_label(room, monkeypatch):
    # Simulates the frontend's radius-only-edit path: it resends the room's
    # existing (possibly geocoded) label alongside unchanged coordinates so
    # the backend doesn't default it back to "Current location".
    code, member_a, _b = room
    set_location = load_handler("set_location")

    monkeypatch.setattr(places, "_http_json", lambda url, **k: {
        "status": "OK",
        "results": [{
            "geometry": {"location": {"lat": 30.24, "lng": -97.755}},
            "formatted_address": "South Congress, Austin, TX",
        }],
    })
    set_location(
        make_event(
            body={"address": "south congress austin", "radius_m": 8047},
            path_params={"code": code},
            member_id=member_a,
        ),
        None,
    )

    resp = set_location(
        make_event(
            body={"lat": 30.24, "lng": -97.755, "label": "South Congress, Austin, TX",
                  "radius_m": 4828},
            path_params={"code": code},
            member_id=member_a,
        ),
        None,
    )
    assert body_of(resp)["location"]["label"] == "South Congress, Austin, TX"


def test_lat_lng_without_label_still_defaults(room):
    code, member_a, _b = room
    set_location = load_handler("set_location")

    resp = set_location(
        make_event(
            body={"lat": 30.25, "lng": -97.75, "radius_m": 4828},
            path_params={"code": code},
            member_id=member_a,
        ),
        None,
    )
    assert body_of(resp)["location"]["label"] == "Current location"


def test_set_location_with_address_geocodes(room, monkeypatch):
    code, member_a, _b = room
    set_location = load_handler("set_location")

    def fake_http(url, **kwargs):
        assert "maps.googleapis.com" in url
        return {
            "status": "OK",
            "results": [{
                "geometry": {"location": {"lat": 30.24, "lng": -97.755}},
                "formatted_address": "S Congress Ave, Austin, TX, USA",
            }],
        }

    monkeypatch.setattr(places, "_http_json", fake_http)

    resp = set_location(
        make_event(
            body={"address": "south congress austin", "radius_m": 8047},
            path_params={"code": code},
            member_id=member_a,
        ),
        None,
    )
    assert resp["statusCode"] == 200
    data = body_of(resp)
    assert data["location"]["label"] == "S Congress Ave, Austin, TX, USA"
    assert data["location"]["lat"] == 30.24


def test_geocode_failure_returns_422(room, monkeypatch):
    code, member_a, _b = room
    set_location = load_handler("set_location")
    monkeypatch.setattr(places, "_http_json", lambda url, **k: {"status": "ZERO_RESULTS"})

    resp = set_location(
        make_event(
            body={"address": "xyzzy nowhere", "radius_m": 8047},
            path_params={"code": code},
            member_id=member_a,
        ),
        None,
    )
    assert resp["statusCode"] == 422


def test_address_lookup_outage_is_not_a_bad_address(room, monkeypatch):
    code, member_a, _b = room
    event = make_event(body={"address": "austin", "radius_m": 8047},
                       path_params={"code": code}, member_id=member_a)
    # No reply at all, and a reply that rejects the key
    for reply in (None, {"status": "REQUEST_DENIED"}):
        monkeypatch.setattr(places, "_http_json", lambda url, **k: reply)
        assert load_handler("set_location")(event, None)["statusCode"] == 503


def test_set_location_validation(room):
    code, member_a, _b = room
    set_location = load_handler("set_location")

    # Bad radius
    resp = set_location(
        make_event(body={"lat": 1, "lng": 2, "radius_m": 10},
                   path_params={"code": code}, member_id=member_a),
        None,
    )
    assert resp["statusCode"] == 400

    # Neither coords nor address
    resp = set_location(
        make_event(body={"radius_m": 8047},
                   path_params={"code": code}, member_id=member_a),
        None,
    )
    assert resp["statusCode"] == 400

    # Out-of-bounds coords
    resp = set_location(
        make_event(body={"lat": 91, "lng": 0, "radius_m": 8047},
                   path_params={"code": code}, member_id=member_a),
        None,
    )
    assert resp["statusCode"] == 400

    # Non-member
    resp = set_location(
        make_event(body={"lat": 1, "lng": 2, "radius_m": 8047},
                   path_params={"code": code}, member_id="intruder"),
        None,
    )
    assert resp["statusCode"] == 403
