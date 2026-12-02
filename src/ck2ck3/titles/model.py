"""One parse of the CK2 title side, shared by the three steps of this lane.

``titles``, ``history_titles`` and ``bookmarks`` all need the same inputs (the
title tree, both histories, the barony placement, the government derivation),
so the model is built once and cached on ``ctx.data`` — while still being
buildable from scratch, because ``--steps history_titles`` alone has to work.

:func:`liveness` is the single source of truth for "does this CK2 title exist
as a CK3 title", and both the ``landed_titles`` writer and the two history
writers read it, so a title can never be defined in one file and missing from
another.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from .. import layers
from ..ids import name_list_id
from ..pdx import Date
from . import ck2read, history as title_history_mod, landless as landless_mod, place, tables
from .ck2read import Ck2Bookmark, Ck2CharacterStub, Ck2ProvinceHistory, Ck2Title
from .place import PlacementPlan
from .tables import GovernmentChoice

#: ``ctx.data`` key the model is cached under.
CACHE_KEY = "titles_model"


def liveness(
    *,
    flat: list[Ck2Title],
    plan: PlacementPlan,
    patricians: frozenset[str],
    merchant_families: frozenset[str] = frozenset(),
) -> tuple[frozenset[str], dict[str, str]]:
    """``(live title ids, dead title id -> reason)``.

    The three rules, in order (a dead title kills its whole subtree):

    1. a CK2 patrician family from ``republics.txt`` is a **root-level
       barony**, and CK3 forbids a barony outside a county;
    2. a barony with no CK3 province cannot exist — ``province = <id>`` is
       mandatory for a CK3 barony;
    3. a county with no live barony cannot exist — a CK3 county must contain at
       least one barony.

    Duchies, kingdoms and empires survive with no children: CK3 calls that a
    titular title and it is legal (``_landed_titles.info``).
    """
    dead: dict[str, str] = {}
    for title in flat:
        if title.id in patricians:
            dead[title.id] = (
                "CK2 patrician family (common/landed_titles/republics.txt): a "
                "root-level barony; CK3 forbids a barony outside a county and "
                "has no patrician families"
            )
            continue
        if title.prefix == "b":
            placement = plan.get(title.id)
            if placement is None:
                dead[title.id] = "not in the barony placement plan"
            elif not placement.placed:
                dead[title.id] = f"{placement.status}: {placement.reason}"
    for title in flat:
        if title.prefix != "c" or title.id in dead:
            continue
        if title.id in merchant_families:
            continue  # a landless county has no barony (vanilla c_merchant_*)
        if not any(
            child.prefix == "b" and child.id not in dead for child in title.children
        ):
            dead[title.id] = (
                "no live barony: a CK3 county needs at least one barony and a "
                "barony needs province = <id>"
            )
    # propagate: a child of a dead title cannot be emitted either
    for title in flat:
        if title.id not in dead:
            continue
        for descendant in ck2read.flatten([title])[1:]:
            dead.setdefault(descendant.id, f"ancestor {title.id} is not a CK3 title")
    live = frozenset(t.id for t in flat if t.id not in dead)
    return live, dead


def own_counties(
    roots: list[Ck2Title], live: frozenset[str]
) -> dict[str, str]:
    """``title -> the first live county inside its own de jure subtree``.

    CK3 warns when a title's ``capital`` is a county outside it
    (ck3-tiger ``warning(title-tier)``), so this is what a title falls back to
    when the CK2 capital province's county did not survive.
    """
    out: dict[str, str] = {}

    def walk(title: Ck2Title) -> str | None:
        found: str | None = None
        if title.prefix == "c" and title.id in live:
            found = title.id
        for child in title.children:
            child_county = walk(child)
            if found is None:
                found = child_county
        if found is not None:
            out[title.id] = found
        return found

    for root in roots:
        walk(root)
    return out


def kingdoms_of_counties(roots: list[Ck2Title]) -> dict[str, str]:
    """``county id -> the de jure kingdom above it`` (empire if there is none).

    Used only to group ``history/provinces`` into files the way vanilla does
    (177 files for ~11k provinces, one per kingdom).
    """
    out: dict[str, str] = {}

    def walk(title: Ck2Title, kingdom: str | None, empire: str | None) -> None:
        if title.prefix == "e":
            empire = title.id
        elif title.prefix == "k":
            kingdom = title.id
        elif title.prefix == "c":
            out[title.id] = kingdom or empire or "unplaced"
            return
        for child in title.children:
            walk(child, kingdom, empire)

    for root in roots:
        walk(root, None, None)
    return out


@dataclass
class TitleModel:
    """Everything the lane's three steps read."""

    roots: list[Ck2Title]
    flat: list[Ck2Title]
    by_id: dict[str, Ck2Title]
    counties: dict[str, list[str]]
    patricians: frozenset[str]
    #: lane landless-titles-121: re-typed organisation titles.
    landless: landless_mod.Landless
    province_history: dict[int, Ck2ProvinceHistory]
    #: county id -> its CK2 province history
    county_history: dict[str, Ck2ProvinceHistory]
    county_of_province: dict[int, str]
    #: county id -> its CK2 province id (what map/positions.txt is keyed by)
    ck2_of_county: dict[str, int]
    kingdom_of_county: dict[str, str]
    plan: PlacementPlan
    live_titles: frozenset[str]
    dead_titles: dict[str, str]
    title_history: dict[str, ck2read.Ck2TitleHistory]
    characters: dict[str, Ck2CharacterStub]
    culture_groups: dict[str, list[str]]
    name_list_of_culture: dict[str, str]
    government: dict[str, GovernmentChoice]
    government_map: dict[str, str]
    own_county: dict[str, str]
    bookmarks: list[Ck2Bookmark]
    placeholder_capital: str
    bookmark_date: Date
    warnings: list[str] = field(default_factory=list)


