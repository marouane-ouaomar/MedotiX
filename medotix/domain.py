"""Operational contracts for the single fictional Meridian network."""

from datetime import UTC, date, datetime, timedelta
from enum import StrEnum
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator

from medotix.locations import HOSPITALS as HOSPITALS
from medotix.locations import SITES as SITES
from medotix.locations import ZONES as ZONES

SERVICES = {"Imaging": ("Kit", 2, "D"), "Day care": ("Blood pack", 1, "E")}
Service = Literal["Imaging", "Day care"]
Zone = Literal["West", "Central", "East", "Bronx", "South Brooklyn", "Staten Island"]
Hospital = Literal[
    "A", "B", "C", "F", "G", "H", "I", "J", "K", "L", "M", "N", "O", "P", "Q", "R"
]


def now() -> datetime:
    return datetime.now(UTC).replace(microsecond=0)


def day_after(day: str, n: int) -> str:
    return (date.fromisoformat(day) + timedelta(days=n)).isoformat()


class Record(BaseModel):
    model_config = ConfigDict(extra="forbid", allow_inf_nan=False)


class Role(StrEnum):
    patient = "patient"
    hospital = "hospital"
    distribution = "distribution"
    admin = "admin"


class Member(Record):
    uid: str
    role: Role = Role.patient
    org: str = ""
    network: Literal["meridian"] = "meridian"

    @model_validator(mode="after")
    def valid_org(self):
        allowed = {
            Role.patient: ("",),
            Role.admin: ("",),
            Role.hospital: HOSPITALS,
            Role.distribution: ("D", "E"),
        }
        if self.org not in allowed[self.role]:
            raise ValueError("Unknown membership")
        return self


class Preference(Record):
    service: Service
    origin: Hospital
    zone: Zone
    earliest: date
    latest: date
    period: Literal["Either", "Morning", "Afternoon"] = "Either"
    radius: int = Field(20, ge=1, le=30)
    accessible: bool = False
    chosen: str = Field("", max_length=60)

    @model_validator(mode="after")
    def dates(self):
        if not 0 <= (self.latest - self.earliest).days <= 13:
            raise ValueError("Check the requested dates")
        return self


class Slot(Record):
    site: Hospital
    service: Service
    day: str
    period: Literal["Morning", "Afternoon"]
    capacity: int = Field(ge=0, le=100)
    booked: int = Field(0, ge=0)
    used: int = Field(0, ge=0)

    @property
    def key(self) -> str:
        return f"{self.site}.{self.service.replace(' ', '')}.{self.day}.{self.period}"

    @property
    def free(self) -> int:
        return self.capacity - self.booked - self.used

    @model_validator(mode="after")
    def valid(self):
        date.fromisoformat(self.day)
        if self.free < 0 or (self.service == "Day care" and self.site == "C"):
            raise ValueError("Invalid window")
        return self


class Stock(Record):
    site: Literal["D", "E"]
    units: int = Field(ge=0, le=5000)
    held: int = Field(0, ge=0)
    floor: int = Field(ge=0)
    expiry: str
    enabled: bool = True
    destinations: list[Hospital]

    @property
    def free(self) -> int:
        return max(0, self.units - self.held - self.floor) if self.enabled else 0

    @model_validator(mode="after")
    def valid(self):
        date.fromisoformat(self.expiry)
        if self.held > self.units or self.held and self.held + self.floor > self.units:
            raise ValueError("Stock commitment exceeds available supply")
        return self


class Choice(Record):
    slot: str
    depot: str
    units: int = Field(gt=0)
    travel: float = Field(ge=0)
    freight: float = Field(ge=0)
    wait: int = Field(ge=0)
    pressure: float = Field(ge=0)
    cost: float = Field(ge=0)


class Proposal(Record):
    choice: Choice
    alternatives: list[Choice]
    run: str
    snapshot: int
    proposed: str
    expires: str
    hospital: bool = False
    supplier: bool = False
    consent: bool = False
    shipment: Literal[
        "Proposed", "Reserved", "Dispatched", "Received", "Consumed", "Released"
    ] = "Proposed"
    evidence: str


class Case(Preference):
    id: str
    owner: str
    created: str
    state: Literal[
        "Requested",
        "Waitlisted",
        "Offered",
        "Accepted",
        "Confirmed",
        "Completed",
        "Cancelled",
        "Expired",
        "Declined",
    ] = "Requested"
    priority: Literal[1, 2] = 1
    eligible: list[Hospital] = []
    proposal: Proposal | None = None
    note: str = ""
    revision: int = 0

    @property
    def destination(self) -> str:
        return self.proposal.choice.slot.split(".")[0] if self.proposal else self.origin


