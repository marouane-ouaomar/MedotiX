"""Server rendered workspace controls over role filtered presentation data."""

import json
from xml.etree.ElementTree import Element, tostring

from markupsafe import Markup

from medotix.domain import Role, SupplyOrder
from medotix.locations import SITES
from medotix.presentation import LABELS, readable


def node(tag: str, *children, **attrs) -> Element:
    """Build a tree with native text nodes. Only internal callers choose tag names."""
    element = Element(tag)
    for name, value in attrs.items():
        if value is None or value is False:
            continue
        key = name.rstrip("_").replace("_", "-")
        element.set(key, key if value is True else str(value))
    previous = None
    for child in children:
        if child is None:
            continue
        if isinstance(child, Element):
            element.append(child)
            previous = child
        elif previous is None:
            element.text = (element.text or "") + str(child)
        else:
            previous.tail = (previous.tail or "") + str(child)
    return element


def render(*elements: Element) -> Markup:
    # Serialize once, after escaping every text node and attribute in the tree.
    return Markup(
        "".join(tostring(e, encoding="unicode", method="html") for e in elements)
    )


def row(*children, **attrs):
    return node("div", *children, class_="row", **attrs)


def badge(status: str, tone: str = "") -> Element:
    return node("span", status, class_=("state " + tone).strip())


def action(name: str, target: str, revision: int, label: str = "") -> Element:
    primary = name in {
        "approve",
        "accept",
        "review",
        "dispatch",
        "receive",
        "complete",
        "authorize",
        "ship",
        "deliver",
    }
    return node(
        "button",
        label or LABELS[name],
        data_command=name,
        data_target=target,
        data_rev=revision,
        class_="primary" if primary else "subtle",
    )


def filter_bar(ctx: dict) -> Element:
    counts = ctx["counts"]
    states = sorted(counts)
    if ctx["status"] and ctx["status"] not in counts:
        states.append(ctx["status"])
    filters = node(
        "form",
        node(
            "input",
            aria_label="Find request",
            name="query",
            placeholder="Search requests",
            value=ctx["query"],
            maxlength=50,
        ),
        node(
            "select",
            node("option", "All statuses", value=""),
            *(
                node(
                    "option",
                    f"{state} ({counts.get(state, 0)})",
                    value=state,
                    selected=state == ctx["status"],
                )
                for state in states
            ),
            aria_label="Status",
            name="status",
        ),
        node("button", "Filter"),
        id="filter",
        class_="row",
    )
    return node(
        "div",
        node("h2", "Service requests ", node("span", ctx["total"], class_="total")),
        filters,
        class_="row spread queue",
    )


def offer_details(record: dict) -> Element:
    timing = [record["stamp_proposed"], record["run"]]
    if record["state"] in ("Offered", "Accepted"):
        timing.append(f"Expires by {record['expires']} or the visit day")
    panel = node(
        "details",
        node(
            "summary", "Why this offer?" if record.get("evidence") else "Offer details"
        ),
        node("p", " · ".join(timing)),
        class_="more",
    )
    if "slot_id" in record:
        panel.append(node("p", f"{record['slot_id']} · Snapshot {record['snapshot']}"))
    if "evidence" in record:
        panel.append(node("p", record["evidence"]))
        for key in record["alternatives"]:
            site, _, day, period = key.split(".")
            panel.append(
                node("p", f"Alternative · {SITES[site]} · {readable(day)} · {period}")
            )
    return panel


def alternatives(record: dict) -> Element:
    preferences = json.dumps(
        [record[k] for k in ("title", "zone", "radius", "accessible")]
    )
    panel = node(
        "details",
        node("summary", "Other times"),
        node("p", "Choosing another time replaces this request."),
        class_="more",
    )
    for choice in record["choices"]:
        text = f"{choice['name']} · {choice['day']} · {choice['period']} · {choice['km']} km"
        panel.append(
            node(
                "button",
                text,
                data_choice=choice["key"],
                data_rev=record["revision"],
                data_target=record["id"],
                data_pref=preferences,
            )
        )
    return panel


def case_controls(record: dict) -> Element:
    controls = row()
    for name in record["actions"]:
        if name == "review":
            controls.append(
                node(
                    "label",
                    "Priority",
                    node(
                        "select",
                        node("option", 1),
                        node("option", 2),
                        class_="priority",
                    ),
                    class_="inline",
                )
            )
        controls.append(action(name, record["id"], record["revision"]))
    return controls


