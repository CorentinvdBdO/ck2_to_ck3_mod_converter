"""CK2 organisation titles on CK3 1.21's landless-title model (lane landless-titles-121).

Three kinds of CK2 title only fit CK3 once they are *re-typed*, and two of the
three need a new id because CK3 reads the title type from the key:

* **Patrician family** (CK2 ``republics.txt``, a root-level ``b_x``) ->
  ``c_merchant_x``, a landless county of ``title_type_merchant_family`` (prefix
  ``merchant``, `verified` ``common/title_types/00_title_types.txt``). Vanilla
  1.21 has 289 of them (``history/titles/02_merchant_and_patrician_family.txt``);
  240 carry ``republic_government`` + ``liege = <republic>``, 51 stand alone
  with ``merchant_government``.
* **Holy order** (``holy_order = yes``) -> ``type = title_type_holy_order``;
  the id is kept (``d_knights_templar`` is a plain ``d_`` key). The order is
  created at game start (``ck2ck3.steps.holy_orders``), never held from history.
* **Pirate** (``pirate = yes``) that is not a duchy -> ``d_laamp_<name>``: the
  adventurer government wants a *duchy-tier* landless title
  (``00_government_types.txt:710``), CK2's ``e_pirates`` is an empire.

Everything here is a pure function of the parsed CK2 tree and histories, so it
is testable with a fixture and runs before anything else reads the titles.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Callable, Mapping

from ..pdx import Date
from .ck2read import Ck2Title, Ck2TitleHistory, flatten
from .text import slug

#: title prefix CK3 reads as ``title_type_merchant_family``.
MERCHANT_PREFIX = "c_merchant_"
#: title prefix CK3 reads as ``title_type_landless_adventurer``.
ADVENTURER_PREFIX = "d_laamp_"

MERCHANT_TYPE = "title_type_merchant_family"
HOLY_ORDER_TYPE = "title_type_holy_order"
ADVENTURER_TYPE = "title_type_landless_adventurer"

#: ``kind`` values, also the ``kind_of`` map's values.
FAMILY = "merchant_family"
ORDER = "holy_order"
ADVENTURER = "adventurer"
#: a CK2 mercenary band with a living holder at the bookmark: a CK3 adventurer camp.
CAMP = "camp"


@dataclass(frozen=True)
class Family:
    """One converted patrician family."""

    id: str
    ck2_id: str
    #: the CK2 liege the family answers to (the republic), or ``None``.
    liege: str | None
    #: CK2 province id of the liege's capital, the family's CK3 capital.
    capital_province: str | None


@dataclass
class Landless:
    """What :func:`convert` changed, for the model to carry."""

    #: new id -> the CK2 id it replaces (families and adventurers).
    renamed: dict[str, str] = field(default_factory=dict)
    families: dict[str, Family] = field(default_factory=dict)
    #: title id -> :data:`FAMILY` / :data:`ORDER` / :data:`ADVENTURER`.
    kind_of: dict[str, str] = field(default_factory=dict)
    #: CK2 mercenary title -> why its definition was dropped (no living holder).
    dropped: dict[str, str] = field(default_factory=dict)
    #: CK2 mercenary camp -> the CK2 liege it had at the bookmark (camps have none).
    camp_lieges: dict[str, str] = field(default_factory=dict)
    warnings: list[str] = field(default_factory=list)

    @property
    def holy_orders(self) -> frozenset[str]:
        return frozenset(t for t, k in self.kind_of.items() if k == ORDER)

    @property
    def merchant_families(self) -> frozenset[str]:
        return frozenset(self.families)


def family_id(ck2_id: str) -> str:
    """``b_kurth_r`` -> ``c_merchant_kurth_r``."""
    stem = ck2_id.split("_", 1)[1] if "_" in ck2_id else ck2_id
    return f"{MERCHANT_PREFIX}{slug(stem, 'family')}"


def adventurer_id(ck2_id: str) -> str:
    """``e_pirates`` -> ``d_laamp_pirates``."""
    stem = ck2_id.split("_", 1)[1] if "_" in ck2_id else ck2_id
    return f"{ADVENTURER_PREFIX}{slug(stem, 'adventurers')}"


def _stamp(date: Date) -> tuple[int, int, int]:
    return (date.year, date.month, date.day)


def liege_of(history: Ck2TitleHistory | None, bookmark: Date) -> str | None:
    """The CK2 liege of a title: latest at the bookmark, else the earliest ever.

    A family that CK2 gives a liege at no date is not a republic vassal.
    """
    if history is None:
        return None
    entries: list[tuple[tuple[int, int, int], str]] = []
    for date, nodes in history.dated:
        for node in nodes:
            if node.key == "liege":
                value = str(node.value).strip('"')
                if value not in ("0", "-1", ""):
                    entries.append((_stamp(date), value))
    if not entries:
        return None
    entries.sort(key=lambda item: item[0])
    at = _stamp(bookmark)
    before = [value for stamp, value in entries if stamp <= at]
    return before[-1] if before else entries[0][1]


def _capital_province(liege: Ck2Title | None) -> str | None:
    """The CK2 capital province id of ``liege``, or its first county."""
    if liege is None:
        return None
    if liege.capital and not liege.capital.startswith("b_"):
        return liege.capital
    for title in flatten([liege]):
        if title.prefix == "c":
            return title.id
    return None


def convert(
    roots: list[Ck2Title],
    histories: dict[str, Ck2TitleHistory],
    *,
    patricians: frozenset[str],
    bookmark: Date,
    living_holder: Callable[[str], bool] = lambda _title: False,
) -> tuple[list[Ck2Title], Landless]:
    """Re-type the organisation titles in place; histories are re-keyed too.

    Returns ``(roots, landless)``. ``roots`` is the same list with each
    patrician root replaced by its ``c_merchant_*`` county; a pirate title that
    is not a duchy is replaced by ``d_laamp_*``.
    """
    result = Landless()
    by_id = {t.id: t for t in flatten(roots)}
    taken = set(by_id) | set(histories)
    out: list[Ck2Title] = []

    def rekey(old: str, new: str) -> None:
        result.renamed[new] = old
        history = histories.pop(old, None)
        if history is not None:
            history.id = new
            histories[new] = history

    def fresh(new: str, old: str) -> str:
        base, n = new, 1
        while new in taken:
            n += 1
            new = f"{base}_{n}"
        taken.add(new)
        if new != base:
            result.warnings.append(f"{old}: id {base} taken, using {new}")
        return new

    for root in roots:
        if root.id in patricians:
            new = fresh(family_id(root.id), root.id)
            liege = liege_of(histories.get(root.id), bookmark)
            capital = _capital_province(by_id.get(liege or ""))
            title = Ck2Title(
                id=new,
                tier=4,
                source=root.source,
                line=root.line,
                leading_comments=[
                    *root.leading_comments,
                    f"# CK2 patrician family {root.id} (republics.txt): a landless "
                    "merchant-family county in CK3 1.21",
                ],
                capital=capital,
                capital_comment=f"CK2 liege {liege}" if liege else None,
                keywords=dict(root.keywords),
                blocks=dict(root.blocks),
                cultural_names=dict(root.cultural_names),
                color=root.color,
            )
            rekey(root.id, new)
            result.kind_of[new] = FAMILY
            result.families[new] = Family(new, root.id, liege, capital)
            out.append(title)
            continue
        out.append(root)

    kept: list[Ck2Title] = []
    for root in out:
        if not (root.flag("mercenary") and root.prefix == "d" and not root.children):
            kept.append(root)
            continue
        old = root.id
        if living_holder(old):
            new = fresh(adventurer_id(old), old)
            result.camp_lieges[new] = liege_of(histories.get(old), bookmark) or ""
            rekey(old, new)
            root.id = new
            result.kind_of[new] = CAMP
            kept.append(root)
        else:
            histories.pop(old, None)
            result.dropped[old] = "CK2 mercenary band with no living holder at the bookmark"
    out = kept

    for title in flatten(out):
        if title.id in result.families or title.id in result.kind_of:
            continue
        if title.flag("holy_order"):
            result.kind_of[title.id] = ORDER
        elif title.flag("pirate") and title.prefix != "d" and title.prefix != "b":
            old = title.id
            new = fresh(adventurer_id(old), old)
            rekey(old, new)
            title.id = new
            title.tier = 3
            result.kind_of[new] = ADVENTURER
        elif title.flag("pirate"):
            result.kind_of[title.id] = ADVENTURER
    return out, result


def kind_summary(landless: Landless) -> Mapping[str, int]:
    out: dict[str, int] = {}
    for kind in landless.kind_of.values():
        out[kind] = out.get(kind, 0) + 1
    return out


def mercenary_bands(roots: list[Ck2Title]) -> list[tuple[str, str | None]]:
    """``[(title id, CK2 culture)]`` of every ``mercenary = yes`` title.

    CK3 1.21 has no landed mercenary government and no mercenary definition
    database: the engine spawns companies per culture and names them from the
    culture's ``mercenary_names`` (`verified`, ``common/defines/00_defines.txt``
    ``NMercenary``, ``common/culture/name_lists/_name_lists.info:34``). The
    CK2 band therefore survives as a *name* in its culture's pool.
    """
    out: list[tuple[str, str | None]] = []
    for title in flatten(roots):
        if title.flag("mercenary"):
            culture = title.keywords.get("culture")
            out.append((title.id, str(culture) if culture else None))
    return out