class SupplyOrder(Record):
    id: str
    hospital: Hospital
    depot: Literal["D", "E"]
    units: int = Field(ge=1, le=500)
    created: str
    status: Literal[
        "Pending", "Approved", "Declined", "Cancelled", "Dispatched", "Received"
    ] = "Pending"
    revision: int = 0


class Board(Record):
    schema_version: Literal[1] = 1
    first: str
    version: int = 0
    slots: dict[str, Slot]
    stocks: dict[str, Stock]
    cases: dict[str, Case] = Field(default_factory=dict, max_length=60)
    plan: dict = {}
    experiment: dict = {}
    orders: dict[str, SupplyOrder] = Field(default_factory=dict, max_length=120)
    benchmark: bool = False

    @model_validator(mode="after")
    def validate_links(self):
        if set(self.stocks) != {"D", "E"} or any(
            i != x.site for i, x in self.stocks.items()
        ):
            raise ValueError("Invalid stock ledger")
        if any(i != s.key for i, s in self.slots.items()):
            raise ValueError("Invalid calendar")
        completed = {k: 0 for k in self.slots}
        commitments: set[tuple[str, str, str]] = set()
        reservations = {k: 0 for k in self.slots}
        held = {k: 0 for k in self.stocks}
        for ref, order in self.orders.items():
            if (
                ref != order.id
                or order.hospital not in self.stocks[order.depot].destinations
            ):
                raise ValueError("Invalid supply request")
            if order.status == "Approved":
                held[order.depot] += order.units
        for key, c in self.cases.items():
            if c.id != key:
                raise ValueError("Request reference mismatch")
            p = c.proposal
            if c.state in ("Offered", "Accepted", "Confirmed", "Completed"):
                if not p or p.choice.slot not in self.slots:
                    raise ValueError("Missing proposal")
                slot = self.slots[p.choice.slot]
                if (
                    slot.service != c.service
                    or (p.choice.units, p.choice.depot) != SERVICES[c.service][1:]
                    or slot.site not in c.eligible
                ):
                    raise ValueError("Invalid proposal links")
                if c.state in ("Confirmed", "Completed") and not (
                    p.hospital and p.consent and p.supplier
                ):
                    raise ValueError("Approval missing")
                if c.state in ("Offered", "Accepted") and (
                    p.shipment != "Proposed" or p.consent != (c.state == "Accepted")
                ):
                    raise ValueError("Offer state mismatch")
                if c.state == "Completed":
                    if p.shipment != "Consumed":
                        raise ValueError("Missing resource usage")
                    completed[slot.key] += 1
                if c.state == "Confirmed":
                    commitment = (c.owner, slot.day, slot.period)
                    if commitment in commitments:
                        raise ValueError("Overlapping bookings")
                    commitments.add(commitment)
                    reservations[slot.key] += 1
                    if p.shipment == "Reserved":
                        held[p.choice.depot] += p.choice.units
                    elif p.shipment not in ("Dispatched", "Received"):
                        raise ValueError("Reservation missing")
        if any(self.slots[k].booked != n for k, n in reservations.items()) or any(
            self.stocks[k].held != n for k, n in held.items()
        ):
            raise ValueError("Unbalanced commitments")
        if any(self.slots[k].used != n for k, n in completed.items()):
            raise ValueError("Usage differs from completed visits")
        return self


def calendar(first: str, days: int = 7, *, benchmark: bool = False) -> Board:
    slots = {}
    for d in range(days):
        for site in HOSPITALS[:3] if benchmark else HOSPITALS:
            for service in SERVICES:
                if service == "Day care" and site == "C":
                    continue
                for period in ("Morning", "Afternoon"):
                    capacity = (
                        {"A": 1, "B": 5}.get(site, 2) if service == "Imaging" else 2
                    )
                    s = Slot(
                        site=site,
                        service=service,
                        day=day_after(first, d),
                        period=period,
                        capacity=capacity,
                    )
                    slots[s.key] = s
    return Board(
        benchmark=benchmark,
        first=first,
        slots=slots,
        stocks={
            "D": Stock(
                site="D",
                units=138,
                floor=8,
                expiry=day_after(first, days + 2),
                destinations=list(HOSPITALS[:3] if benchmark else HOSPITALS),
            ),
            "E": Stock(
                site="E",
                units=26,
                floor=2,
                expiry=day_after(first, 3),
                destinations=["A", "B"]
                if benchmark
                else [k for k in HOSPITALS if k != "C"],
            ),
        },
    )
