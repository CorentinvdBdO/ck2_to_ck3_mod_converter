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
from .religions import read_ck2_religions
from ..titles import ck2read, history, landless, model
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
    #: de jure scopes searched, in order, for a barony the engine will lease
    #: (capital county's duchy, then its kingdom).
    scopes: tuple[str, ...]


def pick_orders(data: model.TitleModel) -> tuple[list[Order], list[tuple[str, str]]]:
    """``(orders to create, [(title, why skipped)])``, deterministic."""
    spans = history.holder_spans(data.title_history)
    orders: list[Order] = []
    skipped: list[tuple[str, str]] = []
    landed: dict[str, list[str]] = {}
    for other, entries in spans.items():
        if other in data.landless.holy_orders:
            continue
        held = history.holder_spans({other: data.title_history[other]}).get(other, [])
        at = (data.bookmark_date.year, data.bookmark_date.month, data.bookmark_date.day)
        current = None
        for when, who in held:
            if when > at:
                break
            current = who
        if current:
            landed.setdefault(current, []).append(other)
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
        if holder in landed:
            skipped.append((title_id, f"leader {holder} is already a ruler ({landed[holder][0]})"))
            continue
        scopes = _scopes(data, county)
        if not scopes:
            skipped.append((title_id, f"capital county {county} has no live duchy"))
            continue
        orders.append(Order(title_id, str(holder), scopes))
    return orders, skipped


def _scopes(data: model.TitleModel, county: str | None) -> tuple[str, ...]:
    """Live de jure ancestors (duchy, kingdom) of the capital county, nearest first.

    1.21's `create_holy_order` refuses a county-capital barony, a barony whose
    holder is a baron, and a holder's only title (`verified` in-game
    2026-12-01), which depends on runtime ownership, so the setup effect
    searches these scopes for a barony that passes instead of fixing one here.
    """
    out: list[str] = []
    node = data.by_id.get(county or "")
    node = data.by_id.get(node.parent or "") if node else None
    while node is not None and len(out) < 2:
        if node.id in data.live_titles and node.prefix in "dk":
            out.append(node.id)
        node = data.by_id.get(node.parent or "")
    return tuple(out)


@dataclass(frozen=True)
class Vacant:
    """A CK2 order with no bookmark leader: a type a dynamic founding can pick."""

    title: str
    faith: str  # CK3 faith id (= CK2 religion id)


#: variable the setup effect puts on every founder it uses, so a vacant (faith-gated)
#: type never competes with the bookmark's own var-gated ones.
SETUP_VAR = "{prefix}_ho_setup"


def pick_vacant(
    data: model.TitleModel, created: list[Order], faiths: set[str]
) -> tuple[list[Vacant], list[tuple[str, str]]]:
    """Every order title without a bookmark order gets a type gated on its CK2 faith."""
    made = {o.title for o in created}
    out: list[Vacant] = []
    skipped: list[tuple[str, str]] = []
    for title_id in sorted(data.landless.holy_orders - made):
        title = data.by_id[title_id]
        faith = str(title.keywords.get("religion") or "").strip('"')
        if title_id not in data.live_titles:
            skipped.append((title_id, "title is not live"))
        elif faith not in faiths:
            skipped.append((title_id, f"CK2 religion {faith or '(none)'} is not a converted faith"))
        else:
            out.append(Vacant(title_id, faith))
    return out, skipped


def var_name(prefix: str, title: str) -> str:
    return f"{prefix}_ho_{slug(title[2:], 'order')}"


def render_types(orders: list[Order], prefix: str, vacant: list[Vacant] = ()) -> str:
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
            # `?=`: vanilla's own game-start effect evaluates every type with no founder
            f"\t\tscope:founder ?= {{ has_variable = {var} }}",
            "\t}",
            "\tweight = {",
            "\t\tvalue = 100",
            "\t}",
            "}",
            "",
        ]
    if vacant:
        lines += [
            "# CK2 orders with no leader at the bookmark: a dynamic founding in the order's CK2",
            "# faith may pick them (`title` is ignored while the title is held), as vanilla's",
            "# ho_christian_* types do. Not selectable at game start (the setup founder is tagged).",
            "",
        ]
    for item in vacant:
        lines += [
            f"{prefix}_ho_{slug(item.title[2:], 'order')}_vacant = {{",
            "\ttype = military",
            "\tgovernment = holy_order_government",
            f"\ttitle = {item.title}",
            "\ttrigger = {",
            f"\t\tscope:founder ?= {{ NOT = {{ has_variable = {SETUP_VAR.format(prefix=prefix)} }} faith = faith:{item.faith} }}",
            "\t}",
            "\tweight = {",
            "\t\tvalue = 10",
            "\t}",
            "}",
            "",
        ]
    return "\n".join(lines)


BARONY_LIMIT = (
    "tier = tier_barony",
    "is_capital_barony = no",
    "NOT = { is_leased_out = yes }",
    "title_province = { OR = { has_holding_type = castle_holding has_holding_type = city_holding } }",
    "county = { exists = holder }",
)


