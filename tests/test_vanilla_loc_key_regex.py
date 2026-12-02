"""The vanilla loc key cache must see both `KEY:0 "x"` and 1.21's version-less `KEY: "x"`."""

import importlib.util
from pathlib import Path

_spec = importlib.util.spec_from_file_location(
    "bvk", Path(__file__).resolve().parents[1] / "scripts" / "build_ck3_vanilla_loc_keys.py"
)
bvk = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(bvk)


def test_key_regex_takes_versioned_and_versionless_keys() -> None:
    assert bvk.KEY_RE.match(' ARMY_NAME: "x"').group(1) == "ARMY_NAME"
    assert bvk.KEY_RE.match(' ADDRESS:0 "x"').group(1) == "ADDRESS"
    assert bvk.KEY_RE.match(' k.a-b:12 "x"').group(1) == "k.a-b"
    assert bvk.KEY_RE.match("l_english:") is None
