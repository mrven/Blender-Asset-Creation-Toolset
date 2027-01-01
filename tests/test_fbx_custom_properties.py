"""Regression tests for native-like FBX custom property defaults (#43)."""

from pathlib import Path
import shutil
import sys
import tempfile

import bpy

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "tests"))
import fbx_baseline as baseline

OUT = Path(tempfile.mkdtemp(prefix="act_issue43_", dir=str(ROOT)))


def without_custom_properties(value):
    if isinstance(value, dict):
        return {
            key: without_custom_properties(item)
            for key, item in value.items() if key != "custom_properties"
        }
    if isinstance(value, list):
        return [without_custom_properties(item) for item in value]
    return value


def export_case(case_id, custom_options, export_custom_props):
    case_dir = OUT / case_id
    case_dir.mkdir()
    baseline.reset_scene(enable_addon=True)
    objects = baseline.fixture_static()
    for obj in objects:
        obj["issue43_metadata"] = "ACT metadata"
        obj["issue43_payload"] = "x" * 262144
        obj.data["issue43_metadata"] = "ACT mesh metadata"
        obj.data["issue43_payload"] = "y" * 262144
    settings = baseline.case_settings({
        "export_mode": "ALL",
        "export_target_engine": "UNREAL",
        "export_custom_options": custom_options,
        "export_custom_props": export_custom_props,
    })
    baseline.apply_settings(settings, case_dir)
    result = bpy.ops.object.act_export()
    if "FINISHED" not in result:
        raise RuntimeError(f"Export failed for {case_id}: {result}")
    path = case_dir / "Body.fbx"
    if not path.is_file():
        raise RuntimeError(f"Missing export for {case_id}")
    snapshot = baseline.import_snapshot(path)
    return path.stat().st_size, snapshot


def custom_property_names(snapshot):
    names = set()
    for obj in snapshot["objects"]:
        names.update(obj["custom_properties"])
        if "mesh" in obj:
            names.update(obj["mesh"]["custom_properties"])
    return names


def check(condition, message):
    if not condition:
        raise AssertionError(message)
    print("PASS " + message, flush=True)


try:
    default_size, default_snapshot = export_case("default", False, True)
    enabled_size, enabled_snapshot = export_case("enabled", True, True)
    disabled_size, disabled_snapshot = export_case("disabled", True, False)

    check(not custom_property_names(default_snapshot),
          "Default FBX export excludes custom properties like Blender")
    check("issue43_metadata" in custom_property_names(enabled_snapshot),
          "Custom options explicitly include object custom properties")
    check("issue43_payload" in custom_property_names(enabled_snapshot),
          "Custom options include large custom property payloads")
    check(not custom_property_names(disabled_snapshot),
          "Custom Properties off excludes custom properties")
    check(default_size < enabled_size,
          f"Excluding custom properties reduces FBX size ({default_size} < {enabled_size})")
    check(without_custom_properties(default_snapshot) == without_custom_properties(enabled_snapshot),
          "Custom property choice does not change exported geometry or transforms")
    check(without_custom_properties(default_snapshot) == without_custom_properties(disabled_snapshot),
          "Both disabled paths produce equivalent assets")
finally:
    shutil.rmtree(OUT, ignore_errors=True)

print("RESULT: FBX custom property tests passed", flush=True)