def render_effect(orders: list[Order], prefix: str) -> str:
    lines = [
        "# Creates the CK2 holy orders at game start: leader = the CK2 holder at the",
        "# bookmark, capital = the first non-capital castle/city barony in the capital county's duchy (then",
        "# kingdom), taken over by its county's holder as vanilla does.",
        f"{prefix}_set_up_holy_orders_effect = {{",
    ]
    for order in orders:
        var = var_name(prefix, order.title)
        leader = f"character:{prefix}_{order.leader}"
        lines += [
            "\tif = {",
            "\t\tlimit = {",
            f"\t\t\texists = {leader}",
            f"\t\t\t{leader} = {{ is_alive = yes is_ruler = no }}",
            f"\t\t\ttitle:{order.title} = {{ NOT = {{ exists = holder }} }}",
            "\t\t}",
            f"\t\t{leader} = {{",
            "\t\t\tsave_scope_as = leader",
            f"\t\t\tset_variable = {{ name = {var} days = 10 }}",
            f"\t\t\tset_variable = {{ name = {SETUP_VAR.format(prefix=prefix)} days = 10 }}",
            "\t\t}",
        ]
        for index, scope in enumerate(order.scopes):
            guard = ["\t\tif = {"]
            if index:
                guard += ["\t\t\tlimit = { NOT = { exists = scope:barony } }"]
            else:
                guard += ["\t\t\tlimit = { always = yes }"]
            lines += guard + [
                f"\t\t\ttitle:{scope} = {{",
                "\t\t\t\trandom_in_de_jure_hierarchy = {",
                "\t\t\t\t\tlimit = {",
                *[f"\t\t\t\t\t\t{cond}" for cond in BARONY_LIMIT],
                "\t\t\t\t\t}",
                "\t\t\t\t\tsave_scope_as = barony",
                "\t\t\t\t}",
                "\t\t\t}",
                "\t\t}",
            ]
        lines += [
            "\t\tif = {",
            "\t\t\tlimit = { exists = scope:barony }",
            # as vanilla's set_up_historical_military_orders_effect does: the county's holder
            # takes the barony first, because the engine only leases from a holder above baron
            "\t\t\tscope:barony = {",
            "\t\t\t\tcreate_title_and_vassal_change = {",
            "\t\t\t\t\ttype = revoked",
            "\t\t\t\t\tsave_scope_as = change",
            "\t\t\t\t\tadd_claim_on_loss = no",
            "\t\t\t\t}",
            "\t\t\t\tchange_title_holder = {",
            "\t\t\t\t\tholder = scope:barony.county.holder",
            "\t\t\t\t\tchange = scope:change",
            "\t\t\t\t}",
            "\t\t\t\tresolve_title_and_vassal_change = scope:change",
            "\t\t\t}",
            "\t\t\tcreate_holy_order = {",
            "\t\t\t\tleader = scope:leader",
            "\t\t\t\tfounder = scope:leader",
            "\t\t\t\trandom_holy_order_type = military",
            "\t\t\t\tcapital = scope:barony",
            "\t\t\t\tsave_scope_as = new_holy_order",
            "\t\t\t}",
            # evidence in the game log that the order exists (docs/step_landless_titles.md)
            f"\t\t\tif = {{ limit = {{ title:{order.title} = {{ exists = holder }} }} "
            f'debug_log = "{prefix}_holy_order created {order.title}" }}',
            f'\t\t\telse = {{ debug_log = "{prefix}_holy_order FAILED {order.title}" }}',
            "\t\t}",
            f'\t\telse = {{ debug_log = "{prefix}_holy_order NO BARONY {order.title}" }}',
            "\t\tclear_saved_scope = barony",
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
            "\tscope = none",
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
    faiths = {r.id for g in read_ck2_religions(ctx.config.ck2_mod) for r in g.religions}
    vacant, vacant_skipped = pick_vacant(data, orders, faiths)
    header = ctx.header("CK2 landed_titles holy_order = yes")
    files = {
        f"common/holy_orders/{prefix}_holy_orders.txt": render_types(orders, prefix, vacant),
        f"common/scripted_effects/{prefix}_holy_order_effects.txt": render_effect(orders, prefix),
        f"events/{prefix}_holy_order_events.txt": render_event(prefix),
        f"common/on_action/{prefix}_holy_order_on_actions.txt": render_on_action(prefix),
    }
    for rel, text in files.items():
        ctx.write_text(rel, with_bom(header + text))
    return StepResult(
        summary=(
            f"{len(orders)} holy orders created at game start, "
            f"{len(skipped)} not created, {len(vacant)} vacant types "
            f"({len(data.landless.holy_orders)} titles)"
        ),
        counts={"orders": len(orders), "skipped": len(skipped), "vacant_types": len(vacant)},
        warnings=[f"{t}: not created, {why}" for t, why in skipped]
        + [f"{t}: no vacant type, {why}" for t, why in vacant_skipped],
    )
