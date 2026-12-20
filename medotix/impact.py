"""Replay a proposed schedule without modifying the operational board."""

from collections import Counter
from dataclasses import dataclass

from medotix.allocation import Plan, solve
from medotix.domain import Board, Case, Choice


@dataclass
class Projection:
    places: Counter[str]
    supply: Counter[str]
    zones: Counter[str]
    freight: float = 0
    travel: float = 0
    waiting_days: int = 0

    @classmethod
    def replay(cls, board: Board, queue: list[Case], plan: Plan):
        """Apply all proposals as if all three parties consented to each assignment."""
        result = cls(
            Counter({k: s.free for k, s in board.slots.items()}),
            Counter({k: s.free for k, s in board.stocks.items()}),
            Counter(),
        )
        for case in queue:
            choice = plan.assignments.get(case.id)
            if choice is None:
                continue
            result.places[choice.slot] -= 1
            result.supply[choice.depot] -= choice.units
            result.zones[case.zone] += 1
            result.freight += choice.freight
            result.travel += choice.travel
            result.waiting_days += choice.wait
        if any(n < 0 for n in (*result.places.values(), *result.supply.values())):
            raise ValueError("Projected resource deficit")
        return result

    def bounds(self, choice: Choice) -> str:
        remaining = self.supply[choice.depot]
        empty = self.places[choice.slot]
        return (
            f"The full proposal would leave {empty} places in this window and "
            f"{remaining} releasable units at the supplier. "
        )

    def metrics(self) -> dict:
        return dict(
            visits=self.zones.total(),
            by_zone=dict(self.zones),
            distance=round(self.freight, 2),
            travel=round(self.travel, 2),
            waiting=self.waiting_days,
            units_left=dict(self.supply),
        )


class DecisionReview:
    def __init__(self, board: Board, queue: list[Case], plan: Plan, today: str):
        self.board = board
        self.plan = plan
        self.local = solve(board, queue, today, local=True)
        self.projected = Projection.replay(board, queue, plan)
        self.reference = Projection.replay(board, queue, self.local)

    def explain(self, case: Case) -> str:
        choice = self.plan.assignments[case.id]
        slot = self.board.slots[choice.slot]
        other = self.local.assignments.get(case.id)
        if other is None:
            comparison = "The local queue would leave this request open."
        elif other.slot == choice.slot:
            comparison = "The local queue selects this same window."
        else:
            comparison = f"The local queue would use {other.slot}."
        return (
            f"{comparison} {self.projected.bounds(choice)}"
            f"Site {slot.site} meets the {case.radius} km limit. "
            f"This route scores {choice.cost} with delay, travel, shipping, site preference and forecast pressure included. "
            "Scores compare logistics within staff priority groups."
        )

    def summary(self) -> dict:
        return dict(local=self.reference.metrics(), joint=self.projected.metrics())
