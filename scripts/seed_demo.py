"""Create isolated emulator accounts or bind explicitly supplied hosted UIDs."""

import argparse
import json
import os
import secrets
from pathlib import Path
from urllib.request import Request, urlopen

from firebase_admin import auth

from medotix.domain import Case, Member, calendar, day_after, now
from medotix.firebase import AUTH_HOST, DB_HOST, LOCAL, PROJECT
from medotix.repository import Network

ROLES = {
    "patient": ("patient", ""),
    "atlas": ("hospital", "A"),
    "bay": ("hospital", "B"),
    "cedar": ("hospital", "C"),
    "depot": ("distribution", "D"),
    "blood": ("distribution", "E"),
    "tower": ("admin", ""),
    "woodhull": ("hospital", "F"),
    "harlem": ("hospital", "G"),
    "kings": ("hospital", "H"),
    "brooklyn": ("hospital", "I"),
    "flushing": ("hospital", "J"),
    "jacobi": ("hospital", "K"),
    "lincoln": ("hospital", "L"),
    "northbronx": ("hospital", "M"),
    "queens": ("hospital", "N"),
    "southbrooklyn": ("hospital", "O"),
    "staten": ("hospital", "P"),
    "lenox": ("hospital", "Q"),
    "foresthills": ("hospital", "R"),
}


def reset():
    if not LOCAL:
        raise RuntimeError("Only isolated emulators can be reset")
    for host, path in [
        (DB_HOST, "databases/(default)/documents"),
        (AUTH_HOST, "accounts"),
    ]:
        req = Request(
            f"http://{host}/emulator/v1/projects/{PROJECT}/{path}", method="DELETE"
        )
        with urlopen(req, timeout=10) as response:
            response.read()


def seed():
    net = Network()
    if net.board.get(timeout=5).exists:
        raise RuntimeError(
            "Calendar already exists. Use an isolated emulator reset if appropriate."
        )
    first = day_after(now().date().isoformat(), 2)
    board = calendar(first)
    batch = net.db.batch()
    accounts = {}
    hosted = {} if LOCAL else json.loads(os.environ["DEMO_UIDS"])
    if not LOCAL and (
        set(hosted) != set(ROLES) or len(set(hosted.values())) != len(ROLES)
    ):
        raise ValueError("Supply distinct verified demo accounts")
    for name, (role, org) in ROLES.items():
        if LOCAL:
            email = f"{name}@medotix.example"
            password = secrets.token_urlsafe(18)
            user = auth.create_user(email=email, password=password)
            accounts[name] = {"email": email, "password": password, "uid": user.uid}
        else:
            user = auth.get_user(hosted[name])
        member = Member(uid=user.uid, role=role, org=org)
        batch.create(net.members.document(user.uid), member.model_dump(mode="json"))
        if name == "patient":
            patient = user.uid
    for index in range(8):
        service = "Day care" if index == 7 else "Imaging"
        key = f"MR{index + 1:03}"
        board.cases[key] = Case(
            id=key,
            owner=patient if index == 0 else f"synthetic{index}",
            created=now().isoformat(),
            zone="Central" if index == 0 else "West",
            origin="A",
            service=service,
            earliest=first,
            latest=first,
            period="Morning" if index == 0 else "Either",
            eligible=["A", "B"],
            state="Waitlisted",
            note="Approved for planning.",
        )
    batch.create(net.board, board.model_dump(mode="json"))
    batch.commit(timeout=10)
    if LOCAL:
        dest = Path(".local/accounts.json")
        dest.parent.mkdir(exist_ok=True)
        dest.write_text(json.dumps(accounts, indent=2))
        print("Local logins saved privately in .local/accounts.json")
    print("Calendar starts", first)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--reset", action="store_true")
    parser.add_argument("--hosted", action="store_true")
    args = parser.parse_args()
    if args.hosted == LOCAL:
        parser.error("Check environment and seed mode")
    if args.reset:
        reset()
    seed()
