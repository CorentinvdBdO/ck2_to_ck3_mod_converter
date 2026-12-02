"""The three CK2 -> CK3 tables this lane has to *derive*, not copy.

CK2 and CK3 disagree about where three facts live, so none of them is a plain
key rename:

**holding type** — CK2 writes ``b_x = castle`` in province history, CK3 writes
``holding = castle_holding`` on the province that *is* the barony.  A flat
value table (:func:`holding_map`); a mod-invented type with no CK3 holding falls
back to ``city_holding`` with a comment, as its add-on row says.

**government** — CK2 stores no government anywhere on a character
(`verified`: 0 of 80 ``history/characters`` files mention one) and only 44
times on a title.  It derives the government from the ruler's primary title
plus religion and culture triggers.  CK3 makes the *title* authoritative, so
the converter has to synthesise the line: :func:`derive_government` implements
the table documented in ``docs/step_titles.md``.

**succession laws** — CK2 repeats ``law = x`` lines mixing succession order,
gender and a dozen unrelated law groups (crown authority, council voting
power); CK3 takes one braced ``succession_laws = { }`` list of ids from two
law groups.  :func:`map_succession_laws` splits and maps them, and returns the
CK2 laws it could not place so the caller can emit them as a comment.
"""

from __future__ import annotations

from .. import layers

import csv
from dataclasses import dataclass
from pathlib import Path

# --------------------------------------------------------------- holdings

#: CK2 holding type -> CK3 ``common/holdings`` id: layered table
#: ``mappings/holding_map.csv`` (`ck2_holding,ck3_holding,note`). The core has
#: the CK2 vanilla types; a mod's own types (Faerun's ``ct_spelljammer_port``)
#: are its add-on's rows. `verified` CK3 1.19 ``common/holdings/00_holdings.txt``:
#: castle_holding, city_holding, church_holding, tribal_holding, nomad_holding,
#: herder_holding, temple_citadel_holding.
HOLDING_TABLE = "mappings/holding_map.csv"

_holding_cache: dict[int, dict[str, tuple[str, str | None]]] = {}


def holding_map() -> dict[str, tuple[str, str | None]]:
    """CK2 holding -> ``(ck3 id, note or None)``, for the active layers."""
    cached = _holding_cache.get(layers.generation)
    if cached is None:
        _holding_cache.clear()
        cached = {}
        with layers.path(HOLDING_TABLE).open(encoding="utf-8", newline="") as fh:
            lines = [ln for ln in fh if ln.strip() and not ln.lstrip().startswith("#")]
        for row in csv.DictReader(lines):
            cached[row["ck2_holding"]] = (row["ck3_holding"], row["note"] or None)
        _holding_cache[layers.generation] = cached
    return cached


def map_holding(ck2_holding: str) -> tuple[str | None, str | None]:
    """``(ck3 holding id, note)``; ``(None, note)`` when nothing fits."""
    value = ck2_holding.strip().strip('"')
    hit = holding_map().get(value)
    return hit if hit else (None, None)


# ------------------------------------------------------------- governments


def load_government_map(path: Path) -> dict[str, str]:
    """``mappings/government_map.csv`` -> CK2 government -> CK3 government.

    Rows whose ``ck3_government`` is ``(none - skip)`` (Faerun's disabled
    ``nomadic_government`` stub) and the two rows that describe a *title flag*
    rather than a CK2 government are left out of the value map; the flag rows
    are consumed by :data:`FLAG_GOVERNMENTS` instead.
    """
    out: dict[str, str] = {}
    if not path.exists():
        return out
    with path.open(newline="", encoding="utf-8") as handle:
        for row in csv.DictReader(handle):
            ck2 = row["ck2_government"].strip()
            ck3 = row["ck3_government"].strip()
            if not ck2 or ck2.startswith("("):
                continue
            if not ck3 or ck3.startswith("("):
                continue
            out[ck2] = ck3
    return out


def load_government_laws(path: Path) -> dict[str, str]:
    """CK2 government -> the CK3 succession law ``government_map.csv`` wants."""
    out: dict[str, str] = {}
    if not path.exists():
        return out
    with path.open(newline="", encoding="utf-8") as handle:
        for row in csv.DictReader(handle):
            ck2 = row["ck2_government"].strip()
            law = row["succession_law_to_emit"].strip()
            if ck2 and law and not ck2.startswith("("):
                out[ck2] = law
    return out


