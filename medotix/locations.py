"""New York State health facility coordinates. D and E are simulated hubs."""

import json
from functools import lru_cache
from pathlib import Path

# Name, street, borough, latitude, longitude, preferred map label
FACILITIES = {
    "A": (
        "Bellevue Hospital Center",
        "462 First Avenue",
        "Manhattan",
        40.739605,
        -73.976509,
        "Bellevue",
    ),
    "B": (
        "Elmhurst Hospital Center",
        "79-01 Broadway",
        "Queens",
        40.744320,
        -73.885719,
        "Elmhurst",
    ),
    "C": (
        "Metropolitan Hospital Center",
        "1901 First Avenue",
        "Manhattan",
        40.784775,
        -73.943680,
        "Metropolitan",
    ),
    "F": (
        "Woodhull Medical Center",
        "760 Broadway",
        "Brooklyn",
        40.700535,
        -73.941711,
        "Woodhull",
    ),
    "G": (
        "Harlem Hospital Center",
        "506 Lenox Avenue",
        "Manhattan",
        40.814350,
        -73.940506,
        "Harlem",
    ),
    "H": (
        "Kings County Hospital Center",
        "451 Clarkson Avenue",
        "Brooklyn",
        40.655823,
        -73.944099,
        "Kings County",
    ),
    "I": (
        "Brooklyn Hospital Center",
        "121 Dekalb Avenue",
        "Brooklyn",
        40.689842,
        -73.977455,
        "Brooklyn",
    ),
    "J": (
        "Flushing Hospital Medical Center",
        "45th Avenue & Parsons Blvd",
        "Queens",
        40.755531,
        -73.815475,
        "Flushing",
    ),
    "K": (
        "Jacobi Medical Center",
        "1400 Pelham Parkway South",
        "Bronx",
        40.857388,
        -73.846741,
        "Jacobi",
    ),
    "L": (
        "Lincoln Medical Center",
        "234 East 149th Street",
        "Bronx",
        40.817661,
        -73.92421,
        "Lincoln",
    ),
    "M": (
        "North Central Bronx Hospital",
        "3424 Kossuth Avenue",
        "Bronx",
        40.880512,
        -73.881538,
        "North Central Bronx",
    ),
    "N": (
        "Queens Hospital Center",
        "82-68 164th Street",
        "Queens",
        40.71722,
        -73.803581,
        "Queens",
    ),
    "O": (
        "South Brooklyn Health",
        "2601 Ocean Parkway",
        "Brooklyn",
        40.58662,
        -73.965797,
        "South Brooklyn",
    ),
    "P": (
        "Staten Island University Hospital North",
        "475 Seaview Avenue",
        "Staten Island",
        40.58453,
        -74.08561,
        "Staten Island",
    ),
    "Q": (
        "Lenox Hill Hospital",
        "100 East 77th Street",
        "Manhattan",
        40.773907,
        -73.960632,
        "Lenox Hill",
    ),
    "R": (
        "Long Island Jewish Forest Hills",
        "102-01 66th Road",
        "Queens",
        40.728745,
        -73.851036,
        "Forest Hills",
    ),
    "D": (
        "Queens Supply Depot",
        "Long Island City",
        "Queens",
        40.737,
        -73.937,
        "Supply depot",
    ),
    "E": ("Brooklyn Blood Hub", "Bushwick", "Brooklyn", 40.699, -73.906, "Blood hub"),
}
SITES = {k: v[0] for k, v in FACILITIES.items()}
HOSPITALS = tuple(k for k in SITES if k not in ("D", "E"))


SYSTEMS = {
    "NYC Health + Hospitals": "ABCFGHKLMNO",
    "Northwell Health": "PQR",
}


ZONES = {
    "West": (40.742, -74.003),
    "Central": (40.746, -73.898),
    "East": (40.737, -73.835),
    "Bronx": (40.844, -73.902),
    "South Brooklyn": (40.611, -73.969),
    "Staten Island": (40.58, -74.1),
}
MAX_FREIGHT_KM = 40


@lru_cache
def routes() -> dict:
    return json.loads(Path(__file__).with_name("routes.json").read_bytes())


def road_km(origin: str, destination: str) -> float:
    return routes()["km"][origin][destination]


def freight(depot, site):
    return road_km(depot, site)
