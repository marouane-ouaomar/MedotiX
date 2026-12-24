"""Decision views for capacity, demand and depot inventory."""

from collections import defaultdict
from xml.etree.ElementTree import Element

from markupsafe import Markup

from medotix.components import action, node, render
from medotix.domain import Role, Slot
from medotix.locations import SITES
from medotix.presentation import readable


def metrics(items: list[tuple[str, int]]) -> Element:
    cards = [
        node("div", label, node("strong", value), class_="glass")
        for label, value in items
    ]
    return node("div", *cards, class_="grid")


def graph(chart: dict) -> Element:
    """Describe the same daily values to keyboard and screen reader users."""
    days = chart["forecast"]
    description = "Expected visits by day. " + ", ".join(map(str, days))
    svg = node(
        "svg",
        node("title", description),
        node("desc", "History. " + ", ".join(map(str, chart["recent"]))),
        viewBox="0 0 560 142",
        role="img",
        aria_label=description,
    )
    svg.append(node("path", d="M20 28H540M20 76H540M20 124H540M260 10V132"))
    svg.append(node("polygon", points=chart["band"]))
    svg.append(node("polyline", points=chart["past"], fill="none", stroke_width=3))
    svg.append(
        node(
            "polyline",
            points=chart["prediction"],
            fill="none",
            stroke_width=3,
            stroke_dasharray="6 5",
        )
    )
    for x, label in ((20, "History"), (280, "Forecast"), (490, "Day 7")):
        svg.append(node("text", label, x=x, y=140, fill="#506972", font_size=12))
    return svg


def review(ctx: dict) -> Element:
    focus = ctx["focus"]
    chart = ctx["chart"]
    title = f"{SITES[focus['site']]} · {focus['service']}"
    peak = chart["forecast"].index(chart["peak"]) + 1
    caption = f"Peak of {chart['peak']} visits on day {peak}"
    card = node(
        "article",
        node("h2", title),
        graph(chart),
        node("small", caption),
        class_="glass",
    )
    if ctx["section"] == "forecast":
        card.append(
            node(
                "p",
                f"{focus['method']} · Shading shows typical daily error of "
                f"{chart['error']} visits. Longer projections can vary more.",
            )
        )
    gap = focus["gap"]
    free = focus["free"]
    message = f"{gap} above capacity" if gap else "Within capacity"
    supply = ctx["role"] == Role.distribution
    target = "inventory" if supply else "capacity"
    label = "Review stock" if supply else "View capacity"
    detail = node(
        "article",
        node("small", "Capacity review"),
        node("h2", readable(focus["day"])),
        node("strong", f"{focus['expected']} expected"),
        node("p", f"{free} open places · {message}"),
        node("button", label, data_view=target),
        class_="glass",
    )
    return node("div", card, detail, class_="pair")


def count_form(
    command: str, target: str, revision: int, title: str, current: int, minimum: int
) -> Element:
    capacity = command == "capacity"
    entry = node(
        "input",
        type="number",
        name="amount",
        min=minimum,
        max=100 if capacity else 5000,
        value=current,
        required=True,
    )
    return node(
        "form",
        node("label", title, entry),
        node("button", "Set capacity" if capacity else "Update count"),
        class_="adjust row",
        data_action=command,
        data_target=target,
        data_rev=revision,
    )


def windows(slots: list[Slot], revision: int) -> Element:
    """Group the editor by day so only the selected date exposes its inputs."""
    by_day: dict[str, list[Slot]] = defaultdict(list)
    for slot in slots:
        by_day[slot.day].append(slot)
    panel = node(
        "details", node("summary", "Adjust appointment windows"), class_="panel"
    )
    for day, group in sorted(by_day.items()):
        free = sum(s.free for s in group)
        label = f"{readable(day)} · {free} open"
        date_panel = node("details", node("summary", label), class_="more")
        for slot in group:
            title = f"{slot.period} · {slot.service} · {slot.free} open"
            date_panel.append(
                count_form(
                    "capacity",
                    slot.key,
                    revision,
                    title,
                    slot.capacity,
                    slot.used + slot.booked,
                )
            )
        panel.append(date_panel)
    return panel