#: Every government id CK3 1.21 declares in ``common/governments``
#: (`verified` 2026-12-01, 21 ids over the three files; re-checked by
#: ``scripts/check_governments.py``, which must print ``MISSES: 0``). A title
#: history may only name one of these.
VANILLA_GOVERNMENTS: frozenset[str] = frozenset({
    "administrative_government", "celestial_government", "clan_government",
    "ecclesiastical_government", "feudal_government", "herder_government",
    "holy_order_government", "japan_administrative_government",
    "japan_feudal_government", "landless_adventurer_government",
    "mandala_government", "mercenary_government", "merchant_government",
    "meritocratic_government", "monastic_holy_order_government",
    "nomad_government", "republic_government", "steppe_admin_government",
    "theocracy_government", "tribal_government", "wanua_government",
})

#: Governments a *history* title must not carry. Vanilla's own
#: ``history/titles`` uses none of the three (`verified` 2026-12-01, 0 hits
#: over every file of the 1.21 install), all three carry the flag
#: ``cannot_be_vassal_or_liege`` (``common/governments/00_government_types.txt``
#: :436, :478, :519), and the 1.19 build that gave landed duchies
#: ``mercenary_government``/``holy_order_government`` crashed at the first tick
#: (docs/DECISIONS.md 2026-09-09). They belong to engine objects
#: (``common/mercenary_companies``, ``common/holy_orders``), which is lane
#: ``holy-orders-121``'s work, not this table's.
ENGINE_GOVERNMENTS: frozenset[str] = frozenset({
    "mercenary_government", "holy_order_government",
    "monastic_holy_order_government",
})

#: Governments a *history* title may carry.
HISTORY_GOVERNMENTS: frozenset[str] = VANILLA_GOVERNMENTS - ENGINE_GOVERNMENTS

#: CK3 government for a CK2 *title flag*, in the order the derivation tests
#: them.  These are the ``government_map.csv`` rows whose ``ck2_government``
#: column is a parenthesised note rather than a CK2 government id, plus the
#: two landed_titles flags that row set covers.
FLAG_GOVERNMENTS: tuple[tuple[str, str, str], ...] = (
    # (CK2 landed_titles key, CK3 government, why)
    # CK2 mercenary companies and holy orders are *landed duchies* in Faerun
    # (136 + 19, every one with counties). CK3 1.21 models both as engine
    # objects (common/mercenary_companies, common/holy_orders) whose
    # governments (ENGINE_GOVERNMENTS) a history title must not carry. Revisited
    # for 1.21 (lane governments-121) and kept: all three flag the title
    # `cannot_be_vassal_or_liege`, which a duchy with a liege cannot satisfy,
    # and `monastic_holy_order_government` needs `primary_title.is_holy_order`.
    # Feudal here, the CK2 nature in the comment; lane holy-orders-121 creates
    # the real objects.
    # No landed mercenary government exists in 1.21 (`mercenary_government` is
    # `cannot_be_vassal_or_liege`; companies are engine-spawned per culture), so
    # a CK2 band with a living holder is a landless adventurer camp
    # (`d_laamp_*`, docs/step_landless_titles.md); the band's name goes to its
    # culture's `mercenary_names`. Bands with no holder are not emitted at all.
    ("mercenary", "landless_adventurer_government", "CK2 landed_titles mercenary = yes; a mercenary adventurer camp in CK3 1.21 (law camp_purpose_mercenaries)"),
    ("holy_order", "holy_order_government", "CK2 landed_titles holy_order = yes; an engine-created CK3 holy order (steps.holy_orders), the government is never written to history"),
    (
        "pirate",
        "landless_adventurer_government",
        "CK2 landed_titles pirate = yes; 1.13+ landless adventurer",
    ),
    ("tribe", "tribal_government", "CK2 landed_titles tribe = yes"),
)

#: The government every landed title falls back to.  CK3 needs a government on
#: the title, CK2 has nothing to read for most of them, and feudal is both the
#: CK2 baseline (``feudal_government`` is the widest ``potential``) and the
#: CK3 default that ``government_map.csv`` marks ``exact``.
DEFAULT_GOVERNMENT = "feudal_government"

