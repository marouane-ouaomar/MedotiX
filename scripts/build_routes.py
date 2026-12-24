"""Compute directed road distances for the fixed New York demo locations.

Run python -m scripts.build_routes FILE using a NYC Centerline JSON export.
Only the compact results ship. No addresses or records are sent by the app.
"""

import argparse
import json
from collections import defaultdict
from heapq import heappop, heappush
from math import cos, hypot, radians
from pathlib import Path

from medotix.locations import FACILITIES, HOSPITALS, ZONES

DATASET = "https://data.cityofnewyork.us/resource/inkn-q76z.json"
FIELDS = "physicalid,the_geom,trafdir,rw_type,from_level_code,to_level_code,full_street_name,posted_speed,status"
ROADS = {"1", "2", "3", "4", "9", "13"}


def meters(a, b):
    lat, lon = a[:2]
    return hypot(
        (lat - b[0]) * 111050, (lon - b[1]) * 111320 * cos(radians((lat + b[0]) / 2))
    )


def graph(rows):
    edges = defaultdict(dict)
    streets = set()
    for r in rows:
        direction = r.get("trafdir")
        if (
            r.get("status") != "2"
            or r.get("rw_type") not in ROADS
            or direction not in ("FT", "TF", "TW")
        ):
            continue
        paths = r["the_geom"]["coordinates"]
        for index, line in enumerate(paths):
            path = [(round(y, 6), round(x, 6)) for x, y in line]
            start = (*path[0], r.get("from_level_code", "13") if index == 0 else "13")
            end = (
                *path[-1],
                r.get("to_level_code", "13") if index == len(paths) - 1 else "13",
            )
            distance = sum(meters(a, b) for a, b in zip(path, path[1:]))
            if start == end or not distance:
                continue
            if r["rw_type"] == "1":
                streets.update((start, end))
            for a, b, allowed, geometry in [
                (start, end, "FT", path),
                (end, start, "TF", path[::-1]),
            ]:
                if direction in ("TW", allowed) and (
                    b not in edges[a] or edges[a][b][0] > distance
                ):
                    edges[a][b] = (distance, geometry)
    return edges, streets


def shortest(edges, origin, ends):
    remaining = set(ends)
    previous = {}
    costs = {origin: 0}
    todo = [(0, origin)]
    while todo and remaining:
        distance, a = heappop(todo)
        if distance != costs[a]:
            continue
        remaining.discard(a)
        for b, (length, _) in edges.get(a, {}).items():
            cost = distance + length
            if cost < costs.get(b, float("inf")):
                costs[b] = cost
                previous[b] = a
                heappush(todo, (cost, b))
    if remaining:
        raise ValueError(f"Unreachable road junctions {remaining}")
    return costs, previous


def trace(edges, previous, end):
    segments = []
    while end in previous:
        start = previous[end]
        segments.append(edges[start][end][1][1:])
        end = start
    return [end[:2]] + [p for segment in reversed(segments) for p in segment]


def build(rows):
    edges, streets = graph(rows)
    incoming = {end for out in edges.values() for end in out}
    junctions = sorted(
        p for p in streets if p in incoming and p in edges and p[2] == "13"
    )
    positions = {name: site[3:5] for name, site in FACILITIES.items()} | ZONES
    stops = {}
    for name, position in positions.items():
        nearest = min(junctions, key=lambda p: meters(p, position))
        stops[name] = nearest
        snap = meters(nearest, position)
        print(name, round(snap), "m to road junction")
        if snap > 500:
            raise ValueError("Review road access")
    km = {}
    lines = {}
    for name, origin in stops.items():
        costs, previous = shortest(edges, origin, [stops[k] for k in HOSPITALS])
        km[name] = {}
        if name in FACILITIES:
            lines[name] = {}
        for key in HOSPITALS:
            if name == key:
                continue
            target = stops[key]
            km[name][key] = round(costs[target] / 1000, 2)
            if name in lines:
                lines[name][key] = trace(edges, previous, target)
    return {"source": DATASET, "km": km, "lines": lines}


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("file", type=Path)
    parser.add_argument("--download", action="store_true")
    args = parser.parse_args()
    if args.download:
        import requests

        response = requests.get(
            DATASET,
            params={"$select": FIELDS, "$limit": 200000, "$order": "physicalid"},
            timeout=180,
        )
        response.raise_for_status()
        args.file.write_bytes(response.content)
    data = build(json.loads(args.file.read_bytes()))
    print("Hub distances", data["km"]["D"], data["km"]["E"])
    Path("medotix/routes.json").write_text(
        json.dumps(data, separators=(",", ":")), encoding="utf8"
    )
