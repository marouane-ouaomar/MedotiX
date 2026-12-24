"""Joint integer assignment over feasible request, window and source tuples."""

from collections import Counter
from dataclasses import dataclass, field
from datetime import date
from math import dist
from time import monotonic

import numpy as np
from scipy.optimize import Bounds, LinearConstraint, milp
from scipy.sparse import coo_matrix

from medotix.domain import (
    SERVICES,
    Board,
    Case,
    Choice,
    Slot,
    day_after,
)
from medotix.forecast import pressures
from medotix.locations import MAX_FREIGHT_KM, road_km

# Preserve the original experiment grid for reproducible comparisons.
LAB_POINTS = {"A": (2, 2), "B": (8, 4), "C": (14, 1), "D": (5, 9), "E": (10, 10)}
LAB_ZONES = {"West": (0, 1), "Central": (6, 2), "East": (12, 4)}


def feasible(
    case: Case, slot: Slot, board: Board, today: str, pressure: dict
) -> tuple[Choice | None, str]:
    """An approved depot sends a sealed visit kit with one calendar day of lead time."""
    if slot.service != case.service or slot.site not in case.eligible:
        return None, "Outside approved services or sites"
    if any(
        other.owner == case.owner
        and other.id != case.id
        and other.state == "Confirmed"
        and other.proposal
        and same_window(board.slots[other.proposal.choice.slot], slot)
        for other in board.cases.values()
    ):
        return None, "Another booking in this period"
    if case.chosen and case.chosen != slot.key:
        return None, "Outside selected window"
    if (
        not case.earliest.isoformat() <= slot.day <= case.latest.isoformat()
        or case.period not in ("Either", slot.period)
    ):
        return None, "Outside requested time"
    if slot.day < day_after(today, 1):
        return None, "Insufficient lead time"
    if case.accessible and slot.site == "C":
        return None, "Step free access unavailable"
    travel = (
        round(dist(LAB_ZONES[case.zone], LAB_POINTS[slot.site]), 2)
        if board.benchmark
        else road_km(case.zone, slot.site)
    )
    if travel > case.radius:
        return None, "Beyond travel limit"
    if not slot.free:
        return None, "No remaining capacity"
    _, qty, depot = SERVICES[case.service]
    stock = board.stocks[depot]
    freight = (
        round(dist(LAB_POINTS[depot], LAB_POINTS[slot.site]), 2)
        if board.benchmark
        else road_km(depot, slot.site)
    )
    if (
        slot.site not in stock.destinations
        or freight > (13 if board.benchmark else MAX_FREIGHT_KM)
        or not stock.enabled
    ):
        return None, "Supply route unavailable"
    if stock.expiry < slot.day:
        return None, "Lot expires before service"
    if stock.free < qty:
        return None, "Insufficient stock above reserve"
    wait = (date.fromisoformat(slot.day) - case.earliest).days
    risk = pressure.get((slot.site, slot.service, slot.day), 0)
    cost = (
        10 * wait
        + travel
        + 0.25 * freight
        + min(12, 2 * risk)
        + (slot.site != case.origin) * 2
    )
    return Choice(
        slot=slot.key,
        depot=depot,
        units=qty,
        travel=travel,
        freight=freight,
        wait=wait,
        pressure=risk,
        cost=round(cost, 3),
    ), ""


def same_window(left: Slot, right: Slot) -> bool:
    return left.day == right.day and left.period == right.period


def window_key(c: Case, s: Slot) -> str:
    return f"{c.owner}/{s.day}/{s.period}"


def options(
    case: Case, board: Board, today: str, pressure: dict
) -> tuple[list[Choice], str]:
    valid = []
    rejected: Counter[str] = Counter()
    for s in board.slots.values():
        choice, reason = feasible(case, s, board, today, pressure)
        if choice:
            valid.append(choice)
        else:
            rejected[reason] += 1
    order = [
        "Insufficient stock above reserve",
        "Supply route unavailable",
        "Lot expires before service",
        "No remaining capacity",
        "Another booking in this period",
        "Beyond travel limit",
        "Step free access unavailable",
        "Insufficient lead time",
        "Outside requested time",
        "Outside selected window",
    ]
    explanation = next(
        (reason for reason in order if rejected[reason]), "No approved site"
    )
    return sorted(valid, key=lambda v: (v.cost, v.slot)), explanation


@dataclass
class Plan:
    status: str
    assignments: dict[str, Choice] = field(default_factory=dict)
    candidates: dict[str, list[Choice]] = field(default_factory=dict)
    unresolved: dict[str, str] = field(default_factory=dict)
    objective: float | None = None
    seconds: float = 0.0

    def summary(self) -> dict:
        return dict(
            status=self.status,
            assigned=len(self.assignments),
            unmet=len(self.unresolved),
            objective=self.objective,
            seconds=self.seconds,
        )


def check_plan(plan: Plan, board: Board) -> None:
    taken: Counter[str] = Counter()
    stock: Counter[str] = Counter()
    for key, choice in plan.assignments.items():
        if choice not in plan.candidates[key]:
            raise ValueError("Ineligible assignment")
        taken[choice.slot] += 1
        stock[choice.depot] += choice.units
    if any(board.slots[k].free < n for k, n in taken.items()) or any(
        board.stocks[k].free < n for k, n in stock.items()
    ):
        raise ValueError("Plan exceeds physical limits")