def _explicit_governments(
    histories: dict[str, ck2read.Ck2TitleHistory], bookmark: Date
) -> dict[str, str]:
    """CK2 ``government = x`` from ``history/titles``, latest at the bookmark."""
    out: dict[str, str] = {}
    for title, history in histories.items():
        best: tuple[tuple[int, int, int], str] | None = None
        for date, nodes in history.dated:
            stamp = (date.year, date.month, date.day)
            if stamp > (bookmark.year, bookmark.month, bookmark.day):
                continue
            for node in nodes:
                if node.key == "government":
                    if best is None or stamp >= best[0]:
                        best = (stamp, str(node.value).strip('"'))
        if best:
            out[title] = best[1]
    return out


def capital_county_of(
    title: Ck2Title,
    *,
    county_of_province: dict[int, str],
    own_county: dict[str, str],
    live: frozenset[str],
) -> str | None:
    """The county a title's capital is in (a county's own id; ``None`` for a barony)."""
    if title.prefix == "b":
        return None
    if title.prefix == "c":
        return title.id
    county = own_county.get(title.id)
    if title.capital:
        try:
            candidate = county_of_province.get(int(title.capital))
        except ValueError:
            candidate = None
        if candidate in live:
            county = candidate
    return county


def holding_of_barony(plan: PlacementPlan, barony: str) -> str | None:
    """CK3 holding id of a placed barony, or ``None``."""
    placement = plan.by_barony.get(barony)
    if placement is None or not placement.holding:
        return None
    raw = placement.holding
    if raw.endswith("_holding"):
        return raw
    return tables.map_holding(raw)[0]


def capital_holding_of(
    title: Ck2Title,
    *,
    plan: PlacementPlan,
    county_of_province: dict[int, str],
    own_county: dict[str, str],
    live: frozenset[str],
) -> str | None:
    """The CK3 holding id of ``title``'s capital county's capital barony.

    ``None`` for a barony (government never rides on one), a title with no
    live county, or a capital barony the plan has no holding for. The capital
    barony is the first *placed* barony of the county, the same one
    ``history_titles`` treats as the county capital.
    """
    county = capital_county_of(
        title, county_of_province=county_of_province, own_county=own_county, live=live
    )
    baronies = plan.by_county.get(county or "") or []
    return holding_of_barony(plan, baronies[0]) if baronies else None


