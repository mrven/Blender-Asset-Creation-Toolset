"""Regression tests for issue #45 and the Export Full Hierarchy option."""

from pathlib import Path
import shutil
import sys
import tempfile

import bpy

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "tests"))

import fbx_baseline as baseline


OUT = Path(tempfile.mkdtemp(prefix="act_issue45_", dir=str(ROOT)))
EXTENSIONS = {"FBX": ".fbx", "OBJ": ".obj", "GLTF": ".glb"}


def export_case(export_format, target, selection="full", full_hierarchy=False, multiple_roots=False):
    label = f"{export_format}_{target}_{selection}_{full_hierarchy}_{multiple_roots}"
    case_dir = OUT / label
    case_dir.mkdir(parents=True)
    baseline.reset_scene(enable_addon=True)
    objects = baseline.fixture_hierarchy()
    bevel = bpy.data.objects["Body"].modifiers.new("PreparationCheck", "BEVEL")
    bevel.width = 0.1
    bevel.segments = 2

    other_root = None
    other_mesh = None
    if multiple_roots:
        other_root = bpy.data.objects.new("OtherRoot", None)
        bpy.context.scene.collection.objects.link(other_root)
        other_mesh = baseline.make_mesh("OtherMesh", bpy.context.scene.collection, location=(5, 0, 0))
        other_mesh.parent = other_root

    root = bpy.data.objects["AssetRoot"]
    if selection == "parent":
        selected = [root]
    elif selection == "child":
        selected = [bpy.data.objects["Detail"]]
    elif selection == "children":
        selected = [bpy.data.objects["Body"], bpy.data.objects["Detail"]]
    elif selection == "multi_children":
        selected = [bpy.data.objects["Detail"], other_mesh]
    else:
        selected = objects + ([other_root, other_mesh] if multiple_roots else [])
    baseline.select_objects(selected, selected[0])

    settings = baseline.case_settings({
        "export_mode": "PARENT",
        "export_format": export_format,
        "export_target_engine": target,
        "export_full_hierarchy": full_hierarchy,
    })
    baseline.apply_settings(settings, case_dir)
    result = bpy.ops.object.act_export()
    if "FINISHED" not in result:
        raise RuntimeError(f"Export failed for {label}: {result}")
    selected_after = [obj.name for obj in bpy.context.selected_objects]
    files = sorted(case_dir.glob("*" + EXTENSIONS[export_format]), key=lambda path: path.name)
    snapshots = [baseline.import_snapshot(path) for path in files]
    return files, snapshots, selected_after


def check(condition, message, failures):
    if condition:
        print("PASS " + message, flush=True)
    else:
        failures.append(message)
        print("FAIL " + message, flush=True)


FAILURES = []
CASES = [
    ("FBX", "UNITY"),
    ("FBX", "UNITY_PRE_ROTATED"),
    ("FBX", "UNREAL"),
    ("OBJ", "UNITY"),
    ("OBJ", "UNREAL"),
    ("GLTF", "UNITY"),
]

try:
    for export_format, target in CASES:
        _, reference, _ = export_case(export_format, target)
        label = f"{export_format} / {target}"

        _, actual, selected_after = export_case(export_format, target, "parent")
        check(actual == reference, label + ": parent-only equals full selection", FAILURES)
        check(selected_after == ["AssetRoot"], label + ": parent selection restored", FAILURES)

        _, actual, selected_after = export_case(
            export_format, target, "child", full_hierarchy=True,
        )
        check(actual == reference, label + ": child resolves full hierarchy", FAILURES)
        check(selected_after == ["Detail"], label + ": child selection restored", FAILURES)

    files, _, selected_after = export_case("FBX", "UNITY", "child")
    check(not files, "Full Hierarchy off preserves child-only behavior", FAILURES)
    check(selected_after == ["Detail"], "Disabled option restores child selection", FAILURES)

    files, _, selected_after = export_case("FBX", "UNITY", "children", full_hierarchy=True)
    check(len(files) == 1 and files[0].name == "AssetRoot.fbx",
          "Multiple members produce one hierarchy file", FAILURES)
    check(set(selected_after) == {"Body", "Detail"}, "Multiple member selection restored", FAILURES)

    files, snapshots, selected_after = export_case(
        "FBX", "UNITY", "multi_children", full_hierarchy=True, multiple_roots=True,
    )
    check([path.name for path in files] == ["AssetRoot.fbx", "OtherRoot.fbx"],
          "Children from separate roots export both hierarchies", FAILURES)
    check(set(selected_after) == {"Detail", "OtherMesh"}, "Separate root selections restored", FAILURES)
    check(all(snapshot["objects"] for snapshot in snapshots), "Both hierarchy files contain objects", FAILURES)
finally:
    shutil.rmtree(OUT, ignore_errors=True)

if FAILURES:
    raise AssertionError("\n".join(FAILURES))
print("RESULT: parent-only and full-hierarchy selection tests passed", flush=True)
