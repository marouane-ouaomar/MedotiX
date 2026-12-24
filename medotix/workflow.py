"""Human review and reservation rules operating on an isolated transaction snapshot."""

from datetime import timedelta
from typing import Literal
from uuid import UUID

from pydantic import Field, model_validator

from medotix.allocation import evidence, feasible, solve
from medotix.domain import (
    Board,
    Case,
    Member,
    Preference,
    Proposal,
    Record,
    Role,
    SupplyOrder,
    calendar,
    day_after,
    now,
)
from medotix.impact import DecisionReview
from medotix.locations import HOSPITALS, MAX_FREIGHT_KM, freight
from medotix.simulation import Scenario, compare


class Conflict(Exception):
    pass


class Forbidden(Exception):
    pass


class Command(Record):
    action: Literal[
        "create",
        "review",
        "plan",
        "accept",
        "approve",
        "reject",
        "decline",
        "cancel",
        "reschedule",
        "dispatch",
        "receive",
        "complete",
        "simulate",
        "expire",
        "capacity",
        "supply",
        "order",
        "authorize",
        "refuse",
        "withdraw",
        "ship",
        "deliver",
        "advance",
        "replace_lot",
    ]
    key: UUID
    target: str = Field("", max_length=80)
    revision: int = Field(0, ge=0)
    preference: Preference | None = None
    scenario: Scenario | None = None
    priority: Literal[1, 2] = 1
    amount: int = Field(0, ge=0, le=5000)

    @model_validator(mode="after")
    def payload(self):
        if (self.action in ("create", "reschedule")) != (self.preference is not None):
            raise ValueError("Check appointment preferences")
        if (self.action == "simulate") != (self.scenario is not None):
            raise ValueError("Check scenario settings")
        if self.priority != 1 and self.action != "review":
            raise ValueError("Priority requires review")
        return self


def require(allowed: bool):
    if not allowed:
        raise Forbidden("This action is outside your workspace.")


def ensure(
    valid: bool,
    message: str = "This record changed. Refresh and review the latest details.",
):
    if not valid:
        raise Conflict(message)


def visible(c: Case, m: Member) -> bool:
    match m.role:
        case Role.patient:
            return c.owner == m.uid
        case Role.hospital:
            return m.org in (c.origin, c.destination)
        case Role.distribution:
            return bool(c.proposal and c.proposal.choice.depot == m.org)
        case Role.admin:
            return True


def stale(p: Proposal, board: Board) -> bool:
    return (
        p.expires <= now().isoformat()
        or board.slots[p.choice.slot].day <= now().date().isoformat()
    )


def actions(c: Case, m: Member, b: Board) -> list[str]:
    if not visible(c, m) or c.state in ("Completed", "Cancelled"):
        return []
    p = c.proposal
    result = []
    patient = m.role == Role.patient
    hospital = m.role == Role.hospital and m.org == c.destination
    supplier = m.role == Role.distribution
    if c.state == "Requested" and hospital:
        result.append("review")
    if p and c.state in ("Offered", "Accepted"):
        if stale(p, b):
            return ["expire"]
        if patient and not p.consent:
            result += ["accept", "decline"]
        if (hospital and not p.hospital) or (supplier and not p.supplier):
            result += ["approve", "reject"]
    if p and c.state == "Confirmed":
        if supplier and p.shipment == "Reserved":
            result.append("dispatch")
        if hospital and p.shipment == "Dispatched":
            result.append("receive")
        if hospital and p.shipment == "Received":
            result.append("complete")
        if p.shipment != "Reserved":
            return result
    if patient:
        result += ["reschedule", "cancel"]
    elif hospital:
        result.append("cancel")
    return result


def candidate(case: Case) -> Case:
    """The synthetic catalogue is the broadest scope staff can approve."""
    return case.model_copy(
        update={
            "eligible": [
                k for k in HOSPITALS if not (k == "C" and case.service == "Day care")
            ],
            "state": "Waitlisted",
        }
    )


def new_case(b: Board, member: Member, cmd: Command) -> Case:
    require(member.role == Role.patient)
    pref = cmd.preference
    assert pref
    ensure(
        b.first <= pref.earliest.isoformat()
        and pref.latest.isoformat() <= max(s.day for s in b.slots.values())
        and pref.earliest > now().date(),
        "Choose a future date in the listed calendar.",
    )
    ensure(
        pref.service != "Day care" or pref.origin != "C",
        "Metropolitan offers imaging only in this demo.",
    )
    ensure(
        len(b.cases) < 60,
        "The demonstration is full. Ask the operator to start a new session.",
    )
    ensure(
        sum(
            c.owner == member.uid and c.state not in ("Completed", "Cancelled")
            for c in b.cases.values()
        )
        < 5,
        "You already have five open requests.",
    )
    case = Case(
        **pref.model_dump(),
        owner=member.uid,
        id=cmd.key.hex[:16],
        created=now().isoformat(),
    )
    if pref.chosen:
        ensure(pref.chosen in b.slots, "Window unavailable.")
        choice, reason = feasible(
            candidate(case), b.slots[pref.chosen], b, now().date().isoformat(), {}
        )
        ensure(bool(choice), reason)
    ensure(case.id not in b.cases)
    b.cases[case.id] = case
    return case