#: Government for a title CK2 marks as a religious head
#: (``controls_religion`` / ``caliphate``).  CK2 derives theocracy from the
#: religion; the nearest CK3 title-level statement is theocracy_government,
#: whose faith gate the religions lane owns.
RELIGIOUS_HEAD_GOVERNMENT = "theocracy_government"

#: Government of a title declared in CK2 ``common/landed_titles/republics.txt``.
REPUBLIC_GOVERNMENT = "republic_government"


def family_government(
    *, liege: str | None, liege_government: str | None
) -> "GovernmentChoice":
    """Government of a ``c_merchant_*`` family: vanilla's two shapes.

    Vanilla 1.21 (`verified`, ``history/titles/02_merchant_and_patrician_family.txt``):
    240 families sit under a republic with ``republic_government``, 51 stand
    alone with ``merchant_government``. A CK2 family follows its liege.
    """
    if liege and liege_government == REPUBLIC_GOVERNMENT:
        return GovernmentChoice(
            REPUBLIC_GOVERNMENT,
            f"CK2 patrician family under the republic {liege}",
        )
    return GovernmentChoice(
        "merchant_government",
        f"CK2 patrician family; its liege {liege or '(none)'} is not a republic here",
    )


@dataclass(frozen=True)
class GovernmentChoice:
    """What :func:`derive_government` decided and the reason for it."""

    government: str
    reason: str
    derived: bool = True


@dataclass(frozen=True)
class HolderFacts:
    """The CK2 facts about a title's holder the derivation reads."""

    culture: str | None = None
    culture_group: str | None = None
    religion: str | None = None


#: CK3 holding every holder-based theocracy needs as its capital. CK3
#: ``theocracy_government.primary_holding`` (`verified` 2026-12-01,
#: ``common/governments/02_theocratic_government_types.txt:11``).
THEOCRACY_CAPITAL_HOLDING = "church_holding"

#: CK3 government of a faith the vanilla engine pairs with the Christian-style
#: church. `faith.faith_theocratic_goverment_type` is the faith's (else its
#: religion's) `theocracy_government_type` field, default `theocracy_government`
#: (`verified` 2026-12-02: `faith_types/_faith_types.info:11`,
#: `religion_types/00_christianity.txt:5`) - NOT the `special_doctrine_is_christian_faith`
#: doctrine, which only carries `has_clerical_regions` and Christian syncretism.
#: Which CK2 religions play that part is data
#: (``overrides/ecclesiastical_religions.csv``); step `religions` writes the field
#: from the same file (`docs/step_religion_doctrines.md`).
ECCLESIASTICAL_GOVERNMENT = "ecclesiastical_government"
THEOCRACY_GOVERNMENTS = frozenset({"theocracy_government", ECCLESIASTICAL_GOVERNMENT})

#: CK3 holding every tribal title needs as its capital (`tribal_government.
#: primary_holding`, ``common/governments/00_government_types.txt:258``).
TRIBAL_CAPITAL_HOLDING = "tribal_holding"

#: Title prefixes the holding rule applies to. CK3 history never sets a
#: government on a barony (`verified` 2026-12-01: 3 of 7981 `government =` lines in
#: the 1.21 install sit on a barony); a baron's government follows his holding in game.
HOLDING_RULE_PREFIXES = frozenset("ckde")


def load_holder_rules(path: Path) -> list[tuple[str, str, str, str]]:
    """``overrides/holder_government.csv`` -> ``(field, value, ck3 government, note)``.

    A row says: a holder whose CK2 ``field`` (``culture``, ``culture_group`` or
    ``religion``) equals ``value`` gets ``ck3_government`` instead of what the
    holding rule would pick. It is how a mod keeps the holders its CK2
    ``potential`` triggers carve out of a government (Faerun's
    ``theocratic_feudal_government``) out of the generic rule.
    """
    out: list[tuple[str, str, str, str]] = []
    if not path.exists():
        return out
    with path.open(newline="", encoding="utf-8") as handle:
        lines = (ln for ln in handle if ln.strip() and not ln.lstrip().startswith("#"))
        for row in csv.DictReader(lines):
            out.append(
                (
                    row["ck2_field"].strip(),
                    row["ck2_value"].strip(),
                    row["ck3_government"].strip(),
                    (row.get("note") or "").strip(),
                )
            )
    return out


