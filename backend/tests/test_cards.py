"""Deck builder: nearby search stubs, dedupe, filters, ranking, caching."""

import shared.places as places
from conftest import load_handler, make_event, body_of


def fake_place(place_id, name, types, rating=4.5, count=500, price="PRICE_LEVEL_MODERATE",
               lat=30.2660, lng=-97.7430, photo=True):
    p = {
        "id": place_id,
        "displayName": {"text": name},
        "types": types + ["restaurant"],
        "location": {"latitude": lat, "longitude": lng},
        "rating": rating,
        "userRatingCount": count,
        "priceLevel": price,
        "shortFormattedAddress": f"{name} St, Austin, TX",
        "currentOpeningHours": {"openNow": True},
    }
    if photo:
        p["photos"] = [{"name": f"places/{place_id}/photos/abc"}]
    return p


NEARBY_RESPONSES = {
    "thai_restaurant": [
        fake_place("p-thai-1", "Bangkok Alley", ["thai_restaurant"], rating=4.7),
        fake_place("p-shared", "Fusion House", ["thai_restaurant", "sushi_restaurant"], rating=4.2),
        fake_place("p-thai-expensive", "Thai Royale", ["thai_restaurant"],
                   rating=4.9, price="PRICE_LEVEL_VERY_EXPENSIVE"),
        # 5 distinct types before the "restaurant" fake_place() always appends
        # -> extract_card's display "cuisines" truncates to 3 labels, dropping
        # "ramen_restaurant". A label-based dislike filter would miss this.
        fake_place("p-thai-many-types", "Noodle Empire",
                   ["thai_restaurant", "vietnamese_restaurant", "korean_restaurant",
                    "ramen_restaurant"], rating=4.6),
        fake_place("p-thai-free", "Free Samples Thai", ["thai_restaurant"],
                   rating=4.0, price="PRICE_LEVEL_FREE"),
    ],
    "sushi_restaurant": [
        fake_place("p-sushi-1", "Kaiyo", ["sushi_restaurant"], rating=4.8),
        fake_place("p-shared", "Fusion House", ["thai_restaurant", "sushi_restaurant"], rating=4.2),
    ],
}


def install_google_stub(monkeypatch, counters=None):
    counters = counters if counters is not None else {}

    def fake_http(url, method="GET", body=None, headers=None):
        counters.setdefault("calls", []).append(url)
        if "searchNearby" in url:
            included = body["includedTypes"]
            out = []
            seen = set()
            for t in included:
                for p in NEARBY_RESPONSES.get(t, []):
                    if p["id"] not in seen:
                        seen.add(p["id"])
                        out.append(p)
            return {"places": out}
        if "/media" in url:
            return {"photoUri": "https://lh3.googleusercontent.com/photo123"}
        return None

    monkeypatch.setattr(places, "_http_json", fake_http)
    return counters


def save_prefs(code, member_id, liked, disliked=None, prices=None):
    handler = load_handler("save_preferences")
    body = {"cuisines_liked": liked, "cuisines_disliked": disliked or []}
    if prices is not None:
        body["price_levels"] = prices
    handler(make_event(body=body, path_params={"code": code}, member_id=member_id), None)


def get_cards(code, member_id):
    handler = load_handler("get_cards")
    return handler(make_event(path_params={"code": code}, member_id=member_id), None)


def test_deck_requires_location(room):
    code, member_a, _b = room
    resp = get_cards(code, member_a)
    assert resp["statusCode"] == 409


