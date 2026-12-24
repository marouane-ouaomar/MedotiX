"""Regression tests for constraints shared by the planner and approval engine."""

from datetime import date

import pytest
from pydantic import ValidationError

from medotix.allocation import solve
from medotix.domain import Case, Member, calendar
from medotix.impact import DecisionReview
from medotix.network import diagram
from medotix.presentation import workspace
from medotix.simulation import Scenario, compare
from medotix.workflow import Forbidden


def batch():
    board = calendar("2027-01-04")
    queue = [
        Case(
            id=str(i),
            owner="same",
            created="2027-01-03",
            origin="A",
            service="Imaging",
            zone="Central",
            period="Morning",
            earliest=date(2027, 1, 4),
            latest=date(2027, 1, 4),
            eligible=["A", "B", "C"],
            state="Waitlisted",
        )
        for i in range(3)
    ]
    board.cases = {c.id: c for c in queue}
    return board, queue, "2027-01-03"


def test_no_overlaps():
    board, queue, today = batch()
    for local in (False, True):
        plan = solve(board, queue, today, local)
        assert len(plan.assignments) == 1
        assert len(plan.unresolved) == 2


def test_projection_is_pure():
    board, queue, today = batch()
    saved = board.model_dump()
    plan = solve(board, queue, today)
    review = DecisionReview(board, queue, plan, today)
    case = next(c for c in queue if c.id in plan.assignments)
    assert review.summary()["joint"]["units_left"]["D"] == 128
    assert "20 km" in review.explain(case)
    assert board.model_dump() == saved


def test_step_free():
    b, q, d = batch()
    for c in q:
        c.accessible = True
        c.eligible = ["C"]
    assert not solve(b, q, d).assignments
    q[0].accessible = False
    assert len(solve(b, q, d).assignments) == 1
    q[0].radius = 1
    assert not solve(b, q, d).assignments


def test_blocked_route():
    b, q, d = batch()
    b.stocks["D"].destinations = []
    assert set(solve(b, q, d).unresolved.values()) == {"Supply route unavailable"}
    assert {(e["source"], e["end"]) for e in diagram(b)["edges"]} == {
        ("E", site) for site in "ABFGHIJKLMNOPQR"
    }


def test_privacy():
    b, q, d = batch()
    patient = Member(uid="same")
    context = workspace(b, patient, "requests", "", "", 1, 7)
    assert "stock" not in context and "nodes" not in context and "plan" not in context
    assert "priority" not in context["records"][0]
    with pytest.raises(Forbidden):
        workspace(b, patient, "forecast", "", "", 1, 7)
    with pytest.raises(ValidationError):
        Member(uid="x", role="hospital", org="E")


def test_worst_case():
    result = compare(Scenario(days=7, demand=2, disruption="Both", outage=100))
    assert result["results"][1]["served"] == 0
    assert all(r["delivered"] == 0 for r in result["results"])