def load_ecclesiastical_rows(path: Path) -> dict[str, bool]:
    """``overrides/ecclesiastical_religions.csv`` -> {CK2 religion id: is a Christian faith}.

    The optional ``christian_faith`` column (``yes``) marks the rows that also
    carry ``special_doctrine_is_christian_faith``; absent or anything else is no.
    """
    if not path.exists():
        return {}
    with path.open(newline="", encoding="utf-8") as handle:
        lines = (ln for ln in handle if ln.strip() and not ln.lstrip().startswith("#"))
        return {
            row["ck2_religion"].strip(): (row.get("christian_faith") or "").strip().lower()
            == "yes"
            for row in csv.DictReader(lines)
        }


def load_ecclesiastical_religions(path: Path) -> frozenset[str]:
    """``overrides/ecclesiastical_religions.csv`` -> CK2 religion ids."""
    return frozenset(load_ecclesiastical_rows(path))


def _holder_rule(
    holder: HolderFacts | None, rules: list[tuple[str, str, str, str]]
) -> tuple[str, str, str, str] | None:
    if holder is None:
        return None
    facts = {
        "culture": holder.culture,
        "culture_group": holder.culture_group,
        "religion": holder.religion,
    }
    for rule in rules:
        if facts.get(rule[0]) == rule[1]:
            return rule
    return None


def derive_government(
    *,
    title_id: str,
    keywords: dict[str, object],
    explicit_ck2: str | None = None,
    is_republic: bool = False,
    government_map: dict[str, str] | None = None,
    mod: str,
    capital_holding: str | None = None,
    holder: HolderFacts | None = None,
    holder_rules: list[tuple[str, str, str, str]] | None = None,
    ecclesiastical_religions: frozenset[str] = frozenset(),
) -> GovernmentChoice:
    """The CK3 government of one title, first match wins.

    Priority, and why each step is where it is:

    1. an explicit CK2 ``government = x`` in ``history/titles`` (44 uses) —
       the only place CK2 states a government outright, so it wins;
    2. ``mercenary`` / ``holy_order`` / ``pirate`` / ``tribe`` title flags —
       CK2 gates the matching government's ``potential`` on exactly these;
    3. a title declared in ``republics.txt`` — CK2's merchant-republic marker;
    4. ``controls_religion`` / ``caliphate`` — a religious head;
    5. a holder rule (``overrides/holder_government.csv``) — the holders a
       mod's own CK2 government ``potential`` carves out of the next rule;
    6. **the holding rules**: a county-or-higher title whose capital holding is
       a CK3 ``tribal_holding`` is tribal; one whose capital holding is a
       ``church_holding`` is a theocracy (ecclesiastical for the religions of
       ``ecclesiastical_religions.csv``). This is CK2's own historical
       start rule (``theocratic_government_potential_trigger``: ``higher_tier_than
       = BARON`` + ``capital_holding = { holding_type = temple }``) and CK3's
       (``theocracy_government.primary_holding = church_holding``);
    7. :data:`DEFAULT_GOVERNMENT`.

    No DLC fallback anywhere: theocracy and republic are emitted as CK3's
    real governments even where playing them needs By God Alone or Silk &
    Silver (user decision 2026-12-01, ``docs/DECISIONS.md``).
    """
    government_map = government_map or {}

    def theocracy() -> tuple[str, str]:
        """(government, reason suffix): ecclesiastical for the listed religions."""
        if holder is not None and holder.religion in ecclesiastical_religions:
            return (
                ECCLESIASTICAL_GOVERNMENT,
                f"; holder religion {holder.religion} is in ecclesiastical_religions.csv",
            )
        return RELIGIOUS_HEAD_GOVERNMENT, ""

    if explicit_ck2:
        mapped = government_map.get(explicit_ck2)
        if mapped:
            suffix = ""
            if mapped == RELIGIOUS_HEAD_GOVERNMENT:
                mapped, suffix = theocracy()
            return GovernmentChoice(
                mapped,
                f"CK2 history/titles government = {explicit_ck2}{suffix}",
                derived=False,
            )
        return GovernmentChoice(
            DEFAULT_GOVERNMENT,
            f"CK2 government {explicit_ck2} has no CK3 target in government_map.csv",
        )

    def flag(key: str) -> bool:
        value = keywords.get(key)
        if isinstance(value, bool):
            return value
        if isinstance(value, int):
            return bool(value)
        if isinstance(value, str):
            return value.lower() in ("yes", "true", "1")
        return False

    for key, government, why in FLAG_GOVERNMENTS:
        if flag(key):
            return GovernmentChoice(government, why.replace("{mod}", mod))
    if is_republic:
        return GovernmentChoice(
            REPUBLIC_GOVERNMENT, "declared in CK2 common/landed_titles/republics.txt"
        )
    if flag("controls_religion") or flag("caliphate"):
        gov, suffix = theocracy()
        return GovernmentChoice(
            gov, "CK2 controls_religion / caliphate = yes (religious head)" + suffix
        )
    if title_id[:1] in HOLDING_RULE_PREFIXES and capital_holding == THEOCRACY_CAPITAL_HOLDING:
        rule = _holder_rule(holder, holder_rules or [])
        if rule is not None:
            return GovernmentChoice(
                rule[2],
                f"temple capital, but the holder's CK2 {rule[0]} = {rule[1]} "
                f"is carved out of theocracy ({rule[3] or 'holder_government.csv'})",
            )
        gov, suffix = theocracy()
        return GovernmentChoice(
            gov,
            "capital holding is a temple (CK2 theocratic_government_potential_trigger; "
            "CK3 theocracy primary_holding = church_holding)" + suffix,
        )
    if title_id[:1] in HOLDING_RULE_PREFIXES and capital_holding == TRIBAL_CAPITAL_HOLDING:
        return GovernmentChoice(
            "tribal_government",
            "capital holding is tribal (CK3 tribal_government.primary_holding = "
            "tribal_holding; CK2 gives it feudal only for want of a `tribe` flag)",
        )
    return GovernmentChoice(
        DEFAULT_GOVERNMENT, "no CK2 marker; feudal is the CK2 and CK3 baseline"
    )