def test_deck_merges_dedupes_and_ranks(located_room, monkeypatch):
    code, member_a, member_b = located_room
    install_google_stub(monkeypatch)

    # Overlap: thai. Union would add sushi; intersection wins.
    save_prefs(code, member_a, ["thai", "sushi"])
    save_prefs(code, member_b, ["thai"])

    data = body_of(get_cards(code, member_a))
    ids = [c["place_id"] for c in data["cards"]]

    # Only thai group searched (intersection) — sushi-only places absent
    assert "p-thai-1" in ids
    assert "p-sushi-1" not in ids
    assert ids.count("p-shared") == 1  # deduped

    # Ranked by score: Thai Royale 4.9 > Bangkok Alley 4.7 (same distance)
    assert ids.index("p-thai-expensive") < ids.index("p-thai-1")

    # Card shape
    card = data["cards"][0]
    assert card["photo_url"] == "https://lh3.googleusercontent.com/photo123"
    assert card["distance_mi"] is not None
    assert card["open_now"] is True
    assert "_photo_name" not in card
    assert "Thai" in data["cards"][0]["cuisines"] or "Sushi" in data["cards"][0]["cuisines"]


def test_union_when_no_overlap(located_room, monkeypatch):
    code, member_a, member_b = located_room
    install_google_stub(monkeypatch)

    save_prefs(code, member_a, ["thai"])
    save_prefs(code, member_b, ["sushi"])

    data = body_of(get_cards(code, member_a))
    ids = {c["place_id"] for c in data["cards"]}
    assert "p-thai-1" in ids and "p-sushi-1" in ids


def test_price_filter(located_room, monkeypatch):
    code, member_a, member_b = located_room
    install_google_stub(monkeypatch)

    save_prefs(code, member_a, ["thai"], prices=[1, 2])
    save_prefs(code, member_b, ["thai"])

    data = body_of(get_cards(code, member_a))
    ids = {c["place_id"] for c in data["cards"]}
    assert "p-thai-expensive" not in ids  # $$$$ filtered by [1,2]
    assert "p-thai-1" in ids


def test_swiped_places_excluded(located_room, monkeypatch):
    code, member_a, member_b = located_room
    install_google_stub(monkeypatch)
    save_prefs(code, member_a, ["thai"])
    save_prefs(code, member_b, ["thai"])

    swipe = load_handler("record_swipe")
    swipe(make_event(body={"room_code": code, "place_id": "p-thai-1",
                           "direction": "left", "name": "Bangkok Alley"},
                     member_id=member_a), None)

    data = body_of(get_cards(code, member_a))
    ids = {c["place_id"] for c in data["cards"]}
    assert "p-thai-1" not in ids

    # ...but the other member still sees it
    data_b = body_of(get_cards(code, member_b))
    ids_b = {c["place_id"] for c in data_b["cards"]}
    assert "p-thai-1" in ids_b


def searches(calls):
    return sum(1 for u in calls if "searchNearby" in u)


def test_finished_cuisines_are_not_searched_again(located_room, google):
    code, member_a, member_b = located_room
    save_prefs(code, member_a, ["thai"])
    save_prefs(code, member_b, ["thai"])

    assert len(body_of(get_cards(code, member_a))["cards"]) == 1
    swipe_left(code, member_a, "place-1")
    assert searches(google) == 1

    # Nothing left for this member, which the stored place IDs already show
    data = body_of(get_cards(code, member_a))
    assert data == {"cards": [], "has_more": False}
    assert searches(google) == 1

    # The partner hasn't swiped, so for them it is searched live
    assert len(body_of(get_cards(code, member_b))["cards"]) == 1
    assert searches(google) == 2


def test_changing_the_radius_searches_again(located_room, google):
    code, member_a, member_b = located_room
    save_prefs(code, member_a, ["thai"])
    save_prefs(code, member_b, ["thai"])
    get_cards(code, member_a)
    swipe_left(code, member_a, "place-1")
    load_handler("set_location")(
        make_event(body={"lat": 30.2672, "lng": -97.7431, "radius_m": 16093},
                   path_params={"code": code}, member_id=member_a), None)

    get_cards(code, member_a)
    assert searches(google) == 2