def solve(
    board: Board, queue: list[Case], today: str, local: bool = False, limit: float = 1.5
) -> Plan:
    start = monotonic()
    if len(queue) > 250 or len(set(c.id for c in queue)) != len(queue):
        raise ValueError("Invalid planning batch")
    plan = Plan(status="No demand")
    if not queue:
        return plan
    pressure = {} if local else pressures(board)
    for case in queue:
        if case.state != "Waitlisted" or not case.eligible:
            raise ValueError("Only approved waiting requests can enter planning")
        choices, reason = options(case, board, today, pressure)
        plan.candidates[case.id] = choices
        plan.unresolved[case.id] = (
            "Other requests compete for the same capacity or stock"
            if choices
            else reason
        )
    if local:
        schedule_local(board, queue, plan)
    else:
        schedule_joint(board, queue, plan, limit)
    check_plan(plan, board)
    for key in plan.assignments:
        del plan.unresolved[key]
    plan.seconds = round(monotonic() - start, 5)
    return plan


def schedule_local(board: Board, queue: list[Case], plan: Plan) -> None:
    """Local teams query the shared depot immediately for each booking."""
    capacity = {k: s.free for k, s in board.slots.items()}
    stock = {k: s.free for k, s in board.stocks.items()}
    occupied = set()
    for case in sorted(queue, key=lambda c: (-c.priority, c.created, c.id)):
        for choice in sorted(plan.candidates[case.id], key=lambda c: (c.wait, c.slot)):
            if (
                choice.slot.startswith(case.origin + ".")
                and capacity[choice.slot]
                and window_key(case, board.slots[choice.slot]) not in occupied
                and stock[choice.depot] >= choice.units
            ):
                plan.assignments[case.id] = choice
                capacity[choice.slot] -= 1
                occupied.add(window_key(case, board.slots[choice.slot]))
                stock[choice.depot] -= choice.units
                break
        if case.id not in plan.assignments and plan.candidates[case.id]:
            plan.unresolved[case.id] = "Local capacity or supply exhausted"
    plan.status = "Local queue"


def schedule_joint(board: Board, queue: list[Case], plan: Plan, limit: float) -> None:
    edges = [(c, v) for c in queue for v in plan.candidates[c.id]]
    if not edges:
        plan.status = "No feasible routes"
        return
    # A larger unit dominates the sum of all lower tier terms.
    count = len(queue)
    reward = 1 + count * max(1, max(v.cost for _, v in edges))
    priority_bonus = reward * (count + 1)
    costs = []
    rows: dict[tuple[str, str], int] = {}
    upper = []
    matrix_rows = []
    columns = []
    values = []
    for col, (case, v) in enumerate(edges):
        costs.append(v.cost - reward - (case.priority - 1) * priority_bonus)
        constraints = [
            (("case", case.id), 1, 1),
            (("person", window_key(case, board.slots[v.slot])), 1, 1),
            (("slot", v.slot), 1, board.slots[v.slot].free),
            (("stock", v.depot), v.units, board.stocks[v.depot].free),
        ]
        for key, amount, bound in constraints:
            if key not in rows:
                rows[key] = len(rows)
                upper.append(bound)
            matrix_rows.append(rows[key])
            columns.append(col)
            values.append(amount)
    matrix = coo_matrix(
        (values, (matrix_rows, columns)), shape=(len(rows), len(edges))
    ).tocsc()
    result = milp(
        costs,
        integrality=np.ones(len(edges)),
        bounds=Bounds(0, 1),
        constraints=LinearConstraint(matrix, 0, upper),
        options={"time_limit": limit, "mip_rel_gap": 0.0},
    )
    plan.status = {
        0: "Optimal",
        1: "Limit reached",
        2: "Infeasible",
        3: "Unbounded",
    }.get(result.status, "Solver error")
    if (
        result.x is None
        or result.status not in (0, 1)
        or np.max(abs(result.x - result.x.round())) > 1e-6
    ):
        plan.status += " without an integer plan"
        for request in plan.unresolved:
            if plan.candidates[request]:
                plan.unresolved[request] = plan.status
        return
    plan.objective = round(float(result.fun), 3)
    for (case, v), selected in zip(edges, result.x):
        if selected > 0.5:
            if case.id in plan.assignments:
                raise ValueError("Duplicate assignment")
            plan.assignments[case.id] = v


def evidence(board: Board, v: Choice, plan: Plan) -> str:
    slot = board.slots[v.slot]
    stock = board.stocks[v.depot]
    used = sum(x.slot == v.slot for x in plan.assignments.values())
    drawn = sum(x.units for x in plan.assignments.values() if x.depot == v.depot)
    return (
        f"{slot.site} has {slot.free} open places. The plan uses {used}. "
        f"Forecast visits per free place {v.pressure:.2f}. "
        f"{v.depot} can release {stock.free} units above reserve. The plan needs {drawn}. "
        f"Route {v.freight} km with one day for transport. "
        f"Simulating this booking alone leaves {slot.free - 1} places and {stock.free - v.units} available units. "
        "All distances are synthetic. Approval does not guarantee delivery."
    )
