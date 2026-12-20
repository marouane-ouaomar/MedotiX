from datetime import timedelta
from uuid import uuid4

import pytest

from medotix.domain import Board, Member, calendar, now
from medotix.workflow import Command, Conflict, Forbidden, apply


def user(org):
    role = {"": "patient", "T": "admin", "D": "distribution"}.get(org, "hospital")
    return Member(uid=org or "me", role=role, org=org if org != "T" else "")


def run(board, org, action, case=None, **kw):
    cmd = Command(
        key=uuid4(),
        action=action,
        target=case.id if case else "",
        revision=case.revision if case else board.version,
        **kw,
    )
    return apply(board, user(org), cmd)


def sample():
    tomorrow = (now() + timedelta(days=1)).date()
    board = calendar(tomorrow.isoformat())
    c = run(
        board,
        "",
        "create",
        preference=dict(
            earliest=tomorrow,
            latest=tomorrow,
            zone="Central",
            service="Imaging",
            origin="A",
        ),
    )[0]
    run(board, "A", "review", c)
    run(board, "T", "plan")
    return board, c


def test_approval():
    b, c = sample()
    with pytest.raises(Forbidden):
        run(b, "C", "approve", c)
    run(b, "", "accept", c)
    assert c.state == "Accepted"
    run(b, "D", "approve", c)
    assert not b.stocks["D"].held
    run(b, c.destination, "approve", c)
    assert b.stocks["D"].held == 2
    Board.model_validate(b.model_dump())
    run(b, "", "cancel", c)
    assert b.stocks["D"].held == 0
    Board.model_validate(b.model_dump())


def test_timeout():
    b, c = sample()
    c.proposal.expires = now().isoformat()
    with pytest.raises(Forbidden):
        run(b, "", "accept", c)
    run(b, "", "expire", c)
    assert c.state == "Expired"


def test_changed_stock():
    b, c = sample()
    run(b, c.destination, "approve", c)
    run(b, "", "accept", c)
    b.stocks["D"].units = 8
    with pytest.raises(Conflict):
        run(b, "D", "approve", c)
    assert b.stocks["D"].held == 0


def test_decline_and_rebook():
    b, c = sample()
    run(b, "", "decline", c)
    assert c.proposal.shipment == "Released"
    new = run(
        b,
        "",
        "reschedule",
        c,
        preference=dict(
            origin="B", earliest=b.first, latest=b.first, zone="West", service="Imaging"
        ),
    )[1]
    assert new.state == "Requested" and c.state == "Cancelled"