# ----------------------------------------------------------- succession laws


@dataclass(frozen=True)
class LawTarget:
    """One row of the CK2 -> CK3 succession-law table."""

    ck3: str
    #: the CK3 law group the id belongs to; CK3 replaces per group, so at most
    #: one law of a group may be emitted for a date.
    group: str
    #: government the CK3 law needs; when the title's government differs the
    #: converter emits :attr:`fallback` instead and comments the CK2 law.
    requires_government: str | None = None
    fallback: str | None = None
    note: str | None = None


ORDER = "succession_order_laws"
GENDER = "succession_gender_laws"
TITLE = "title_succession_laws"

#: CK2 succession-order law -> CK3.  Ids checked against
#: ``common/laws/00_succession_laws.txt`` and
#: ``common/laws/01_title_succession_laws.txt`` (CK3 1.19).
SUCCESSION_LAWS: dict[str, LawTarget] = {
    # --- CK2 base, order ---------------------------------------------------
    "succ_gavelkind": LawTarget("partition_succession_law", ORDER),
    "succ_elective_gavelkind": LawTarget("confederate_partition_succession_law", ORDER),
    "succ_primogeniture": LawTarget("single_heir_succession_law", ORDER),
    "succ_ultimogeniture": LawTarget("single_heir_succession_law_youngest", ORDER),
    "succ_seniority": LawTarget(
        "single_heir_succession_law",
        ORDER,
        note="CK3 has no seniority; oldest dynast becomes oldest child",
    ),
    "succ_eldership": LawTarget(
        "single_heir_succession_law",
        ORDER,
        note="CK3 has no eldership; oldest dynast becomes oldest child",
    ),
    "succ_turkish_succession": LawTarget(
        "confederate_partition_succession_law",
        ORDER,
        note="CK3 has no Turkish succession; confederate partition is the nearest",
    ),
    "succ_nomad_succession": LawTarget("single_heir_succession_kurultai_law", ORDER),
    "succ_appointment": LawTarget("appointment_succession_law", ORDER),
    "succ_open_elective": LawTarget("acclamation_succession_law", ORDER),
    "succ_byzantine_elective": LawTarget("acclamation_succession_law", ORDER),
    # CK3 1.21 `city_succession_law` is barony-only (`can_keep` needs
    # `highest_held_title_tier < tier_county`, common/laws/00_succession_laws.txt:1056),
    # so a county-or-higher republic takes the elective law instead; both start
    # by themselves (`should_start_with`), which is why vanilla's own commune
    # titles write no law at all.
    "succ_patrician_elective": LawTarget(
        "republican_elective_succession_law",
        ORDER,
        requires_government="republic_government",
        fallback="feudal_elective_succession_law",
        note="CK3 has no patrician families; republican election is the nearest",
    ),
    "succ_catholic_bishopric": LawTarget("bishop_theocratic_succession_law", ORDER),
    "succ_papal_succession": LawTarget("temporal_head_of_faith_succession_law", TITLE),
    # --- CK2 base, title-level elective -----------------------------------
    "succ_feudal_elective": LawTarget("feudal_elective_succession_law", TITLE),
    "succ_hre_elective": LawTarget("princely_elective_succession_law", TITLE),
    "succ_tanistry": LawTarget("gaelic_elective_succession_law", TITLE),
    # --- Faerun-custom ----------------------------------------------------
    "succ_nomadic_elective": LawTarget("single_heir_succession_kurultai_law", ORDER),
    "succ_magic_elective": LawTarget("feudal_elective_succession_law", TITLE),
    "succ_divine_elective": LawTarget("feudal_elective_succession_law", TITLE),
    "succ_popular_elective": LawTarget("feudal_elective_succession_law", TITLE),
    "succ_magic_dynastic": LawTarget("single_heir_succession_law", ORDER),
    "succ_divine_dynastic": LawTarget("single_heir_succession_law", ORDER),
    "succ_ordning": LawTarget(
        "tribal_elective_succession_law",
        TITLE,
        note="the Ordning caste ladder has no CK3 mechanic; tribal elective only",
    ),
    # Order-chosen successions: theocratic in CK3, but bishop_theocratic only
    # makes sense on a theocracy, so a feudal holder gets the elective instead.
    "succ_magic_wizard": LawTarget(
        "bishop_theocratic_succession_law",
        ORDER,
        requires_government="theocracy_government",
        fallback="feudal_elective_succession_law",
    ),
    "succ_magic_warlock": LawTarget(
        "bishop_theocratic_succession_law",
        ORDER,
        requires_government="theocracy_government",
        fallback="feudal_elective_succession_law",
    ),
    "succ_divine_cleric": LawTarget(
        "bishop_theocratic_succession_law",
        ORDER,
        requires_government="theocracy_government",
        fallback="feudal_elective_succession_law",
    ),
    "succ_divine_druid": LawTarget(
        "bishop_theocratic_succession_law",
        ORDER,
        requires_government="theocracy_government",
        fallback="feudal_elective_succession_law",
    ),
    "succ_divine_monk": LawTarget(
        "bishop_theocratic_succession_law",
        ORDER,
        requires_government="theocracy_government",
        fallback="feudal_elective_succession_law",
    ),
    "succ_yikaria": LawTarget(
        "bishop_theocratic_succession_law",
        ORDER,
        requires_government="theocracy_government",
        fallback="feudal_elective_succession_law",
    ),
    "succ_wychlaran": LawTarget(
        "bishop_theocratic_succession_law",
        ORDER,
        requires_government="theocracy_government",
        fallback="feudal_elective_succession_law",
    ),
    "succ_magister": LawTarget(
        "bishop_theocratic_succession_law",
        ORDER,
        requires_government="theocracy_government",
        fallback="feudal_elective_succession_law",
    ),
    "succ_bahamut": LawTarget(
        "bishop_theocratic_succession_law",
        ORDER,
        requires_government="theocracy_government",
        fallback="feudal_elective_succession_law",
    ),
    # --- gender -----------------------------------------------------------
    "agnatic_succession": LawTarget("male_only_law", GENDER),
    "cognatic_succession": LawTarget("male_preference_law", GENDER),
    "true_cognatic_succession": LawTarget("equal_law", GENDER),
    "enatic_cognatic_succession": LawTarget("female_preference_law", GENDER),
    "enatic_succession": LawTarget("female_only_law", GENDER),
}

