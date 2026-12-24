"""Minimize records before passing them to role specific server templates."""

from collections import Counter
from datetime import datetime
from math import ceil

from medotix.allocation import options
from medotix.domain import (
    SERVICES,
    SITES,
    ZONES,
    Board,
    Case,
    Member,
    Role,
    day_after,
    now,
)
from medotix.forecast import load, outlook, pressures
from medotix.locations import FACILITIES, HOSPITALS, freight
from medotix.network import diagram
from medotix.workflow import actions, candidate, order_actions, require, visible

TITLES = {
    "admin": "Control Tower",
    "patient": "My appointments",
    "hospital": "Hospital operations",
    "distribution": "Distribution network",
}
SECTIONS = {
    "overview": ("Overview", "Hospitals"),
    "requests": ("Requests", "Appointments"),
    "capacity": ("Capacity", "Optimization"),
    "inventory": ("Inventory", "Inventory"),
    "forecast": ("Forecasts", "Forecast"),
    "simulate": ("Simulation", "Distribution"),
    "activity": ("Notifications", "Notifications"),
    "account": ("Account", "Patients"),
    "map": ("Network map", "Map"),
    "orders": ("Supplies", "Orders"),
}
ROUTES = {
    "admin": "overview map requests orders capacity inventory forecast simulate activity account",
    "hospital": "overview map requests orders capacity inventory forecast activity account",
    "distribution": "overview map orders requests inventory forecast activity account",
    "patient": "overview map requests activity account",
}
LABELS = {
    "review": "Approve eligibility",
    "approve": "Approve",
    "accept": "Accept offer",
    "decline": "Decline",
    "expire": "Close expired offer",
    "cancel": "Cancel",
    "reject": "Reject",
    "dispatch": "Record dispatch",
    "receive": "Record receipt",
    "complete": "Complete visit",
    "reschedule": "Reschedule",
    "order": "Request supplies",
    "authorize": "Approve",
    "refuse": "Decline",
    "withdraw": "Cancel request",
    "ship": "Dispatch",
    "deliver": "Confirm receipt",
    "advance": "Extend calendar",
    "replace_lot": "Replace demo lot",
}


def readable(value: str) -> str:
    stamp = datetime.fromisoformat(value)
    return stamp.strftime("%d %b %Y, %H:%M UTC" if "T" in value else "%a, %d %b")


def summarize_case(c: Case, m: Member, b: Board, pressure: dict) -> dict:
    distribution = m.role == Role.distribution
    patient = m.role == Role.patient
    data = dict(
        id=c.id,
        state=c.state,
        revision=c.revision,
        actions=actions(c, m, b),
        stamp=readable(c.created),
        site=SITES[c.destination],
        title=SERVICES[c.service][0] if distribution else c.service,
        quantity=SERVICES[c.service][1],
        note=c.note,
        past=c.latest < now().date() and c.state in ("Requested", "Waitlisted"),
    )
    if not distribution:
        data.update(
            origin=SITES[c.origin],
            period=c.period,
            earliest=readable(c.earliest.isoformat()),
            latest=readable(c.latest.isoformat()),
            zone=c.zone,
            radius=c.radius,
            accessible=c.accessible,
        )
    if not patient and not distribution:
        data.update(
            priority=c.priority, approved=c.eligible, requirement=SERVICES[c.service][0]
        )
    p = c.proposal
    if p:
        v = p.choice
        s = b.slots[v.slot]
        labels = []
        for approved, label in [
            (p.hospital, "Hospital"),
            (p.supplier, "Supply"),
            (p.consent, "Patient"),
        ]:
            labels.append(label + (" approved" if approved else " pending"))
        data.update(
            slot=f"{readable(s.day)} · {s.period}",
            approvals=labels,
            expires=readable(p.expires),
            shipment=p.shipment,
            run=p.run,
            stamp_proposed=readable(p.proposed),
        )
        if not distribution:
            data.update(travel=v.travel, wait=v.wait)
        if not patient:
            data.update(
                depot=SITES[v.depot],
                distance=v.freight,
                snapshot=p.snapshot,
                slot_id=v.slot,
            )
        if m.role == Role.admin:
            data.update(
                evidence=p.evidence, alternatives=[a.slot for a in p.alternatives]
            )
    if patient and c.state in ("Requested", "Waitlisted", "Offered", "Accepted"):
        choices, _ = options(
            candidate(c) if c.state == "Requested" else c,
            b,
            now().date().isoformat(),
            pressure,
        )
        data["choices"] = [
            dict(
                key=v.slot,
                name=SITES[b.slots[v.slot].site],
                day=readable(b.slots[v.slot].day),
                period=b.slots[v.slot].period,
                km=v.travel,
            )
            for v in choices
            if not p or v.slot != p.choice.slot
        ][:3]
    return data