def test_nothing_outside_the_radius(located_room, monkeypatch):
    code, member_a, member_b = located_room
    save_prefs(code, member_a, ["thai"])
    save_prefs(code, member_b, ["thai"])
    load_handler("set_location")(
        make_event(body={"lat": 30.2672, "lng": -97.7431, "radius_m": 1609},
                   path_params={"code": code}, member_id=member_a), None)
    requests = []

    def fake_http(url, method="GET", body=None, headers=None):
        if "searchNearby" in url:
            requests.append(body["locationRestriction"]["circle"])
            return {"places": [
                fake_place("p-near", "Near", ["thai_restaurant"], photo=False),
                fake_place("p-far", "Far", ["thai_restaurant"], lat=30.3106, photo=False),
            ]}

    monkeypatch.setattr(places, "_http_json", fake_http)
    cards = body_of(get_cards(code, member_a))["cards"]
    assert [c["place_id"] for c in cards] == ["p-near"]
    # Searched around the room's exact spot, not a shared grid square
    assert requests == [
        {"center": {"latitude": 30.2672, "longitude": -97.7431}, "radius": 1609.0},
    ]


def test_outage_is_an_error_not_an_empty_deck(located_room, monkeypatch):
    code, member_a, member_b = located_room
    everything = list(places.CUISINE_PLACE_TYPES)
    save_prefs(code, member_a, everything)
    save_prefs(code, member_b, everything)
    calls = []
    monkeypatch.setattr(places, "_http_json", lambda url, **k: calls.append(url))

    assert get_cards(code, member_a)["statusCode"] == 503
    assert len(calls) == 6  # gives up after one round


def test_missing_key_is_an_error_and_calls_nothing(located_room, google, monkeypatch):
    code, member_a, _b = located_room
    monkeypatch.setenv("GOOGLE_API_KEY", "")
    assert get_cards(code, member_a)["statusCode"] == 503
    assert google == []


def test_partial_outage_shows_what_it_found(located_room, monkeypatch):
    code, member_a, member_b = located_room
    save_prefs(code, member_a, ["thai", "sushi"])
    save_prefs(code, member_b, ["thai", "sushi"])

    def fake_http(url, method="GET", body=None, headers=None):
        if "searchNearby" in url and "thai_restaurant" in body["includedTypes"]:
            return {"places": [fake_place("p-one", "One", ["thai_restaurant"], photo=False)]}

    monkeypatch.setattr(places, "_http_json", fake_http)
    data = body_of(get_cards(code, member_a))
    assert [c["place_id"] for c in data["cards"]] == ["p-one"]
    assert data["has_more"] is True  # sushi still has to be tried

    swipe_left(code, member_a, "p-one")
    assert get_cards(code, member_a)["statusCode"] == 503


def test_dislike_filter_uses_full_type_set_not_truncated_labels(located_room, monkeypatch):
    code, member_a, member_b = located_room
    install_google_stub(monkeypatch)

    # Both like thai and both dislike ramen (dislikes require unanimity —
    # see _choose_cuisines). "Noodle Empire" is typed
    # thai+vietnamese+korean+ramen (4 types) — extract_card's display
    # "cuisines" only keeps the first 3, dropping ramen_restaurant, so a
    # label-based filter would let it through. Type-based filtering must not.
    save_prefs(code, member_a, ["thai"], disliked=["ramen"])
    save_prefs(code, member_b, ["thai"], disliked=["ramen"])

    data = body_of(get_cards(code, member_a))
    ids = {c["place_id"] for c in data["cards"]}
    assert "p-thai-many-types" not in ids
    # Sanity: places without the disliked type still show up
    assert "p-thai-1" in ids


def test_free_places_pass_any_price_filter(located_room, monkeypatch):
    code, member_a, member_b = located_room
    install_google_stub(monkeypatch)

    # Cheapest tier only — a $0 (free) place should still be included,
    # since "budget" filters mean "at most this much", not "exactly this".
    save_prefs(code, member_a, ["thai"], prices=[1])
    save_prefs(code, member_b, ["thai"])

    data = body_of(get_cards(code, member_a))
    ids = {c["place_id"] for c in data["cards"]}
    assert "p-thai-free" in ids
    assert "p-thai-expensive" not in ids  # $$$$ correctly still filtered