#: CK2 laws that are not succession laws at all.  They are matched by prefix so
#: the whole ``*_voting_power_<n>`` / ``centralization_<n>`` family is covered
#: without listing every level.  CK3 has no dated equivalent for any of them
#: (crown authority is a realm law set in game, not in history).
NON_SUCCESSION_LAW_PREFIXES: tuple[str, ...] = (
    "banish_voting_power",
    "centralization",
    "execution_voting_power",
    "grant_title_voting_power",
    "imprison_voting_power",
    "law_voting_power",
    "revoke_title_law",
    "revoke_title_voting_power",
    "succession_voting_power",
    "war_voting_power",
    "ze_",
)

#: CK2 succession laws with no CK3 target of any kind.
UNMAPPED_SUCCESSION_LAWS: dict[str, str] = {
    "succ_offmap_succession": "CK2 offmap-power succession; CK3 has no offmap realms",
}


#: CK3 1.21 laws a *tribal* ruler cannot hold, and the law of the same group
#: it can (`verified` 2026-12-01, `common/laws/00_succession_laws.txt` and
#: `scripted_triggers/00_law_triggers.txt`): `partition_succession_law` and
#: `single_heir_succession_law_youngest` need a feudal, clan or Japanese
#: government (`can_have_partition_succession_law_trigger:300`,
#: `can_have_single_heir_youngest_succession_law_trigger:455` "Non-tribals only");
#: the elective title laws other than tribal/gaelic need a feudal or clan one;
#: acclamation/appointment/kurultai need merit, Japanese or nomad. A tribal
#: realm's order law is `confederate_partition_succession_law`.
TRIBAL_LAW_SUBSTITUTES: dict[str, str] = {
    "partition_succession_law": "confederate_partition_succession_law",
    "single_heir_succession_law": "confederate_partition_succession_law",
    "single_heir_succession_law_youngest": "confederate_partition_succession_law",
    "single_heir_succession_kurultai_law": "confederate_partition_succession_law",
    "acclamation_succession_law": "confederate_partition_succession_law",
    "appointment_succession_law": "confederate_partition_succession_law",
    "feudal_elective_succession_law": "tribal_elective_succession_law",
    "princely_elective_succession_law": "tribal_elective_succession_law",
}


