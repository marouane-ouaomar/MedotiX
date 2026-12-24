from datetime import date

import pytest
from pydantic import ValidationError

from medotix.allocation import solve
from medotix.domain import Board, Case, calendar
from medotix.forecast import clean, features, generate, load, score
from medotix.simulation import Scenario, compare, wait_stats


def fixture():
    board = calendar("2027-01-04")
    cases = [
        Case(
            id=str(i),
            owner=str(i),
            created="2027-01-03",
            origin="A",
            zone="West",
            service="Imaging",
            earliest=date(2027, 1, 4),
            latest=date(2027, 1, 4),
            eligible=["A", "B"],
            state="Waitlisted",
        )
        for i in range(5)
    ]
    return board, cases, "2027-01-03"


def test_clean():
    raw = generate()
    assert clean(raw).shape == (11284, 5)
    raw.loc[0, "demand"] = -1
    with pytest.raises(ValueError):
        clean(raw)
    with pytest.raises(ValueError):
        clean(generate().iloc[1:])


def test_history():
    x = list(range(7))
    assert features(x, 7, "A", "Imaging")[-3:] == [6, 0, 3]
    assert score([1, 2], [1, 4]) == dict(mae=1, rmse=1.414, n=2)
    assert all(m["ridge"]["n"] == 56 for m in load().values())
    assert wait_stats([1, 3]) == dict(mean=2, p90=2.8)


def test_capacity():
    b, q, d = fixture()
    assert solve(b, [], d).status == "No demand"
    assert len(solve(b, q, d, True).assignments) == 2
    p = solve(b, q, d)
    assert len(p.assignments) == 5
    assert all(v.slot[0] in "AB" for v in p.assignments.values())
    for s in b.slots.values():
        s.capacity = 0
    assert solve(b, q, d).status == "No feasible routes"


def test_stock():
    b, q, d = fixture()
    b.stocks["D"].units = 11
    q[4].priority = 2
    p = solve(b, q, d)
    assert list(p.assignments) == ["4"]
    assert len(p.unresolved) == 4
    assert sum(v.units for v in p.assignments.values()) <= 3
    b.stocks["D"].units = 8
    assert not solve(b, q, d).assignments
    b.stocks["D"].held = 10
    with pytest.raises(ValidationError):
        Board.model_validate(b.model_dump())


def test_eligibility():
    b, q, d = fixture()
    assert not solve(b, q, "2027-01-04").assignments
    b.stocks["D"].expiry = "2027-01-03"
    assert not solve(b, q, d).assignments
    q[0].eligible = []
    with pytest.raises(ValueError):
        solve(b, q, d)
    with pytest.raises(ValidationError):
        Scenario(days=10)


def test_replay():
    runs = [compare(Scenario())["results"] for i in range(2)]
    for pair in runs:
        assert pair[0]["requests"] == pair[1]["requests"]
        for row in pair:
            row.pop("seconds")
            assert row["served"] + row["unserved"] == row["requests"]
            assert (
                row["delivered"] + row["unmet_units"]
                == pair[0]["delivered"] + pair[0]["unmet_units"]
            )
    assert runs[0] == runs[1]
    assert all(not r["served"] for r in compare(Scenario(disruption="Both"))["results"])