def propose(b: Board, run: str) -> list[Case]:
    queue = [c for c in b.cases.values() if c.state == "Waitlisted"]
    clock = now()
    plan = solve(b, queue, clock.date().isoformat())
    review = DecisionReview(b, queue, plan, clock.date().isoformat())
    b.plan = dict(
        impact=review.summary(),
        **plan.summary(),
        run=run,
        stamp=clock.isoformat(),
        snapshot=b.version,
    )
    for c in queue:
        c.revision += 1
        if c.id in plan.unresolved:
            c.note = plan.unresolved[c.id]
            continue
        v = plan.assignments[c.id]
        c.proposal = Proposal(
            choice=v,
            alternatives=[x for x in plan.candidates[c.id] if x != v][:3],
            run=run,
            snapshot=b.version,
            proposed=clock.isoformat(),
            expires=(clock + timedelta(hours=24)).isoformat(),
            evidence=evidence(b, v, plan) + " " + review.explain(c),
        )
        c.state = "Offered"
        c.note = "Patient, receiving hospital and supplier must agree."
    return queue


def confirm(b: Board, c: Case, p: Proposal):
    ensure(not stale(p, b), "This offer expired. Request a new review.")
    v = p.choice
    s = b.slots[v.slot]
    choice, reason = feasible(c, s, b, now().date().isoformat(), {})
    ensure(bool(choice), reason + ". Request a new plan.")
    ensure(c.state in ("Offered", "Accepted") and p.shipment == "Proposed")
    if not (p.hospital and p.consent and p.supplier):
        if p.consent:
            c.state = "Accepted"
        return
    ensure(
        not any(
            x.id != c.id
            and x.owner == c.owner
            and x.state == "Confirmed"
            and x.proposal
            and (
                b.slots[x.proposal.choice.slot].day,
                b.slots[x.proposal.choice.slot].period,
            )
            == (s.day, s.period)
            for x in b.cases.values()
        ),
        "You already have a booking in this period.",
    )
    s.booked += 1
    b.stocks[v.depot].held += v.units
    p.shipment = "Reserved"
    c.state = "Confirmed"
    c.note = "The appointment and supplies are reserved."


def release(b: Board, c: Case):
    p = c.proposal
    if not p:
        return
    if c.state == "Confirmed":
        ensure(p.shipment == "Reserved")
        b.slots[p.choice.slot].booked -= 1
        b.stocks[p.choice.depot].held -= p.choice.units
    p.shipment = "Released"


def transition(b: Board, m: Member, c: Case, cmd: Command) -> list[Case]:
    require(visible(c, m))
    ensure(c.revision == cmd.revision)
    require(cmd.action in actions(c, m, b))
    c.revision += 1
    p = c.proposal
    match cmd.action:
        case "review":
            c.priority = cmd.priority
            c.eligible = candidate(c).eligible
            c.state = "Waitlisted"
            c.note = "Approved for planning."
        case "cancel" | "reschedule":
            release(b, c)
            c.state = "Cancelled"
            c.note = "Booking released."
            if cmd.action == "reschedule":
                return [c, new_case(b, m, cmd)]
        case "expire" | "reject" | "decline":
            release(b, c)
            c.state = "Expired" if cmd.action == "expire" else "Declined"
            c.note = "Request a different date or cancel."
        case "accept" | "approve":
            assert p
            if m.role == Role.patient:
                p.consent = True
            elif m.role == Role.hospital:
                p.hospital = True
            else:
                p.supplier = True
            confirm(b, c, p)
        case "dispatch" | "receive" | "complete":
            assert p
            v = p.choice
            s = b.slots[v.slot]
            lot = b.stocks[v.depot]
            if cmd.action == "dispatch":
                ensure(
                    lot.enabled
                    and s.site in lot.destinations
                    and lot.expiry >= s.day
                    and s.day > now().date().isoformat(),
                    "Delivery conditions changed. Contact the hospital.",
                )
                lot.units -= v.units
                lot.held -= v.units
                p.shipment = "Dispatched"
            elif cmd.action == "receive":
                p.shipment = "Received"
            else:
                p.shipment = "Consumed"
                s.booked -= 1
                s.used += 1
                c.state = "Completed"
            c.note = "Simulation recorded. No physical order was issued."
    return [c]


