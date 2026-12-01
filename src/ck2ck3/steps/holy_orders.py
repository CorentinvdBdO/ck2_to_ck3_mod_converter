"""Step ``holy_orders``: CK2 ``holy_order = yes`` titles as CK3 1.21 holy orders.

A CK3 holy order is an engine object (leased barony, faith, leader), not a
title with a government. Vanilla seeds the historical ones at game start with
``create_holy_order`` + a ``common/holy_orders`` type whose ``title`` is the
order's title; that type "will be ignored if the title is already held"
(``game/common/holy_orders/_holy_orders.info``), so ``history_titles`` leaves
the title unheld and this step creates the order from the CK2 holder at the
bookmark. Rules and counts: ``docs/step_landless_titles.md``.

Outputs (all additive, none replaces a vanilla file):

* ``common/holy_orders/<prefix>_holy_orders.txt`` — one type per created order;
* ``common/scripted_effects/<prefix>_holy_order_effects.txt`` — the setup effect;
* ``events/<prefix>_holy_order_events.txt`` — a hidden event running it;
* ``common/on_action/<prefix>_holy_order_on_actions.txt`` — ``on_game_start``
  ``events =`` only (same-name on_actions merge additively).
"""

from __future__ import annotations

from dataclasses import dataclass

from ..context import Context, StepResult
from ..titles import history, landless, model
from ..titles.text import slug, with_bom

DESCRIPTION = "CK2 holy-order titles -> CK3 common/holy_orders + game-start setup effect"

OUTPUTS: tuple[str, ...] = (
    "common/holy_orders/{prefix}_holy_orders.txt",
    "common/scripted_effects/{prefix}_holy_order_effects.txt",
    "events/{prefix}_holy_order_events.txt",
    "common/on_action/{prefix}_holy_order_on_actions.txt",
)

#: holdings ``barony_is_valid_for_holy_order_lease_trigger`` accepts for a
#: military order (``common/scripted_triggers/00_religious_triggers.txt:1034``).
LEASABLE = ("castle_holding", "city_holding")


@dataclass(frozen=True)
class Order:
    title: str
    leader: str  # CK2 character id
    barony: str


def pick_orders(data: model.TitleModel) -> tuple[list[Order], list[tuple[str, str]]]:
    """``(orders to create, [(title, why skipped)])``, deterministic."""
    spans = history.holder_spans(data.title_history)
    orders: list[Order] = []
    skipped: list[tuple[str, str]] = []
    used: set[str] = set()  # a leased barony cannot be leased again
    for title_id in sorted(data.landless.holy_orders):
        title = data.by_id[title_id]
        if title_id not in data.live_titles:
            skipped.append((title_id, "title is not live"))
            continue
        if not history.held_at(spans, title_id, data.bookmark_date, data.characters):
            skipped.append((title_id, "no living holder at the bookmark"))
            continue
        holder = model.holder_at_bookmark(spans, title_id, data.bookmark_date)
        county = model.capital_county_of(
            title,
            county_of_province=data.county_of_province,
            own_county=data.own_county,
            live=data.live_titles,
        )
        barony = next(
            (
                b
                for b in data.plan.by_county.get(county or "", [])
                if b not in used
                and (p := data.plan.by_barony.get(b)) is not None
                and p.placed
                and model.holding_of_barony(data.plan, b) in LEASABLE
            ),
            None,
        )
        if barony is None:
            skipped.append((title_id, f"no free castle/city barony in capital county {county}"))
            continue
        used.add(barony)
        orders.append(Order(title_id, str(holder), barony))
    return orders, skipped


def var_name(prefix: str, title: str) -> str:
    return f"{prefix}_ho_{slug(title[2:], 'order')}"


def render_types(orders: list[Order], prefix: str) -> str:
    lines = [
        "# One holy-order type per CK2 holy order held at the bookmark. `title` makes the",
        "# engine give the order this title; the trigger lets only the setup effect's",
        "# founder variable select it. Name and CoA derive from the title.",
        "",
    ]
    for order in orders:
        var = var_name(prefix, order.title)
        lines += [
            f"{var} = {{",
            "\ttype = military",
            "\tgovernment = holy_order_government",
            f"\ttitle = {order.title}",
            "\ttrigger = {",
            f"\t\tscope:founder = {{ has_variable = {var} }}",
            "\t}",
            "\tweight = {",
            "\t\tvalue = 100",
            "\t}",
            "}",
            "",
        ]
    return "\n".join(lines)


def render_effect(orders: list[Order], prefix: str) -> str:
    lines = [
        "# Creates the CK2 holy orders at game start: leader = the CK2 holder at the",
        "# bookmark, capital = the first castle/city barony of the title's capital county.",
        f"{prefix}_set_up_holy_orders_effect = {{",
    ]
    for order in orders:
        var = var_name(prefix, order.title)
        leader = f"character:{prefix}_{order.leader}"
        lines += [
            "\tif = {",
            "\t\tlimit = {",
            f"\t\t\texists = {leader}",
            f"\t\t\t{leader} = {{ is_alive = yes }}",
            f"\t\t\texists = title:{order.barony}",
            f"\t\t\ttitle:{order.title} = {{ NOT = {{ exists = holder }} }}",
            "\t\t}",
            f"\t\t{leader} = {{",
            "\t\t\tsave_scope_as = leader",
            f"\t\t\tset_variable = {{ name = {var} days = 10 }}",
            "\t\t}",
            f"\t\ttitle:{order.barony} = {{ save_scope_as = barony }}",
            "\t\tcreate_holy_order = {",
            "\t\t\tleader = scope:leader",
            "\t\t\tfounder = scope:leader",
            "\t\t\trandom_holy_order_type = military",
            "\t\t\tcapital = scope:barony",
            "\t\t\tsave_scope_as = new_holy_order",
            "\t\t}",
            "\t}",
        ]
    lines += ["}", ""]
    return "\n".join(lines)


def render_event(prefix: str) -> str:
    ns = f"{prefix}_holy_order"
    return "\n".join(
        [
            f"namespace = {ns}",
            "",
            f"{ns}.1 = {{",
            "\thidden = yes",
            "\timmediate = {",
            f"\t\t{prefix}_set_up_holy_orders_effect = yes",
            "\t}",
            "}",
            "",
        ]
    )


def render_on_action(prefix: str) -> str:
    return "\n".join(
        [
            "on_game_start = {",
            "\tevents = {",
            f"\t\t{prefix}_holy_order.1",
            "\t}",
            "}",
            "",
        ]
    )


def run(ctx: Context) -> StepResult:
    data = model.load(ctx)
    prefix = ctx.config.prefix
    if not data.landless.holy_orders:
        return StepResult(summary="skipped: no holy_order titles", skipped=True)
    orders, skipped = pick_orders(data)
    header = ctx.header("CK2 landed_titles holy_order = yes")
    files = {
        f"common/holy_orders/{prefix}_holy_orders.txt": render_types(orders, prefix),
        f"common/scripted_effects/{prefix}_holy_order_effects.txt": render_effect(orders, prefix),
        f"events/{prefix}_holy_order_events.txt": render_event(prefix),
        f"common/on_action/{prefix}_holy_order_on_actions.txt": render_on_action(prefix),
    }
    for rel, text in files.items():
        ctx.write_text(rel, with_bom(header + text))
    return StepResult(
        summary=(
            f"{len(orders)} holy orders created at game start, "
            f"{len(skipped)} skipped ({len(data.landless.holy_orders)} titles)"
        ),
        counts={"orders": len(orders), "skipped": len(skipped)},
        warnings=[f"{t}: not created, {why}" for t, why in skipped],
    )
