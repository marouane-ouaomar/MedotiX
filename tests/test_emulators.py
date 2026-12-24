"""Run only against the disposable local project after a fresh seed."""

import json
import os
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from uuid import uuid4

import pytest
import requests
from fastapi.testclient import TestClient

from medotix.firebase import AUTH_HOST, DB_HOST, LOCAL, PROJECT
from medotix.main import app
from medotix.repository import Network
from scripts.seed_demo import ROLES

pytestmark = [
    pytest.mark.emulator,
    pytest.mark.skipif(
        not LOCAL or os.getenv("TEST_EMULATORS") != "1",
        reason="Requires fresh isolated emulators",
    ),
]


def test_full_path():
    net = Network()
    assert net.read().version == 0
    credentials = json.loads(Path(".local/accounts.json").read_text())

    def login(user):
        create = user == "new"
        endpoint = "signUp" if create else "signInWithPassword"
        data = (
            {"email": f"{uuid4().hex}@example.test", "password": uuid4().hex}
            if create
            else credentials[user]
        )
        result = requests.post(
            f"http://{AUTH_HOST}/identitytoolkit.googleapis.com/v1/accounts:{endpoint}?key=demo-only",
            json=dict(
                email=data["email"], password=data["password"], returnSecureToken=True
            ),
            timeout=10,
        )
        result.raise_for_status()
        return {"Authorization": "Bearer " + result.json()["idToken"]}

    sessions = {name: login(name) for name in [*credentials, "new"]}
    with TestClient(app) as client:

        def page(user, section="overview"):
            return client.get(
                "/workspace", params={"section": section}, headers=sessions[user]
            )

        def send(user, action, target="", key=None, **extra):
            b = net.read()
            revision = b.cases[target].revision if target in b.cases else b.version
            data = dict(
                action=action,
                key=key or str(uuid4()),
                target=target,
                revision=revision,
                **extra,
            )
            return client.post("/command", headers=sessions[user], json=data)

        assert client.get("/workspace").status_code == 401
        assert (
            client.get(
                "/workspace", headers={"Authorization": "Bearer bad"}
            ).status_code
            == 401
        )
        for u in sessions:
            assert page(u).status_code == 200
        for section in ("capacity", "simulate", "inventory"):
            assert page("new", section).status_code == 403
        assert "MR001" not in page("new").text
        assert "MR001" in page("patient").text
        assert send("new", "plan").status_code == 403
        assert send("new", "review", "MR001").status_code == 403
        assert send("new", "cancel", "MR001").status_code == 403
        assert send("new", "cancel", "MR001", role="admin").status_code == 422
        url = f"http://{DB_HOST}/v1/projects/{PROJECT}/databases/(default)/documents/networks/meridian/boards/week"
        assert requests.get(url, headers=sessions["new"], timeout=8).status_code == 403
        assert (
            requests.patch(
                url, json={"fields": {}}, headers=sessions["new"], timeout=8
            ).status_code
            == 403
        )
        day = net.read().first
        create = dict(
            action="create",
            key=str(uuid4()),
            preference=dict(
                origin="A", zone="Central", earliest=day, latest=day, service="Imaging"
            ),
        )
        for _ in range(2):
            assert (
                client.post(
                    "/command", headers=sessions["new"], json=create
                ).status_code
                == 200
            )
        assert net.read().version == 1
        key = create["key"].replace("-", "")[:16]
        assert send("bay", "review", key).status_code == 403
        assert send("atlas", "review", key, priority=2).status_code == 200
        assert send("tower", "plan").status_code == 200
        c = net.read().cases[key]
        hospital = next(
            name for name, (_, org) in ROLES.items() if org == c.destination
        )
        assert key in page(hospital, "requests").text
        assert key in page("depot", "requests").text
        assert key not in page("blood", "requests").text
        assert send("blood", "approve", key).status_code == 403
        assert send(hospital, "approve", key).status_code == 200
        assert send("depot", "approve", key).status_code == 200
        assert net.read().stocks["D"].held == 0
        old = net.read()
        payload = dict(action="accept", target=key, revision=old.cases[key].revision)

        def accept(_):
            return client.post(
                "/command",
                headers=sessions["new"],
                json=dict(**payload, key=str(uuid4())),
            ).status_code

        with ThreadPoolExecutor(2) as pool:
            assert sorted(pool.map(accept, range(2))) == [200, 409]
        assert accept(0) == 409
        assert net.read().stocks["D"].held == 2
        assert net.read().slots[c.proposal.choice.slot].booked == 1
        assert "Confirmed" in page("new").text
        assert "on hand" not in page("new").text
        for user, step in [
            ("depot", "dispatch"),
            (hospital, "receive"),
            (hospital, "complete"),
        ]:
            assert send(user, step, key).status_code == 200
        assert net.read().stocks["D"].units == 136
        assert "Completed" in page("new").text
        assert key in page("new", "activity").text
        assert (
            send("tower", "simulate", scenario={"disruption": "Both"}).status_code
            == 200
        )
        assert "No feasible routes" in page("tower", "simulate").text
        assert client.get("/results/csv", headers=sessions["new"]).status_code == 403
        assert (
            client.get("/results/json", headers=sessions["tower"]).json()["results"][1][
                "served"
            ]
            == 0
        )
        assert len(list(net.logs.stream())) == net.read().version