def install_one_place_per_cuisine(monkeypatch):
    """Stub Google with one restaurant per cuisine; returns cuisines searched."""
    cuisine_for = {types[0]: c for c, types in places.CUISINE_PLACE_TYPES.items()}
    searched = []

    def fake_http(url, method="GET", body=None, headers=None):
        if "searchNearby" in url:
            cuisine = cuisine_for[body["includedTypes"][0]]
            searched.append(cuisine)
            return {"places": [fake_place(f"p-{cuisine}", cuisine, body["includedTypes"])]}
        return {"photoUri": "https://lh3.googleusercontent.com/photo123"}

    monkeypatch.setattr(places, "_http_json", fake_http)
    return searched


def swipe_left(code, member_id, place_id):
    load_handler("record_swipe")(
        make_event(body={"room_code": code, "place_id": place_id, "direction": "left"},
                   member_id=member_id), None)


def test_every_liked_cuisine_is_reached(located_room, monkeypatch):
    code, member_a, member_b = located_room
    searched = install_one_place_per_cuisine(monkeypatch)
    everything = list(places.CUISINE_PLACE_TYPES)
    save_prefs(code, member_a, everything)
    save_prefs(code, member_b, everything)

    shown = []
    deck = body_of(get_cards(code, member_a))
    assert len(searched) == 6  # cost control: only the first round so far

    while deck["cards"]:
        assert len(shown) < len(everything), "deck never ends"
        shown += [c["place_id"] for c in deck["cards"]]
        assert deck["has_more"] is (len(shown) < len(everything))
        for card in deck["cards"]:
            swipe_left(code, member_a, card["place_id"])
        deck = body_of(get_cards(code, member_a))

    assert sorted(shown) == sorted(f"p-{c}" for c in everything)
    assert deck["has_more"] is False


def test_partners_search_cuisines_in_the_same_mixed_order(located_room, monkeypatch):
    code, member_a, member_b = located_room
    install_one_place_per_cuisine(monkeypatch)
    everything = list(places.CUISINE_PLACE_TYPES)
    save_prefs(code, member_a, everything)
    save_prefs(code, member_b, everything)

    first_a = {c["place_id"] for c in body_of(get_cards(code, member_a))["cards"]}
    first_b = {c["place_id"] for c in body_of(get_cards(code, member_b))["cards"]}
    assert first_a == first_b

    # Order varies by room instead of always starting at the top of the alphabet
    load_handler("get_cards")
    from conftest import _module_cache
    app = _module_cache["get_cards"]
    orders = set()
    for other in ("EATS-AAAA", "EATS-BBBB", "EATS-CCCC"):
        monkeypatch.setattr(app, "query_pk", lambda *_a, **_k: [{"cuisines_liked": everything}])
        orders.add(tuple(app._choose_cuisines(other)[0]))
    assert len(orders) == 3
    assert tuple(sorted(everything)) not in orders


def test_excluded_places_are_skipped_and_move_on_to_more_cuisines(located_room, monkeypatch):
    code, member_a, member_b = located_room
    searched = install_one_place_per_cuisine(monkeypatch)
    liked = list(places.CUISINE_PLACE_TYPES)[:7]
    save_prefs(code, member_a, liked)
    save_prefs(code, member_b, liked)

    first = [c["place_id"] for c in body_of(get_cards(code, member_a))["cards"]]
    assert len(first) == 6

    # None of these swipes have been saved, but the phone already has the cards
    resp = load_handler("get_cards")(
        make_event(path_params={"code": code}, member_id=member_a,
                   query={"exclude": ",".join(first)}), None)
    data = body_of(resp)
    assert len(data["cards"]) == 1
    assert data["cards"][0]["place_id"] not in first
    assert data["has_more"] is False
    assert sorted(searched) == sorted(liked)