def appointment(record: dict, expand: bool) -> Element:
    line = [record["id"]]
    if "slot" in record:
        line.append(record["slot"])
    elif "earliest" in record:
        line.extend((record["earliest"], record["period"]))
    if record["past"]:
        line.append("Past dates")
    heading = node(
        "span",
        node("b", record["title"]),
        " · ",
        record["site"],
        node("small", " · ".join(line)),
    )
    body = node("div", class_="caseBody")
    if "slot" in record:
        if "travel" in record:
            body.append(node("p", f"{record['travel']} km from your area"))
        if "depot" in record:
            body.append(
                node(
                    "p",
                    f"{record['quantity']} units from {record['depot']} · {record['distance']} km",
                )
            )
        body.append(
            row(
                *(
                    badge(label, "Confirmed" if label.endswith("approved") else "")
                    for label in record["approvals"]
                ),
                badge(record["shipment"]),
            )
        )
    elif "origin" in record:
        terms = [
            record["origin"],
            f"{record['earliest']} to {record['latest']}",
            record["zone"],
            f"{record['radius']} km",
        ]
        if record["accessible"]:
            terms.append("Step free")
        body.append(node("p", " · ".join(terms)))
    if "requirement" in record:
        body.append(
            node(
                "p",
                f"{record['quantity']} × {record['requirement']} · Priority {record['priority']}",
            )
        )
    if record["past"]:
        body.append(
            node("p", "The patient can reschedule for a future date.", class_="muted")
        )
    elif record["note"]:
        body.append(node("p", record["note"], class_="muted"))
    if record["actions"]:
        body.append(case_controls(record))
    if "slot" in record:
        body.append(offer_details(record))
    if record.get("choices"):
        body.append(alternatives(record))
    status = record["state"]
    return node(
        "details",
        node("summary", heading, badge(status, status)),
        body,
        data_case=record["id"],
        open=expand,
    )


def queue(ctx: dict) -> Markup:
    records = ctx["records"]
    content = node("section", class_="panel list")
    for record in records:
        content.append(appointment(record, ctx["total"] == 1))
    if not records:
        message = (
            "No matching requests."
            if ctx["status"] or ctx["query"]
            else "No requests yet."
        )
        content.append(node("p", message))
    parts = [filter_bar(ctx), content]
    page = ctx["page"]
    if page > 1:
        parts.append(node("button", "Previous", data_page=page - 1))
    if ctx["total"] > page * 8:
        parts.append(node("button", "Next", data_page=page + 1))
    return render(*parts)


def supply_form(ctx: dict) -> Element:
    sources = sorted(ctx["sources"], key=lambda s: (not s["free"], s["key"]))
    summary = node("summary", "Request supplies")
    panel = node(
        "details", summary, id="new-order", class_="panel new", open=not ctx["orders"]
    )
    if not sources:
        panel.append(node("p", "There are no enabled supply routes for this hospital."))
        return panel
    selector = node("select", name="depot", required=True)
    for source in sources:
        name = f"{source['name']} · {source['item']}"
        if source["expired"]:
            name += " · Expired"
        selector.append(
            node("option", name, value=source["key"], data_free=source["free"])
        )
    quantity = node(
        "input", name="amount", type="number", min=1, max=500, value=1, required=True
    )
    panel.append(
        node(
            "form",
            node("label", "Source and item", selector),
            node("label", "Units", quantity),
            node("button", "Send request", class_="primary"),
            id="order",
            data_rev=ctx["version"],
            class_="row",
        )
    )
    panel.append(node("small", id="available", role="status"))
    return panel


def decision_hint(order: SupplyOrder, info: dict) -> tuple[str, bool]:
    """Explain stock conflicts before submission. The transaction rechecks the ledger."""
    if order.status not in ("Pending", "Approved"):
        if order.status == "Dispatched":
            return "Awaiting hospital receipt", False
        return "", False
    if info["expired"]:
        return "Supplier must replace the expired lot", True
    if order.status == "Approved":
        return f"{order.units} reserved · Awaiting dispatch", False
    remaining = info["available"] - order.units
    if remaining < 0:
        return f"{-remaining} more units needed above reserve", True
    return f"{remaining} units would remain available after approval", False


def supply_record(info: dict) -> Element:
    order: SupplyOrder = info["order"]
    title = "Imaging kit" if order.depot == "D" else "Blood pack"
    route = f"{SITES[order.depot]} → {SITES[order.hospital]}"
    reference = f"{order.id} · {info['km']} km · {readable(order.created)}"
    details = node(
        "div",
        node("b", f"{order.units} × {title}"),
        node("p", route),
        node("small", reference),
    )
    controls = row()
    hint, blocked = decision_hint(order, info)
    for name in info["actions"]:
        if blocked and name in ("authorize", "ship"):
            continue
        controls.append(action(name, order.id, order.revision))
    if hint:
        details.append(node("small", hint))
    active = order.status in ("Pending", "Approved", "Dispatched")
    return node(
        "article",
        node("div", details, class_="orderInfo"),
        badge(order.status, order.status),
        controls,
        class_="order",
        data_status="Open" if active else "Closed",
    )


def supplies(ctx: dict) -> Markup:
    orders = ctx["orders"]
    blocks = []
    if ctx["role"] == Role.hospital:
        blocks.append(supply_form(ctx))
    filters = node(
        "select",
        *(node("option", name) for name in ("All", "Open", "Closed")),
        id="order-filter",
    )
    blocks.append(
        node(
            "div",
            node("h2", "Supply requests"),
            node("label", "Show", filters, class_="inline"),
            class_="row spread",
        )
    )
    listing = node("div", class_="list panel")
    for info in orders:
        listing.append(supply_record(info))
    listing.append(
        node(
            "p",
            "No supply requests here yet.",
            class_="order-empty",
            hidden=bool(orders),
        )
    )
    blocks.append(listing)
    blocks.append(
        node(
            "p",
            "Approval reserves stock. Dispatch deducts it. The hospital confirms delivery.",
            class_="muted",
        )
    )
    return render(*blocks)
