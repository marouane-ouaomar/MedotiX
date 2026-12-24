"""A bounded Firestore aggregate gives the planner one consistent weekly snapshot."""

from hashlib import sha256

from firebase_admin import firestore

from medotix.domain import Board, Member, Role, calendar, now
from medotix.firebase import database
from medotix.locations import HOSPITALS
from medotix.workflow import Command, Conflict, apply, ensure, require


def load_board(data: dict) -> Board:
    """Expand earlier demo calendars in memory without rewriting existing records."""
    board = Board.model_validate(data)
    missing = set(HOSPITALS) - {s.site for s in board.slots.values()}
    if missing and not board.benchmark:
        extra = calendar(board.first)
        for key, slot in extra.slots.items():
            if slot.site in missing:
                board.slots[key] = slot
        for stock in board.stocks.values():
            stock.destinations.extend(
                k
                for k in extra.stocks[stock.site].destinations
                if k in missing and k not in stock.destinations
            )
    return board


def scope(member: Member) -> str:
    if member.role == Role.patient:
        return "patient." + member.uid
    return member.role.value + "." + member.org


class Network:
    def __init__(self):
        self.db = database()
        self.root = self.db.collection("networks").document("meridian")
        self.board = self.root.collection("boards").document("week")
        self.members = self.root.collection("members")
        self.logs = self.root.collection("events")

    def profile(self, uid: str, transaction=None) -> Member:
        account = self.members.document(uid).get(transaction=transaction, timeout=5)
        member = (
            Member.model_validate(account.to_dict())
            if account.exists
            else Member(uid=uid)
        )
        require(member.uid == uid)
        return member

    def read(self, transaction=None) -> Board:
        snap = self.board.get(transaction=transaction, timeout=5)
        if not snap.exists:
            raise Conflict("No demo calendar. Run the seed command.")
        return load_board(snap.to_dict())

    def history(self, member: Member) -> list[dict]:
        return [
            doc.to_dict()
            for doc in self.root.collection("feeds")
            .document(scope(member))
            .collection("items")
            .order_by("version", direction="DESCENDING")
            .limit(24)
            .stream(timeout=5)
        ]

    def commit(self, member: Member, cmd: Command):
        key = sha256(f"{member.uid}/{cmd.key}".encode()).hexdigest()
        receipt = self.logs.document(key)
        fingerprint = sha256(cmd.model_dump_json().encode()).hexdigest()
        # Compute outside the transaction. A changed version invalidates this entire draft.
        board = self.read()
        prior = receipt.get(timeout=5)
        if prior.exists:
            ensure(prior.get("fingerprint") == fingerprint, "Retry key already used.")
            return
        before = board.version
        changes = apply(board, member, cmd)
        board.version += 1
        fields = Board.model_validate(board.model_dump()).model_dump(mode="json")
        event = dict(
            version=board.version,
            stamp=now().isoformat(),
            action=cmd.action,
            role=member.role.value,
            org=member.org,
        )
        feeds: dict[str, list[str]] = {"admin.": [], scope(member): []}
        affected = [c.id for c in changes]
        order_id = (
            "SO" + cmd.key.hex[:8].upper() if cmd.action == "order" else cmd.target
        )
        if cmd.action in (
            "order",
            "authorize",
            "refuse",
            "withdraw",
            "ship",
            "deliver",
        ):
            order = board.orders[order_id]
            affected = [order.id]
            for group in (
                "admin.",
                "hospital." + order.hospital,
                "distribution." + order.depot,
            ):
                feeds[group] = affected
        for case in changes:
            keys = {
                "patient." + case.owner,
                "hospital." + case.origin,
                "hospital." + case.destination,
                "admin.",
            }
            if case.proposal:
                keys.add("distribution." + case.proposal.choice.depot)
            for target in keys:
                feeds.setdefault(target, []).append(case.id)

        @firestore.transactional
        def save(tx):
            require(self.profile(member.uid, tx) == member)
            existing = receipt.get(transaction=tx, timeout=5)
            if existing.exists:
                ensure(existing.get("fingerprint") == fingerprint)
                return
            ensure(self.read(tx).version == before)
            tx.set(self.board, fields)
            tx.create(
                receipt,
                dict(
                    **event,
                    actor=member.uid,
                    target=cmd.target,
                    fingerprint=fingerprint,
                    affected=affected,
                    serverTime=firestore.SERVER_TIMESTAMP,
                ),
            )
            for group, ids in feeds.items():
                ref = (
                    self.root.collection("feeds")
                    .document(group)
                    .collection("items")
                    .document(key)
                )
                tx.create(ref, dict(**event, ids=ids))

        save(self.db.transaction(max_attempts=3))
