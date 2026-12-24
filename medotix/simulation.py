"""Paired event experiments on synthetic schedules, independent of live reservations."""

import csv
import json
from dataclasses import dataclass
from datetime import date
from io import StringIO
from pathlib import Path
from random import Random
from time import monotonic
from typing import Literal

import numpy as np
from pydantic import Field

from medotix.allocation import LAB_ZONES, solve
from medotix.domain import SERVICES, Case, Choice, Record, calendar, day_after


class Scenario(Record):
    seed: int = Field(26, ge=0, le=99999)
    days: int = Field(5, ge=2, le=7)
    demand: float = Field(1, ge=0.5, le=2)
    outage: int = Field(0, ge=0, le=100)
    disruption: Literal["None", "D", "E", "Both"] = "None"


@dataclass(frozen=True, order=True)
class Event:
    tick: int
    order: int
    kind: str
    reference: str


START = "2027-01-04"


def arrivals(scene: Scenario) -> tuple[dict[str, Case], list[Event]]:
    random = Random(scene.seed)
    people: dict[str, Case] = {}
    events = []
    for t in range(scene.days):
        day = day_after(START, t)
        volume = round((random.randint(11, 15) + (7 if t < 2 else 0)) * scene.demand)
        for _ in range(volume):
            key = f"V{len(people):04}"
            origin = random.choices(["A", "B", "C"], [7, 2, 1])[0]
            service = (
                "Day care" if origin != "C" and random.random() < 0.24 else "Imaging"
            )
            people[key] = Case(
                id=key,
                owner=key,
                created=day,
                origin=origin,
                zone={"A": "West", "B": "Central", "C": "East"}[origin],
                service=service,
                earliest=day,
                latest=day,
                period=random.choice(["Morning", "Afternoon", "Either"]),
                accessible=random.random() < 0.2,
                radius=random.choice([8, 15, 20]),
                priority=random.choice([1, 1, 1, 2]),
                state="Waitlisted",
                eligible=["A", "B"] if service == "Day care" else ["A", "B", "C"],
            )
            events.append(Event(t, 2, "arrival", key))
            if random.random() < 0.06:
                events.append(Event(t, 3, "withdrawal", key))
        events.extend(
            [
                Event(t, 0, "receive", ""),
                Event(t, 1, "expire", ""),
                Event(t, 4, "plan", ""),
                Event(t, 5, "dispatch", ""),
            ]
        )
        if t == 2:
            events.append(Event(t, 1, "replenish", "D"))
    events.append(Event(scene.days, 0, "receive", ""))
    return people, sorted(events)


def wait_stats(waits: list[int]) -> dict:
    if not waits:
        return {"mean": None, "p90": None}
    return {
        "mean": round(float(np.mean(waits)), 3),
        "p90": round(float(np.percentile(waits, 90)), 3),
    }


class Twin:
    def __init__(self, scene: Scenario, local: bool, people: dict[str, Case]):
        self.scene = scene
        self.local = local
        self.board = calendar(START, scene.days, benchmark=True)
        for s in self.board.slots.values():
            if s.site == "A" and s.day <= day_after(START, 1):
                s.capacity = int(s.capacity * (100 - scene.outage) / 100)
        for stock in self.board.stocks.values():
            if scene.disruption in ("Both", stock.site):
                stock.enabled = False
        self.people = people
        self.queue: dict[str, Case] = {}
        self.active: dict[str, Case] = {}
        self.transit: dict[str, Choice] = {}
        self.served: dict[str, int] = {}
        self.statuses: list[str] = []
        self.expired = 0
        self.distance = 0.0
        self.delivered = 0
        self.withdrawn = 0

    def step(self, event: Event):
        day = day_after(START, event.tick)
        key = event.reference
        match event.kind:
            case "arrival":
                self.queue[key] = self.people[key]
                self.active[key] = self.people[key]
            case "withdrawal":
                del self.queue[key]
                del self.active[key]
                self.withdrawn += 1
            case "expire":
                for stock in self.board.stocks.values():
                    if stock.expiry < day:
                        self.expired += stock.units
                        stock.units = 0
            case "replenish":
                if self.board.stocks[key].enabled:
                    self.board.stocks[key].units += 20
            case "plan":
                plan = solve(
                    self.board,
                    [c for c in self.queue.values() if c.latest.isoformat() >= day],
                    day_after(day, -1),
                    self.local,
                    limit=0.45,
                )
                self.statuses.append(plan.status)
                for request, choice in plan.assignments.items():
                    self.board.slots[choice.slot].booked += 1
                    self.board.stocks[choice.depot].held += choice.units
                    self.transit[request] = choice
                    del self.queue[request]
            case "dispatch":
                for choice in self.transit.values():
                    stock = self.board.stocks[choice.depot]
                    stock.held -= choice.units
                    stock.units -= choice.units
                    self.distance += choice.freight
            case "receive":
                for request, choice in self.transit.items():
                    slot = self.board.slots[choice.slot]
                    if slot.day != day_after(day, -1):
                        raise ValueError("Shipment timing mismatch")
                    slot.booked -= 1
                    slot.used += 1
                    self.delivered += choice.units
                    self.served[request] = choice.wait + 1
                self.transit.clear()

    def run(self, events: list[Event]) -> dict:
        start = monotonic()
        for event in events:
            self.step(event)
        end = date.fromisoformat(day_after(START, self.scene.days))
        waits = {
            k: self.served.get(k, (end - c.earliest).days + 1)
            for k, c in self.active.items()
        }
        zones = {}
        for zone in LAB_ZONES:
            values = [waits[k] for k, c in self.active.items() if c.zone == zone]
            zones[zone] = dict(n=len(values), **wait_stats(values))
        count = len(self.active)
        served = len(self.served)
        capacity = sum(s.capacity for s in self.board.slots.values())
        return dict(
            strategy="Local" if self.local else "MedotiX",
            requests=count,
            withdrawn=self.withdrawn,
            served=served,
            unserved=count - served,
            coverage=round(served / max(1, count) * 100, 2),
            **wait_stats(list(waits.values())),
            unused=capacity - served,
            utilization=round(100 * served / max(1, capacity), 2),
            unmet_units=sum(SERVICES[c.service][1] for c in self.queue.values()),
            delivered=self.delivered,
            expired=self.expired,
            freight_km=round(self.distance, 2),
            zones=zones,
            seconds=round(monotonic() - start, 5),
            statuses=self.statuses,
        )


def compare(scene: Scenario) -> dict:
    people, events = arrivals(scene)
    return dict(
        parameters=scene.model_dump(),
        results=[Twin(scene, local, people).run(events) for local in (True, False)],
    )


def export_csv(run: dict) -> str:
    output = StringIO()
    rows = [{**run["parameters"], **r} for r in run["results"]]
    writer = csv.DictWriter(output, fieldnames=list(rows[0]))
    writer.writeheader()
    writer.writerows(rows)
    return output.getvalue()


if __name__ == "__main__":
    directory = Path("docs/results")
    directory.mkdir(exist_ok=True, parents=True)
    for name, scene in [
        ("standard", Scenario()),
        ("repeat", Scenario(seed=41)),
        ("stress", Scenario(disruption="Both", outage=100, demand=2)),
    ]:
        report = compare(scene)
        print(name, export_csv(report))
        (directory / f"{name}.json").write_text(json.dumps(report, indent=2))
        (directory / f"{name}.csv").write_text(export_csv(report))
