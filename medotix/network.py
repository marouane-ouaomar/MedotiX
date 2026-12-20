"""Schematic edges and operational counts from the current board."""

from collections import Counter
from math import dist

from medotix.domain import MAX_FREIGHT_KM, POINTS, SITES, ZONES, Board


def diagram(board: Board) -> dict:
    supply: Counter[tuple[str, str]] = Counter()
    access: Counter[tuple[str, str]] = Counter()
    counts: Counter[str] = Counter()
    records: dict[str, list[str]] = {}
    for case in board.cases.values():
        if case.state in ("Cancelled", "Completed", "Declined", "Expired"):
            continue
        counts[case.zone] += 1
        access[case.zone, case.destination] += 1
        records.setdefault(case.zone, []).append(case.id)
        if case.proposal and case.proposal.shipment in (
            "Proposed",
            "Reserved",
            "Dispatched",
        ):
            supply[case.proposal.choice.depot, case.destination] += (
                case.proposal.choice.units
            )
    positions = {}
    for x, labels in [(10, list(ZONES)), (300, ["A", "B", "C"]), (590, ["D", "E"])]:
        for i, key in enumerate(labels):
            y = 36 + i * 94 if len(labels) == 3 else 83 + i * 94
            positions[key] = (x, y)
    edges = []
    for key, (x, y) in positions.items():
        if key in board.stocks:
            stock = board.stocks[key]
            sites = stock.destinations if stock.enabled else []
            source_point = POINTS[key]
        elif key in ZONES:
            sites = ["A", "B", "C"]
            source_point = ZONES[key]
        else:
            continue
        for site in sites:
            target_x, target_y = positions[site]
            km = round(dist(source_point, POINTS[site]), 2)
            if key in ZONES:
                volume = access[key, site]
                unit = "requests"
                start = x + 186
                finish = target_x
            else:
                if km > MAX_FREIGHT_KM:
                    continue
                volume = supply[key, site]
                unit = "units"
                start = x
                finish = target_x + 186
            mid = (start + finish) // 2
            edges.append(
                dict(
                    path=f"M{start} {y} C{mid} {y} {mid} {target_y} {finish} {target_y}",
                    amount=volume,
                    description=f"{key} to {SITES[site]}, {km} km, {volume} {unit}",
                )
            )
    nodes = []
    for key, (x, y) in positions.items():
        if key in ZONES:
            label = f"{key} · {counts[key]} requests"
        else:
            label = SITES[key]
        nodes.append(dict(key=key, label=label, x=x, y=y))
    return dict(
        nodes=nodes, edges=edges, zones={zone: records.get(zone, []) for zone in ZONES}
    )