def supply_summary(b: Board, m: Member, rows: list[dict]) -> list[dict]:
    results = []
    for service, (name, qty, depot) in SERVICES.items():
        if m.role == Role.distribution and depot != m.org:
            continue
        lot = b.stocks[depot]
        matching = [r for r in rows if r["service"] == service]
        if not matching:
            continue
        demand = sum(r["needed"] for r in matching)
        before = sum(
            r["needed"]
            for r in matching
            if r["day"] <= lot.expiry and r["site"] in lot.destinations
        )
        today = now().date().isoformat()
        available = lot.free if lot.expiry >= today else 0
        usable = min(before, available)
        pending = sum(
            qty
            for c in b.cases.values()
            if visible(c, m)
            and c.service == service
            and c.state in ("Offered", "Accepted")
        )
        pending += sum(
            o.units
            for o in b.orders.values()
            if o.depot == depot
            and o.status == "Pending"
            and (m.role != Role.hospital or m.org == o.hospital)
        )
        results.append(
            dict(
                name=name,
                source=SITES[depot],
                id=depot,
                held=lot.held,
                units=lot.units,
                free=available,
                renew=lot.expiry < day_after(today, 7),
                floor=lot.floor,
                expiry=readable(lot.expiry),
                pending=pending,
                demand=demand,
                shortage=demand - usable,
                surplus=available - usable,
                risk=lot.expiry <= max(r["day"] for r in rows),
                destinations=[SITES[k] for k in lot.destinations],
            )
        )
    return results


def plot(series: dict) -> dict:
    history = series["recent"]
    future = series["projection"][:7]
    error = series["typical_error"]
    scale = 100 / max(1, max(history), max(future) + error)

    def points(values, start=0, delta=0):
        return [
            (20 + 40 * (i + start), 124 - max(0, y + delta) * scale)
            for i, y in enumerate(values)
        ]

    def line(values):
        return " ".join(f"{x},{y:.1f}" for x, y in values)

    return dict(
        past=line(points(history)),
        prediction=line(points([history[-1], *future], 6)),
        band=line(points(future, 7, error) + points(future, 7, -error)[::-1]),
        peak=round(max(future)),
        recent=history,
        forecast=[round(v) for v in future],
        error=error,
    )


def nodes(b: Board, rows: list[dict]) -> list[dict]:
    result = []
    for k, name in SITES.items():
        if k in b.stocks:
            count = b.stocks[k].free
            label = f"{count} units free"
            events = [
                c.id
                for c in b.cases.values()
                if c.proposal
                and c.proposal.choice.depot == k
                and c.proposal.shipment in ("Proposed", "Reserved", "Dispatched")
            ]
        else:
            count = sum(r["gap"] for r in rows if r["site"] == k)
            label = f"{count} visits above capacity" if count else "Within capacity"
            events = [c.id for c in b.cases.values() if c.destination == k]
        result.append(dict(key=k, name=name, detail=label, records=events))
    return result


