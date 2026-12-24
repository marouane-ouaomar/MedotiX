"""Supply request lifecycle, shared reservations and migration checks."""

from html.parser import HTMLParser
from uuid import uuid4

import pytest

from medotix.components import queue, supplies
from medotix.domain import Board, Member, calendar, day_after, now
from medotix.network import diagram
from medotix.presentation import workspace
from medotix.repository import load_board
from medotix.workflow import Command, Conflict, Forbidden, apply, restock

hospital = Member(uid="staff", role="hospital", org="F")
other = Member(uid="other", role="hospital", org="G")
depot = Member(uid="supplier", role="distribution", org="D")
blood = Member(uid="hub", role="distribution", org="E")
patient = Member(uid="patient")


@pytest.fixture
def board():
    return calendar(day_after(now().date().isoformat(), 1))


def send(b, member, action="order", target="D", amount=3, revision=None):
    if revision is None:
        revision = b.version if action == "order" else b.orders[target].revision
    result = restock(
        b,
        member,
        Command(
            key=uuid4(), action=action, amount=amount, target=target, revision=revision
        ),
    )
    Board.model_validate(b.model_dump())
    return result


def test_fulfilment(board):
    lot = board.stocks["D"]
    before = lot.units
    order = send(board, hospital)
    assert order.hospital == hospital.org and lot.held == 0
    for member in (depot, hospital, other, patient):
        expected = 3 if member in (depot, hospital) else 0
        assert sum(e["amount"] for e in diagram(board, member)["edges"]) == expected
    assert not workspace(board, other, "orders", "", "", 1, 7)["orders"]
    with pytest.raises(Forbidden):
        workspace(board, patient, "orders", "", "", 1, 7)
    with pytest.raises(Forbidden):
        send(board, blood, "authorize", order.id)
    send(board, depot, "authorize", order.id)
    assert lot.held == 3 and lot.units == before
    with pytest.raises(Conflict):
        send(board, depot, "ship", order.id, revision=0)
    send(board, depot, "ship", order.id)
    assert lot.held == 0 and lot.units == before - 3
    for member, action in ((depot, "ship"), (other, "deliver"), (hospital, "withdraw")):
        with pytest.raises(Forbidden):
            send(board, member, action, order.id)
    assert send(board, hospital, "deliver", order.id).status == "Received"
    assert lot.units == before - 3
    assert not any(e["amount"] for e in diagram(board, depot)["edges"])


@pytest.mark.parametrize("member,action", [(hospital, "withdraw"), (depot, "refuse")])
def test_competing_requests(board, member, action):
    lot = board.stocks["D"]
    first = send(board, hospital, amount=lot.free)
    second = send(board, other)
    send(board, depot, "authorize", first.id)
    with pytest.raises(Conflict):
        send(board, depot, "authorize", second.id)
    assert lot.free == 0 and second.status == "Pending"
    view = supplies(workspace(board, depot, "orders", "", "", 1, 7))
    assert 'data-command="authorize"' not in view
    assert 'data-command="ship"' in view
    assert "3 more units needed" in view
    send(board, member, action, first.id)
    assert lot.held == 0
    send(board, depot, "authorize", second.id)
    assert lot.held == 3


def test_route_constraints(board):
    with pytest.raises(Forbidden):
        send(board, patient)
    with pytest.raises(Conflict):
        send(board, Member(uid="c", role="hospital", org="C"), target="E")
    for qty in (0, 501, board.stocks["D"].free + 1):
        with pytest.raises(Conflict):
            send(board, hospital, amount=qty)
    board.stocks["E"].expiry = "2000-01-01"
    with pytest.raises(Conflict):
        send(board, hospital, target="E")
    assert not board.orders


def test_old_calendar():
    old = calendar("2026-12-22", benchmark=True).model_dump(mode="json")
    del old["orders"], old["benchmark"]
    new = load_board(old)
    assert len(new.slots) == 434 and len(old["slots"]) == 70
    assert new.stocks["D"].units == old["stocks"]["D"]["units"]
    assert len(diagram(new)["edges"]) == 31
    assert load_board(new.model_dump()) == new


def test_calendar_rollover_and_lot_replacement():
    today = now().date().isoformat()
    b = calendar(day_after(today, -4))
    tomorrow = day_after(today, 1)
    future = next(s for s in b.slots.values() if s.day == tomorrow)
    future.capacity = 17
    advance = Command(key=uuid4(), action="advance")
    with pytest.raises(Forbidden):
        apply(b, hospital, advance)
    admin = Member(uid="control", role="admin")
    apply(b, admin, advance)
    assert b.first == tomorrow and len(b.slots) == 434
    assert b.slots[future.key].capacity == 17
    with pytest.raises(Conflict):
        apply(b, admin, advance)
    lot = b.stocks["E"]
    before = lot.units
    renew = Command(key=uuid4(), action="replace_lot", target="E")
    with pytest.raises(Forbidden):
        apply(b, depot, renew)
    apply(b, blood, renew)
    assert lot.expiry == day_after(today, 14) and lot.units == before
    Board.model_validate(b.model_dump())


def test_queue_escapes_filter_text(board):
    attack = '"><img src=x onerror=alert(1)>'
    data = workspace(board, hospital, "requests", attack, attack, 1, 7)
    result = str(queue(data))
    tags = []
    values = []

    class InspectFilter(HTMLParser):
        def handle_starttag(self, tag, attrs):
            tags.append(tag)
            if tag == "input":
                values.append(dict(attrs)["value"])

    InspectFilter().feed(result)
    assert "img" not in tags and values == [attack] and "&lt;img" in result
