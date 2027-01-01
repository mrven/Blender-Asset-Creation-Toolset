"""Regression tests for FBX action, NLA and keying options (#46, #16)."""

from pathlib import Path
import shutil
import sys
import tempfile

import bpy

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "tests"))
import fbx_baseline as baseline

OUT = Path(tempfile.mkdtemp(prefix="act_issue46_", dir=str(ROOT)))


def export_case(case_id, all_actions, nla_strips, force_keys, active=True):
    case_dir = OUT / case_id
    case_dir.mkdir()
    baseline.reset_scene(enable_addon=True)
    objects = baseline.fixture_character(with_nla=True)
    if not active:
        objects[0].animation_data.action = None
    settings = baseline.case_settings({
        "export_mode": "ALL",
        "export_custom_options": True,
        "export_all_actions": all_actions,
        "export_nla_strips": nla_strips,
        "export_force_start_end_keying": force_keys,
    })
    baseline.apply_settings(settings, case_dir)
    result = bpy.ops.object.act_export()
    if "FINISHED" not in result:
        raise RuntimeError(f"Export failed for {case_id}: {result}")
    path = case_dir / "CharacterRig.fbx"
    if not path.is_file():
        raise RuntimeError(f"Missing export for {case_id}")
    return baseline.import_snapshot(path)


def check(condition, message):
    if not condition:
        raise AssertionError(message)
    print("PASS " + message, flush=True)


def action_names(snapshot):
    return [action["name"] for action in snapshot["actions"]]


def curve_count(snapshot):
    return sum(len(action["fcurves"]) for action in snapshot["actions"])


try:
    active = export_case("active_only", False, False, False)
    check(len(active["actions"]) == 1,
          "All Actions off exports only one active animation")
    actions = export_case("all_actions", True, False, False)
    names = action_names(actions)
    check(len(names) == 2 and any(name.endswith("|Idle") for name in names)
          and any(name.endswith("|Wave") for name in names),
          "All Actions without NLA exports Idle and Wave once each")

    nla = export_case("nla_only", False, True, False, active=False)
    check(len(nla["actions"]) == 1 and action_names(nla)[0].endswith("|Wave"),
          "NLA-only export contains one Wave take without action duplication")
    forced = export_case("all_actions_forced", True, False, True)
    check(action_names(forced) == names,
          "Force Start/End Keying does not change the exported action set")
    check(curve_count(forced) > curve_count(actions),
          "Force Start/End Keying off avoids extra animation channels")
finally:
    shutil.rmtree(OUT, ignore_errors=True)

print("RESULT: FBX animation option tests passed", flush=True)