def holder_at_bookmark(
    spans: dict, title: str, bookmark: Date
) -> str | None:
    """CK2 holder id of ``title`` at ``bookmark`` (latest span at or before it)."""
    stamp = (bookmark.year, bookmark.month, bookmark.day)
    holder: str | None = None
    for when, value in spans.get(title, ()):
        if when > stamp:
            break
        holder = value
    return holder


def build(
    *,
    ck2_mod: Path,
    definition_csv: Path,
    province_id_map: Path,
    government_map_csv: Path,
    holder_government_csv: Path | None = None,
    ecclesiastical_religions_csv: Path | None = None,
    bookmark_date: str,
    barony_set_csv: Path | None = None,
    prefix: str,
    label: str,
) -> TitleModel:
    """Parse the CK2 title side and derive everything that has no 1:1 source."""
    lt_dir = ck2_mod / "common" / "landed_titles"
    roots = ck2read.read_landed_titles_dir(lt_dir)
    patricians = frozenset(ck2read.republic_titles(lt_dir / "republics.txt"))
    title_history = ck2read.read_title_histories(ck2_mod / "history" / "titles")
    characters = ck2read.read_character_index(ck2_mod / "history" / "characters")
    bookmark = Date.parse(bookmark_date)
    pre_spans = title_history_mod.holder_spans(title_history)
    roots, landless = landless_mod.convert(
        roots,
        title_history,
        patricians=patricians,
        bookmark=bookmark,
        living_holder=lambda t: title_history_mod.held_at(pre_spans, t, bookmark, characters),
    )
    flat = ck2read.flatten(roots)
    by_id = {t.id: t for t in flat}
    counties = {
        county: baronies
        for county, baronies in place.counties_with_baronies(flat).items()
        if county not in landless.merchant_families
    }

    province_history = ck2read.read_province_histories(
        ck2_mod / "history" / "provinces"
    )
    id_map = place.read_province_id_map(province_id_map)
    ck3_of_county, ck2_of_county = place.county_province_map(province_history, id_map)
    county_history = {
        county: province_history[pid] for county, pid in ck2_of_county.items()
    }
    county_of_province = {
        pid: history.title
        for pid, history in province_history.items()
        if history.title
    }
    definition_names = (
        place.read_definition_names(definition_csv) if definition_csv.exists() else {}
    )
    barony_set = (
        place.read_barony_set(barony_set_csv)
        if barony_set_csv and barony_set_csv.exists()
        else None
    )
    plan = place.build_plan(
        counties=counties,
        province_of_county=ck3_of_county,
        histories=county_history,
        bookmark=bookmark,
        definition_names=definition_names,
        barony_set=barony_set,
    )
    live, dead = liveness(
        flat=flat,
        plan=plan,
        patricians=frozenset(),
        merchant_families=landless.merchant_families,
    )
    # A family's capital is its liege's capital county; without a live one the
    # family stays a commented block, as every patrician was before 1.21.
    dead = dict(dead)
    for fam in landless.families.values():
        title = by_id[fam.id]
        county = ""
        if fam.capital_province:
            if fam.capital_province.startswith("c_"):
                county = fam.capital_province
            else:
                try:
                    county = county_of_province.get(int(fam.capital_province), "")
                except ValueError:
                    county = ""
        if county in live and county != fam.id:
            title.capital = county
        else:
            dead[fam.id] = (
                f"CK2 patrician family {fam.ck2_id}: no live capital county "
                f"(liege {fam.liege or 'none'}), kept commented"
            )
    live = frozenset(t for t in live if t not in dead)
    culture_groups = ck2read.read_culture_groups(ck2_mod / "common" / "cultures")
    # `name_list_{prefix}_{ck2 culture}`, NOT `name_list_{ck2 culture}`: the
    # `cultures` step is the owner of the id and prefixes it
    # (ck2ck3.steps.cultures.name_list_id). Dropping the prefix here produced
    # 2848 ck3-tiger `error(missing-item): name list name_list_sun_elf not
    # defined` against this file (`verified` 2026-09-08); a test asserts the
    # two agree (tests/test_titles_write.py).
    name_list_of_culture = {
        culture: name_list_id(prefix, culture)
        for members in culture_groups.values()
        for culture in members
    }

    government_map = tables.load_government_map(government_map_csv)
    holder_rules = (
        tables.load_holder_rules(holder_government_csv) if holder_government_csv else []
    )
    ecclesiastical = (
        tables.load_ecclesiastical_religions(ecclesiastical_religions_csv)
        if ecclesiastical_religions_csv
        else frozenset()
    )
    explicit = _explicit_governments(title_history, bookmark)
    own = own_counties(roots, live)
    group_of_culture = {
        culture: group for group, members in culture_groups.items() for culture in members
    }
    spans = title_history_mod.holder_spans(title_history)

    def holder_facts(title: Ck2Title) -> tables.HolderFacts | None:
        """Culture and religion of the holder at the bookmark; a holder who
        states none (or no holder) takes the capital province's."""
        holder = holder_at_bookmark(spans, title.id, bookmark)
        stub = characters.get(holder) if holder else None
        county = capital_county_of(
            title, county_of_province=county_of_province, own_county=own, live=live
        )
        province = county_history.get(county or "")
        culture = (stub.culture if stub else None) or (province.culture if province else None)
        religion = (stub.religion if stub else None) or (province.religion if province else None)
        if culture is None and religion is None:
            return None
        return tables.HolderFacts(
            culture=culture,
            culture_group=group_of_culture.get(culture or ""),
            religion=religion,
        )

    government = {
        title.id: tables.derive_government(
            title_id=title.id,
            keywords=title.keywords,
            explicit_ck2=explicit.get(title.id),
            is_republic=False,
            government_map=government_map,
            mod=label,
            capital_holding=capital_holding_of(
                title,
                plan=plan,
                county_of_province=county_of_province,
                own_county=own,
                live=live,
            ),
            holder=holder_facts(title),
            holder_rules=holder_rules,
            ecclesiastical_religions=ecclesiastical,
        )
        for title in flat
        if title.id in live
    }
    for fam in landless.families.values():
        if fam.id not in live:
            continue
        government[fam.id] = tables.family_government(
            liege=fam.liege,
            liege_government=(
                government[fam.liege].government if fam.liege in government else None
            ),
        )
    bookmarks = ck2read.read_bookmarks_dir(ck2_mod / "common" / "bookmarks")

    placeholder = next(
        (c for c in sorted(counties) if c in live),
        "c_placeholder",
    )
    return TitleModel(
        roots=roots,
        flat=flat,
        by_id=by_id,
        counties=counties,
        patricians=patricians,
        landless=landless,
        province_history=province_history,
        county_history=county_history,
        county_of_province=county_of_province,
        ck2_of_county=ck2_of_county,
        kingdom_of_county=kingdoms_of_counties(roots),
        plan=plan,
        live_titles=live,
        dead_titles=dead,
        title_history=title_history,
        characters=characters,
        culture_groups=culture_groups,
        name_list_of_culture=name_list_of_culture,
        government=government,
        government_map=government_map,
        own_county=own,
        bookmarks=bookmarks,
        placeholder_capital=placeholder,
        bookmark_date=bookmark,
        warnings=list(plan.warnings),
    )


def repo_root(ctx: Any) -> Path:
    """The converter repository root.

    ``docs/evidence`` is evidence about *this* repository, not a file of the
    generated mod, so it never goes through ``ctx.write_*``.
    """
    return layers.REPO_ROOT


def load(ctx: Any) -> TitleModel:
    """The cached model for this run, built on first use."""
    cached = ctx.data.get(CACHE_KEY)
    if isinstance(cached, TitleModel):
        return cached
    root = repo_root(ctx)
    model = build(
        ck2_mod=ctx.ck2_mod,
        definition_csv=ctx.out_path("map_data", "definition.csv"),
        province_id_map=ctx.config.state_dir / "province_id_map.csv",
        government_map_csv=layers.path("mappings/government_map.csv"),
        holder_government_csv=layers.path("overrides/holder_government.csv"),
        ecclesiastical_religions_csv=layers.path("overrides/ecclesiastical_religions.csv"),
        bookmark_date=ctx.config.bookmark_date,
        barony_set_csv=ctx.config.state_dir / "barony_set.csv",
        prefix=ctx.config.prefix,
        label=ctx.config.short_name,
    )
    ctx.data[CACHE_KEY] = model
    for warning in model.warnings:
        ctx.warn(warning)
    return model
