"""Geographic facility directory and scoped routes for the NYC simulation."""

from collections import Counter
from collections.abc import Sequence

from medotix.domain import Board, Member, Role
from medotix.locations import (
    FACILITIES,
    HOSPITALS,
    MAX_FREIGHT_KM,
    SYSTEMS,
    freight,
    road_km,
    routes,
)


def diagram(board: Board | None = None, member: Member | None = None) -> dict:
    demand: Counter[tuple[str, str]] = Counter()
    referrals: Counter[tuple[str, str]] = Counter()
    if board and member and member.role != Role.patient:
        for item in board.orders.values():
            if member.role != Role.admin and member.org not in (
                item.depot,
                item.hospital,
            ):
                continue
            if item.status in ("Pending", "Approved", "Dispatched"):
                demand[item.depot, item.hospital] += item.units
        for case in board.cases.values():
            if not case.proposal or case.state not in (
                "Offered",
                "Accepted",
                "Confirmed",
            ):
                continue
            supply = case.proposal.choice
            if member.role == Role.admin or member.org in (
                case.destination,
                supply.depot,
            ):
                if case.proposal.shipment in ("Proposed", "Reserved", "Dispatched"):
                    demand[supply.depot, case.destination] += supply.units
            if case.destination != case.origin and (
                member.role == Role.admin
                or member.org in (case.origin, case.destination)
            ):
                referrals[case.origin, case.destination] += 1
    edges = []
    for depot in ("D", "E"):
        sites: Sequence[str] = (
            HOSPITALS if depot == "D" else [k for k in HOSPITALS if k != "C"]
        )
        if board:
            lot = board.stocks[depot]
            sites = lot.destinations if lot.enabled else []
        for site in sites:
            km = freight(depot, site)
            if km <= MAX_FREIGHT_KM:
                edges.append(
                    dict(
                        source=depot,
                        end=site,
                        km=km,
                        amount=demand[depot, site],
                        unit="units",
                    )
                )
    for (origin, destination), amount in referrals.items():
        edges.append(
            dict(
                source=origin,
                end=destination,
                amount=amount,
                unit="visits",
                km=road_km(origin, destination),
            )
        )
    for edge in edges:
        edge["line"] = routes()["lines"][edge["source"]][edge["end"]]
    nodes = []
    for key, (name, address, borough, lat, lon, label) in FACILITIES.items():
        links = [e for e in edges if key in (e["source"], e["end"])]
        nodes.append(
            dict(
                key=key,
                name=name,
                address=address,
                borough=borough,
                label=label,
                lat=lat,
                lon=lon,
                system=next(
                    (name for name, group in SYSTEMS.items() if key in group), ""
                ),
                destinations=sorted(
                    routes()["km"][key].items(), key=lambda pair: pair[1]
                ),
                kind="hospital"
                if key in HOSPITALS
                else ("depot" if key == "D" else "blood"),
                links=links,
            )
        )
    return dict(nodes=nodes, edges=edges, systems=list(SYSTEMS), count=len(HOSPITALS))
