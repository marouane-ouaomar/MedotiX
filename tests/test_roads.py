"""The map, order form and planner share the same directed street distances."""

from fastapi.testclient import TestClient

from medotix.locations import FACILITIES, HOSPITALS, SYSTEMS, ZONES, road_km, routes
from medotix.main import app
from medotix.network import diagram
from scripts.build_routes import meters


def test_distances_and_geometry():
    data = routes()
    for origin in [*FACILITIES, *ZONES]:
        assert set(data["km"][origin]) == set(HOSPITALS) - {origin}
        for destination, km in data["km"][origin].items():
            assert 0 < km < 70
            if origin not in FACILITIES:
                continue
            path = data["lines"][origin][destination]
            assert meters(FACILITIES[origin][3:5], path[0]) < 150
            assert meters(FACILITIES[destination][3:5], path[-1]) < 150
            distance = sum(meters(a, b) for a, b in zip(path, path[1:]))
            assert round(distance / 1000, 2) == km
    assert road_km("A", "B") != road_km("B", "A")


def test_sites_and_services():
    assert len(HOSPITALS) == 16
    assert len({FACILITIES[k][2] for k in HOSPITALS}) == 5
    assert [len(group) for group in SYSTEMS.values()] == [11, 3]
    for edge in diagram()["edges"]:
        assert edge["km"] == road_km(edge["source"], edge["end"])
        assert edge["amount"] == 0 and len(edge["line"]) > 2


def test_public_map():
    with TestClient(app) as client:
        response = client.get("/")
        assert (
            "https://tile.openstreetmap.org"
            in response.headers["Content-Security-Policy"]
        )
        assert response.headers["Referrer-Policy"] == "origin"
        assert "nyc.webp" not in response.text
        for path in ("land.json", "vendor/leaflet.css", "vendor/leaflet.js"):
            assert client.get("/static/" + path).status_code == 200
        assert client.get("/roads/F/P").json()["km"] == road_km("F", "P")
        assert client.get("/roads/West/P").status_code == 404
        assert client.get("/roads/A/A").status_code == 404
