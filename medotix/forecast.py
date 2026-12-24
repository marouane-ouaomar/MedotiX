"""Rolling daily prediction with a known synthetic referral calendar."""

import json
from datetime import date, timedelta
from pathlib import Path

import numpy as np
import pandas as pd
import sklearn
from sklearn.linear_model import Ridge

from medotix.domain import HOSPITALS, SERVICES, Board, day_after

FEATURES = ["sin", "cos", "campaign", "lag1", "lag7", "recent"]
MODEL = Path(__file__).with_name("forecast.json")
DAYS = 364


def series_keys():
    for site in HOSPITALS:
        for service in SERVICES:
            if site != "C" or service != "Day care":
                yield site, service


def campaign(index: int, site: str, service: str) -> int:
    return int(site == "A" and service == "Imaging" and index % 28 < 2)


def generate(seed: int = 26, days: int = DAYS, shock: float = 8) -> pd.DataFrame:
    rng = np.random.default_rng(seed)
    records = []
    for site, service in series_keys():
        base = (
            {"A": 5, "B": 3, "G": 4, "J": 3}.get(site, 2) if service == "Imaging" else 2
        )
        for i in range(days):
            mean = (
                base
                + 1.4 * np.cos(i * 2 * np.pi / 7)
                + shock * campaign(i, site, service)
            )
            count = int(rng.poisson(max(0.3, mean)))
            records.append(
                dict(
                    day=date(2025, 1, 6) + timedelta(i),
                    site=site,
                    service=service,
                    demand=count,
                    usage=count * SERVICES[service][1],
                )
            )
    return pd.DataFrame(records)


def clean(raw: pd.DataFrame) -> pd.DataFrame:
    data = raw.copy()
    data["day"] = pd.to_datetime(data.day, errors="raise")
    keys = ["site", "service", "day"]
    if data.isnull().any().any() or data.duplicated(keys).any():
        raise ValueError("Missing or duplicate record")
    if (data.demand < 0).any() or (data.demand % 1 != 0).any():
        raise ValueError("Demand must be a count")
    if set(zip(data.site, data.service)) != set(series_keys()):
        raise ValueError("Unexpected service coverage")
    need = data.service.map(lambda name: SERVICES[name][1]) * data.demand
    if (need != data.usage).any():
        raise ValueError("Usage differs from the approved catalogue")
    grid = pd.date_range(data.day.min(), data.day.max())
    for _, group in data.groupby(keys[:2]):
        if not grid.equals(pd.DatetimeIndex(group.day.sort_values())):
            raise ValueError("Missing days")
    return data.sort_values(keys)


def features(history: list, i: int, site: str, service: str) -> list:
    phase = i * 2 * np.pi / 7
    return [
        np.sin(phase),
        np.cos(phase),
        campaign(i, site, service),
        history[-1],
        history[-7],
        np.mean(history[-7:]),
    ]


def score(y, estimate) -> dict:
    error = np.asarray(estimate) - np.asarray(y)
    return {
        "mae": round(float(np.abs(error).mean()), 3),
        "rmse": round(float(np.sqrt(np.mean(error**2))), 3),
        "n": len(error),
    }


def fit(series: pd.DataFrame, site: str, service: str) -> dict:
    history = series.demand.tolist()
    x = np.array(
        [features(history[:i], i, site, service) for i in range(7, len(history))]
    )
    y = np.asarray(history[7:])
    if len(y) < 140:
        raise ValueError("Need at least 147 days")
    # Select on a separate validation period before measuring the final test.
    model = Ridge(alpha=2).fit(x[:-84], y[:-84])
    validation = x[-84:-56]
    errors = score(y[-84:-56], model.predict(validation))
    naive = score(y[-84:-56], validation[:, 4])
    chosen = "Ridge" if errors["mae"] < naive["mae"] else "Seasonal"
    model.fit(x[:-56], y[:-56])
    test = x[-56:]
    ridge = model.predict(test).clip(0)
    seasonal = test[:, 4]
    residual = np.abs(y[-56:] - (ridge if chosen == "Ridge" else seasonal))
    model.fit(x, y)
    path = history.copy()
    for i in range(len(history), len(history) + 14):
        point = (
            model.predict([features(path, i, site, service)])[0]
            if chosen == "Ridge"
            else path[-7]
        )
        path.append(max(0, float(point)))
    return dict(
        method=chosen,
        train=len(y) - 56,
        validation=28,
        baseline=score(y[-56:], seasonal),
        ridge=score(y[-56:], ridge),
        typical_error=round(float(np.quantile(residual, 0.9)), 2),
        weights=model.coef_.tolist(),
        intercept=float(model.intercept_),
        recent=history[-7:],
        projection=[round(float(v), 2) for v in path[-14:]],
    )


def train(seed: int = 26) -> dict:
    raw = generate(seed)
    Path("data").mkdir(exist_ok=True)
    raw.to_csv("data/history.csv", index=False)
    data = clean(raw)
    report = dict(
        seed=seed,
        version=1,
        days=DAYS,
        features=FEATURES,
        sklearn=sklearn.__version__,
        series={},
    )
    for (site, service), frame in data.groupby(["site", "service"]):
        report["series"][site + service] = fit(frame, site, service)
    MODEL.write_text(json.dumps(report, indent=2), encoding="utf8")
    return report


def load() -> dict:
    return json.loads(MODEL.read_text(encoding="utf8"))["series"]


def outlook(board: Board, days: int = 7) -> list[dict]:
    """Compare expected new workload with remaining windows on the scenario clock."""
    models = load()
    rows = []
    for site, service in series_keys():
        model = models[site + service]
        for offset in range(days):
            day = day_after(board.first, offset)
            group = [
                s
                for s in board.slots.values()
                if (s.site, s.service, s.day) == (site, service, day)
            ]
            if not group:
                continue
            free = sum(s.free for s in group)
            demand = round(model["projection"][offset])
            rows.append(
                dict(
                    day=day,
                    site=site,
                    service=service,
                    expected=demand,
                    free=free,
                    booked=sum(s.booked for s in group),
                    used=sum(s.used for s in group),
                    capacity=sum(s.capacity for s in group),
                    gap=max(0, demand - free),
                    needed=demand * SERVICES[service][1],
                    error=model["typical_error"],
                    method=model["method"],
                )
            )
    return rows


def pressures(board: Board) -> dict:
    return {
        (r["site"], r["service"], r["day"]): r["expected"] / max(1, r["free"])
        for r in outlook(board, 14)
    }


if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser()
    parser.add_argument("--seed", type=int, default=26)
    for key, m in train(parser.parse_args().seed)["series"].items():
        print(key, m["method"], m["baseline"], m["ridge"])