def demand_table(rows: list[dict], hospital: bool) -> Element:
    columns = {
        "day": "Day",
        "site": "Hospital",
        "service": "Service",
        "expected": "Expected",
        "free": "Free",
        "booked": "Reserved",
        "used": "Used",
        "capacity": "Capacity",
        "gap": "Gap",
        "needed": "Units",
    }
    if hospital:
        del columns["site"]
    labels = node("tr", *(node("th", label, scope="col") for label in columns.values()))
    body = node("tbody")
    for item in sorted(
        rows, key=lambda r: (r["day"], -r["gap"], r["site"], r["service"])
    ):
        display = dict(item, day=readable(item["day"]), site=SITES[item["site"]])
        line = node("tr")
        for key in columns:
            value = display[key]
            if key == "gap" and value:
                value = node("b", value)
            line.append(node("td", value))
        body.append(line)
    table = node(
        "table", node("thead", labels), body, aria_label="Daily demand and capacity"
    )
    return node("div", table, class_="glass scroll", tabindex=0)


def planning(ctx: dict) -> list[Element]:
    controls = []
    if ctx["section"] == "capacity":
        if ctx["role"] == Role.admin and ctx["advance"]:
            text = "Open seven days from tomorrow. Existing requests keep their dates. Unused past windows close."
            controls.append(
                node(
                    "div",
                    node("p", text),
                    action("advance", "", ctx["version"]),
                    class_="panel",
                )
            )
        if ctx.get("windows"):
            controls.append(windows(ctx["windows"], ctx["version"]))
    days = node(
        "input",
        name="days",
        type="number",
        min=1,
        max=7,
        value=ctx["days"],
        required=True,
    )
    controls.append(
        node(
            "form",
            node("label", "Planning days", days),
            node("button", "Update period"),
            id="range",
            class_="row",
        )
    )
    controls.append(demand_table(ctx["rows"], ctx["role"] == Role.hospital))
    return controls


def inventory(ctx: dict, stock: dict) -> Element:
    free = stock["free"]
    total = stock["units"]
    counts = [
        f"{total} on hand",
        f"{stock['held']} reserved",
        f"{stock['floor']} protected",
        f"{free} available",
        f"{stock['pending']} requested",
    ]
    expiry = "Expires " + stock["expiry"]
    if stock["risk"]:
        expiry += " · Check expiry"
    card = node(
        "article",
        node("h2", f"{stock['source']} · {stock['name']}"),
        node("p", " · ".join(counts)),
        node(
            "meter", free, value=free, max=max(total, 1), aria_label="Available units"
        ),
        node("p", expiry),
        class_="glass",
    )
    if ctx["role"] == Role.distribution:
        if stock["renew"]:
            card.append(action("replace_lot", ctx["org"], ctx["version"]))
        card.append(
            count_form(
                "supply",
                ctx["org"],
                ctx["version"],
                "Counted units",
                total,
                stock["floor"] + stock["held"],
            )
        )
    details = node("details", node("summary", "Coverage and demand"), class_="more")
    details.append(node("p", ", ".join(stock["destinations"])))
    days = ctx["days"]
    summary = f"{days} day demand · {stock['demand']} units · {stock['shortage']} short · {stock['surplus']} remaining"
    details.append(node("p", summary))
    card.append(details)
    return card


def allocation_summary(plan: dict) -> Element:
    title = f"{plan['assigned']} offers · {plan['unmet']} unresolved"
    details = node("details", node("summary", title), class_="panel")
    details.append(node("p", f"{readable(plan['stamp'])} · {plan['status']}"))
    if plan.get("impact"):
        local = plan["impact"]["local"]
        joint = plan["impact"]["joint"]
        for name, result in (("Network", joint), ("Local", local)):
            details.append(
                node(
                    "p",
                    f"{name} · {result['visits']} visits · {result['distance']} km projected freight",
                )
            )
        details.append(node("small", "Assumes all offers receive approval."))
    return details


def operations(ctx: dict) -> Markup:
    section = ctx["section"]
    panels = []
    if section == "overview":
        panels.append(metrics(ctx["metrics"]))
    if section in ("overview", "forecast"):
        panels.append(review(ctx))
    if section in ("capacity", "forecast"):
        panels.extend(planning(ctx))
    if section == "inventory":
        panels.extend(inventory(ctx, item) for item in ctx["stock"])
    if ctx["role"] == Role.admin and section == "overview":
        panels.append(
            node("button", "Explore network map", data_view="map", class_="mapLink")
        )
        experiment = ctx.get("experiment")
        if experiment:
            settings = experiment["parameters"]
            panels.append(
                node(
                    "small",
                    f"Latest simulation · {readable(experiment['stamp'])} · "
                    f"Demand factor {settings['demand']} · Blocked supply {settings['disruption']}",
                )
            )
    if ctx.get("plan") and section in ("overview", "requests"):
        panels.append(allocation_summary(ctx["plan"]))
    return render(*panels)
