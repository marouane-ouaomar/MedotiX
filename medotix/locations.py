"""New York State health facility coordinates. D and E are simulated hubs."""

from math import dist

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


# Local metric grid in km. Suitable only for the NYC demo.
def point(lat, lon):
    return ((lon + 74.09) * 84.45, (40.86 - lat) * 111.1)


POINTS = {k: point(v[3], v[4]) for k, v in FACILITIES.items()}
ZONES = {
    "West": point(40.742, -74.003),
    "Central": point(40.746, -73.898),
    "East": point(40.737, -73.835),
}
MAX_FREIGHT_KM = 16


def freight(depot, site):
    return round(dist(POINTS[depot], POINTS[site]), 2)