@dataclass
class LawMapping:
    """Result of :func:`map_succession_laws`."""

    #: CK3 law ids to put inside ``succession_laws = { }``, in group order.
    laws: list[str]
    #: ``(ck2 law, reason)`` for every CK2 law that produced no CK3 law.
    dropped: list[tuple[str, str]]
    #: ``(ck2 law, note)`` for laws that mapped but lost meaning.
    notes: list[tuple[str, str]]


_GROUP_ORDER = (ORDER, TITLE, GENDER)


def map_succession_laws(
    ck2_laws: list[str], *, government: str = DEFAULT_GOVERNMENT
) -> LawMapping:
    """Map the ``law = x`` lines of one CK2 dated block to CK3.

    CK3 replaces laws per group, so at most one law per group survives; a
    second CK2 law of the same group is dropped with a reason (CK2 itself
    cannot have two, but a converted file may list an order law twice across a
    repeated date).
    """
    chosen: dict[str, str] = {}
    dropped: list[tuple[str, str]] = []
    notes: list[tuple[str, str]] = []
    for law in ck2_laws:
        if law.startswith(NON_SUCCESSION_LAW_PREFIXES):
            dropped.append((law, "not a succession law; CK3 has no dated equivalent"))
            continue
        if law in UNMAPPED_SUCCESSION_LAWS:
            dropped.append((law, UNMAPPED_SUCCESSION_LAWS[law]))
            continue
        target = SUCCESSION_LAWS.get(law)
        if target is None:
            dropped.append((law, "unknown CK2 law"))
            continue
        ck3 = target.ck3
        needed = target.requires_government
        satisfied = (
            not needed
            or needed == government
            or (needed == "theocracy_government" and government in THEOCRACY_GOVERNMENTS)
        )
        if needed and not satisfied:
            if not target.fallback:
                dropped.append(
                    (law, f"CK3 {ck3} needs {target.requires_government}")
                )
                continue
            notes.append(
                (
                    law,
                    f"{ck3} needs {target.requires_government}, holder is "
                    f"{government}; emitted {target.fallback}",
                )
            )
            ck3 = target.fallback
        if government == "tribal_government":
            swap = TRIBAL_LAW_SUBSTITUTES.get(ck3)
            if swap:
                notes.append(
                    (law, f"{ck3} is not valid for tribal_government; emitted {swap}")
                )
                ck3 = swap
        group = target.group
        if group in chosen and chosen[group] != ck3:
            dropped.append((law, f"CK3 group {group} already set to {chosen[group]}"))
            continue
        chosen[group] = ck3
        if target.note:
            notes.append((law, target.note))
    laws = [chosen[g] for g in _GROUP_ORDER if g in chosen]
    return LawMapping(laws=laws, dropped=dropped, notes=notes)