def workspace(
    b: Board, m: Member, section: str, query: str, status: str, page: int, days: int
) -> dict:
    links = {k: SECTIONS[k] for k in ROUTES[m.role].split()}
    require(section in links)
    today = now().date().isoformat()
    cases = [c for c in b.cases.values() if visible(c, m)]
    cases.sort(key=lambda c: (c.created, c.id), reverse=True)
    counts = Counter(c.state for c in cases)
    selected = [
        c
        for c in cases
        if (not status or c.state == status)
        and query.casefold()
        in f"{c.id} {SITES[c.destination]} {SERVICES[c.service][0] if m.role == Role.distribution else c.service}".casefold()
    ]
    page = min(page, max(1, ceil(len(selected) / 8)))
    pressure = pressures(b) if m.role == Role.patient else {}
    records = [
        summarize_case(c, m, b, pressure) for c in selected[8 * (page - 1) : 8 * page]
    ]
    context: dict = dict(
        role=m.role,
        org=m.org,
        site=SITES.get(m.org, "New York City"),
        facilities=FACILITIES,
        hospitals=HOSPITALS,
        title=TITLES[m.role] if section == "overview" else links[section][0],
        section=section,
        links=links,
        records=records,
        version=b.version,
        services=SERVICES,
        sites=SITES,
        zones=ZONES,
        clock=readable(now().isoformat()),
        counts=counts,
        labels=LABELS,
        page=page,
        total=len(selected),
        query=query,
        status=status,
        days=days,
        first=max(b.first, day_after(today, 1)),
        advance=b.first <= today,
        last=max(s.day for s in b.slots.values()),
    )
    if section == "map":
        context["diagram"] = diagram(b, m)
    if m.role == Role.patient:
        return context
    orders = [
        o
        for o in b.orders.values()
        if m.role == Role.admin or m.org in (o.depot, o.hospital)
    ]
    orders.sort(key=lambda o: o.created, reverse=True)
    context["orders"] = [
        dict(
            order=o,
            actions=order_actions(o, m),
            km=freight(o.depot, o.hospital),
            available=b.stocks[o.depot].free,
            expired=b.stocks[o.depot].expiry < today,
        )
        for o in orders
    ]
    context["order_count"] = sum(
        bool(x["actions"])
        and x["order"].status in ("Pending", "Approved", "Dispatched")
        and x["actions"] != ["withdraw"]
        for x in context["orders"]
    )
    context["sources"] = [
        dict(
            key=k,
            name=SITES[k],
            item="Imaging kits" if k == "D" else "Blood packs",
            free=v.free if v.expiry >= today else 0,
            expired=v.expiry < today,
        )
        for k, v in b.stocks.items()
        if m.org in v.destinations and v.enabled
    ]
    if section in ("map", "orders"):
        return context
    rows = outlook(b, days)
    if m.role == Role.hospital:
        rows = [r for r in rows if r["site"] == m.org]
    if m.role == Role.distribution:
        rows = [r for r in rows if SERVICES[r["service"]][2] == m.org]
    focus = max(rows, key=lambda r: r["gap"])
    context.update(
        rows=rows,
        focus=focus,
        chart=plot(load()[focus["site"] + focus["service"]]),
        stock=supply_summary(b, m, rows),
        metrics=[
            ("Waiting", counts["Waitlisted"]),
            ("Open places", sum(r["free"] for r in rows)),
            ("Awaiting approval", counts["Accepted"] + counts["Offered"]),
        ],
    )
    if m.role == Role.distribution:
        context["metrics"] = [
            ("Available units", context["stock"][0]["free"]),
            ("Reserved", context["stock"][0]["held"]),
            (
                "In transit",
                sum(
                    1
                    for c in cases
                    if c.proposal and c.proposal.shipment == "Dispatched"
                )
                + sum(o.status == "Dispatched" for o in orders),
            ),
        ]
    if m.role == Role.hospital:
        context["windows"] = sorted(
            [s for s in b.slots.values() if s.site == m.org and s.day >= b.first],
            key=lambda s: (s.day, s.service, s.period),
        )
    if m.role == Role.admin:
        context.update(
            nodes=nodes(b, rows),
            diagram=diagram(b, m),
            plan=b.plan,
            experiment=b.experiment,
            movements=[
                (
                    c.id,
                    c.proposal.choice.depot,
                    c.destination,
                    c.proposal.choice.units,
                    c.proposal.shipment,
                )
                for c in cases
                if c.proposal
            ],
        )
    return context
