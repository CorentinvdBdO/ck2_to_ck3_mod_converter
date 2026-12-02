# Faith government and doctrine audit (lane `religion-doctrines-121`)

Install: CK3 1.21.0.3, `G/` = `../claudespace/game_files`. Every line `verified` by reading the file unless marked `assumed`.

## What pairs a faith with `ecclesiastical_government`
- **A field, not a doctrine.** `faith.faith_theocratic_goverment_type` is the faith's `theocracy_government_type`, else its religion's, else `theocracy_government` (`G/common/religion/faith_types/_faith_types.info:11`, `religion_types/_religion_types.info:11`). Vanilla sets it once, on `christianity_religion` (`religion_types/00_christianity.txt:5`). The code side of the lookup is the engine (grep for the key outside those two `.info` files finds only users).
- **`special_doctrine_is_christian_faith` does not set it.** The doctrine (`doctrine_types/40_doctrines_special.txt:1-31`) carries parameters `special_doctrine_is_christian_faith`, `christian_syncretic_recipient`, `has_clerical_regions`, `amber_prayer_beads`, a Christian-syncretism hostility override, `+0.01 wine sell price`. It gates:
  - PAM clerical regions / archdioceses / cardinals / ecumenical councils (`has_clerical_regions`, ~60 uses in `common/` and `events/`, e.g. `pam_scripted_triggers.txt:800`, `activities/activity_types/ecumenical_council.txt:37`, `window_title.gui:1125`);
  - saint triggers (`pam_saint_triggers.txt:79-82`), passive rite learning (`passive_rite_learning_triggers.txt:34`), four PAM host triggers (`pam_scripted_triggers.txt:5996-6039`);
  - the `is_christian_faith` doctrine group (`doctrine_group_types/00_doctrine_group_types.txt:141`) and Christian syncretism tenet views.
  Nothing in it touches government.
- **Both theocratic governments share one gate**: `can_get_government = { theocratic_lay_clergy_trigger = yes }` (`governments/02_theocratic_government_types.txt:24,102`). That trigger (`pam_scripted_triggers.txt:7087-7104`) is vacuously true unless the faith's main rite has `doctrine_theocracy_lay_clergy`; then only a cardinal, an archdiocese holder or landless clergy qualify.

## How the engine reassigns a holder whose faith disagrees
- `pam_align_theocracy_with_faith_government_effect` (`scripted_effects/11_dlc_pam_scripted_effects.txt:430-440`): a holder with a theocracy flag but not `government_is_ecclesiastical`, whose `faith.faith_theocratic_goverment_type` is `ecclesiastical_government`, and who passes `theocratic_lay_clergy_trigger`, gets `change_government = ecclesiastical_government`. One direction only (theocracy -> ecclesiastical); ecclesiastical is `sticky_government`.
- Called from `title_on_actions.txt:427`, `government_on_actions.txt:171`, `yearly_on_actions.txt:2577`. A theocracy_government holder of a faith carrying the field is flipped at the next pulse (`verified` by reading the effect); a Faerun ecclesiastical holder of a faith with no field was left alone (`assumed`: the effect has no reverse branch). Now both sides agree, so no flip is needed.
- `faith_conversion.0004` (`events/religion_events/faith_conversion_events.txt:260-278`): a landed theocrat whose faith is lay-clergy and fails the trigger is reset to feudal (`assign_feudal_governments_effect`). Hence **an ecclesiastical faith must never be lay clergy**; the converter's `decide_doctrines` never yields `doctrine_theocracy_lay_clergy` (default `doctrine_theocracy_temporal`), asserted by a test and by `check_religion_doctrines.py --mod`.
- Other users of the faith's type: grant-title picker (`scripted_rules/01_grant_title_rules.txt:45`), laamp events (`ep3_laamp_events.txt:1946`), PAM clergy (`pam_clergy_events.txt:670`), purchase-sacred-land tooltip.

## What the converter emits now
- `overrides/ecclesiastical_religions.csv` (core 14 CK2 christian religions, add-on 5 Faerun `priests_can_inherit = no` religions) gains a `christian_faith` column.
- Every listed religion's faith gets `faith_details = { theocracy_government_type = ecclesiastical_government }`. History (`titles`) and faith now read the same CSV.
- `special_doctrine_is_christian_faith` is added only where `christian_faith = yes` (the 14 CK2 christian religions - not present in Faerun, so 0 faiths there). Giving it to the Faerun add-on rows would grant them clerical regions, Christian syncretism and wine pricing for a Karaturan church: not faithful, so those rows say `no`.
- `doctrine_clerical_succession_spiritual_appointment` was already emitted from `priests_can_inherit = no` (vanilla pairs ecclesiastical with an appointed clergy: `00_christianity.txt:36`); unchanged.

## Doctrine/tenet audit
`uv run scripts/check_religion_doctrines.py [--mod DIR]` (in `ci/checks.sh`, prints `MISSES: 0`):
- Part 1: every doctrine the step can emit (48 ids: the 27 `PAGANISM_DEFAULTS`, every `decide_doctrines` literal, jizya, unreformed, Christian) is a top-level key of `doctrine_types` and sits in the `doctrine_group_type` it is filed under; 7 tenets exist in `tenet_types`; `ecclesiastical_government` exists; the CSV column is yes/no.
- Part 2: per faith in a generated mod: every doctrine/tenet exists, all 27 mandatory groups have exactly one pick (a faith doctrine of the same group as the religion's overrides it, legal per `_faith_types.info` "Faith doctrines are additive ... a doctrine on the Rite in the same group takes precedence"), at most `FAITH_CORE_TENETS_CAP = 3` tenets (`00_defines.txt:918`), government field iff CSV row, never lay clergy, Christian doctrine iff `christian_faith = yes`.
- Result: 0 misses on the shipped step and on the regenerated Faerun mod (94 faiths, 5 ecclesiastical, 0 Christian-flagged).
- `assumed`: dynamic main rites keep the faith doctrines (`_faith_types.info:39`); not verified beyond the load test.