def order_actions(order: SupplyOrder, m: Member) -> list[str]:
    if m.role == Role.hospital and m.org == order.hospital:
        return {
            "Pending": ["withdraw"],
            "Approved": ["withdraw"],
            "Dispatched": ["deliver"],
        }.get(order.status, [])
    if m.role == Role.distribution and m.org == order.depot:
        return {"Pending": ["authorize", "refuse"], "Approved": ["ship", "refuse"]}.get(
            order.status, []
        )
    return []


def restock(b: Board, m: Member, cmd: Command) -> SupplyOrder:
    if cmd.action == "order":
        require(m.role == Role.hospital and cmd.target in b.stocks)
        ensure(cmd.revision == b.version)
        ensure(1 <= cmd.amount <= 500, "Choose 1 to 500 units.")
        ensure(len(b.orders) < 120, "Demo supply order limit reached.")
        order = SupplyOrder(
            id="SO" + cmd.key.hex[:8].upper(),
            hospital=m.org,
            depot=cmd.target,
            units=cmd.amount,
            created=now().isoformat(),
        )
        ensure(order.id not in b.orders)
    else:
        existing = b.orders.get(cmd.target)
        if not existing:
            raise Forbidden("Order unavailable.")
        order = existing
        require(cmd.action in order_actions(order, m))
        ensure(order.revision == cmd.revision)
    stock = b.stocks[order.depot]
    if cmd.action in ("order", "authorize", "ship"):
        ensure(
            stock.enabled
            and order.hospital in stock.destinations
            and freight(order.depot, order.hospital) <= MAX_FREIGHT_KM,
            "Route unavailable.",
        )
        ensure(stock.expiry >= now().date().isoformat(), "This lot has expired.")
        if cmd.action != "ship":
            ensure(
                order.units <= stock.free,
                "Not enough units above the protected reserve.",
            )
    if cmd.action == "order":
        b.orders[order.id] = order
        return order
    if order.status == "Approved":
        stock.held -= order.units
    if cmd.action == "authorize":
        stock.held += order.units
    if cmd.action == "ship":
        stock.units -= order.units
    match cmd.action:
        case "authorize":
            order.status = "Approved"
        case "refuse":
            order.status = "Declined"
        case "withdraw":
            order.status = "Cancelled"
        case "ship":
            order.status = "Dispatched"
        case "deliver":
            order.status = "Received"
    order.revision += 1
    return order


def apply(b: Board, m: Member, cmd: Command) -> list[Case]:
    if cmd.action == "advance":
        require(m.role == Role.admin)
        tomorrow = day_after(now().date().isoformat(), 1)
        ensure(cmd.revision == b.version and b.first < tomorrow)
        # Keep proposal history and existing future capacity, including staff edits.
        referenced = {c.proposal.choice.slot for c in b.cases.values() if c.proposal}
        future = calendar(tomorrow)
        future.slots.update(
            {
                k: s
                for k, s in b.slots.items()
                if k in referenced or s.day >= tomorrow or s.booked or s.used
            }
        )
        b.slots = future.slots
        b.first = tomorrow
        return []
    if cmd.action == "replace_lot":
        require(m.role == Role.distribution and cmd.target == m.org)
        lot = b.stocks[m.org]
        today = now().date().isoformat()
        ensure(cmd.revision == b.version and lot.expiry < day_after(today, 7))
        lot.expiry = day_after(today, 14)
        return []
    if cmd.action in ("order", "authorize", "refuse", "withdraw", "ship", "deliver"):
        restock(b, m, cmd)
        return []
    if cmd.action == "create":
        return [new_case(b, m, cmd)]
    if cmd.action in ("plan", "simulate"):
        require(m.role == Role.admin)
        ensure(cmd.revision == b.version)
        if cmd.action == "plan":
            return propose(b, cmd.key.hex[:12])
        assert cmd.scenario
        b.experiment = dict(
            **compare(cmd.scenario), run=cmd.key.hex[:12], stamp=now().isoformat()
        )
        return []
    if cmd.action == "capacity":
        slot = b.slots.get(cmd.target)
        require(bool(slot and m.role == Role.hospital and m.org == slot.site))
        assert slot
        ensure(cmd.revision == b.version)
        ensure(
            slot.booked + slot.used <= cmd.amount <= 100,
            "Capacity must cover current commitments and stay within 100.",
        )
        slot.capacity = cmd.amount
        return []
    if cmd.action == "supply":
        require(m.role == Role.distribution and m.org == cmd.target)
        ensure(b.version == cmd.revision)
        stock = b.stocks[m.org]
        ensure(
            cmd.amount >= stock.floor + stock.held,
            "Preserve the safety reserve and committed units.",
        )
        stock.units = cmd.amount
        return []
    if cmd.target not in b.cases:
        raise Forbidden("Request unavailable.")
    return transition(b, m, b.cases[cmd.target], cmd)
