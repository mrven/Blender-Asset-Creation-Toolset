"""Validate an ACT FBX baseline without requiring Blender.

Usage: python tests/validate_fbx_baseline.py tests/baselines/fbx/2027.1
"""

import argparse
import hashlib
import json
from pathlib import Path


CHARACTER_CASES = ("character_single_action", "character_nla", "character_unreal")


def sha256(path):
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def meshes(snapshot):
    return [obj for obj in snapshot["objects"] if obj["type"] == "MESH"]


def armatures(snapshot):
    return [obj for obj in snapshot["objects"] if obj["type"] == "ARMATURE"]


def curve_count(snapshot):
    return sum(len(action["fcurves"]) for action in snapshot["actions"])


def require(condition, message):
    if not condition:
        raise AssertionError(message)


def validate(root):
    manifest = json.loads((root / "manifest.json").read_text(encoding="utf-8"))
    require(manifest["format_version"] == 1, "Unsupported baseline format")
    require(manifest["status"] == "ok", "Baseline contains failed cases")
    require(manifest["case_count"] == len(manifest["cases"]), "Incorrect case count")
    require(manifest["file_count"] > 0, "Baseline has no FBX files")

    cases = {}
    actual_files = 0
    actual_bytes = 0
    for entry in manifest["cases"]:
        case_id = entry["case_id"]
        case = json.loads((root / entry["path"]).read_text(encoding="utf-8"))
        cases[case_id] = case
        require(case["status"] == "ok", f"{case_id}: failed case")
        require(case["source_snapshot"]["objects"], f"{case_id}: empty source scene")
        require(len(case["files"]) == entry["file_count"], f"{case_id}: incorrect file count")
        for item in case["files"]:
            require(item["status"] == "ok", f"{case_id}/{item['path']}: failed import")
            path = root / case_id / item["path"]
            require(path.is_file(), f"Missing {path}")
            require(path.stat().st_size == item["size"] > 0, f"Incorrect size: {path}")
            require(sha256(path) == item["sha256"], f"Incorrect SHA-256: {path}")
            require(item["snapshot"]["objects"], f"{case_id}/{item['path']}: empty imported scene")
            actual_files += 1
            actual_bytes += item["size"]

    require(actual_files == manifest["file_count"], "Incorrect total FBX count")
    require(len(cases) == manifest["case_count"], "Duplicate case IDs")

    for case_id in ("all_unity_default", "all_unreal_default", "all_unity_pre_rotated"):
        require(len(meshes(cases[case_id]["files"][0]["snapshot"])) == 2,
                f"{case_id}: expected two meshes")
    require(len(meshes(cases["all_unity_combined_named"]["files"][0]["snapshot"])) == 1,
            "Combined ALL export did not produce one mesh")
    require(len(meshes(cases["parent_hierarchy_combined"]["files"][0]["snapshot"])) == 1,
            "Combined parent export did not produce one mesh")

    hierarchy = cases["parent_hierarchy_unity"]["files"][0]["snapshot"]["objects"]
    hierarchy_parents = {obj["name"]: obj["parent"] for obj in hierarchy}
    require(hierarchy_parents.get("Pivot") == "AssetRoot", "Hierarchy lost AssetRoot -> Pivot")
    require(hierarchy_parents.get("Body") == "Pivot", "Hierarchy lost Pivot -> Body")
    require(hierarchy_parents.get("Detail") == "Body", "Hierarchy lost Body -> Detail")

    triangulated = meshes(cases["modifiers_triangulated"]["files"][0]["snapshot"])
    require(triangulated and all(
        len(polygon["vertices"]) == 3 for mesh in triangulated for polygon in mesh["mesh"]["polygons"]
    ), "Triangulated export contains non-triangle polygons")

    no_materials = meshes(cases["modifiers_delete_materials"]["files"][0]["snapshot"])
    require(no_materials and all(
        not any(mesh["mesh"]["materials"]) for mesh in no_materials
    ), "Delete Materials export retained materials")

    shape_snapshot = cases["shape_keys"]["files"][0]["snapshot"]
    shape_meshes = meshes(shape_snapshot)
    require(len(shape_meshes) == 1, "Shape-key export did not produce one mesh")
    keys = shape_meshes[0]["mesh"]["shape_keys"]
    require(keys and [key["name"] for key in keys["keys"]] == ["Basis", "Smile"],
            "Shape keys were not preserved")
    require(all(key["coordinates"] for key in keys["keys"]), "Shape-key coordinates are empty")

    character_summary = {}
    for case_id in CHARACTER_CASES:
        case = cases[case_id]
        source = case["source_snapshot"]
        require(curve_count(source) > 0, f"{case_id}: source animation has no F-curves")
        source_rigs = armatures(source)
        require(len(source_rigs) == 1, f"{case_id}: source rig missing")
        require({bone["name"] for bone in source_rigs[0]["armature"]["bones"]} == {"Root", "Tip"},
                f"{case_id}: incorrect source bones")
        require(any(any(vertex for vertex in mesh["mesh"]["vertex_weights"]) for mesh in meshes(source)),
                f"{case_id}: source vertex weights missing")

        imported = case["files"][0]["snapshot"]
        require(curve_count(imported) > 0, f"{case_id}: imported animation has no F-curves")
        imported_rigs = armatures(imported)
        require(len(imported_rigs) == 1, f"{case_id}: imported rig missing")
        require({bone["name"] for bone in imported_rigs[0]["armature"]["bones"]} == {"Root", "Tip"},
                f"{case_id}: imported bones changed")
        require(any(any(vertex for vertex in mesh["mesh"]["vertex_weights"]) for mesh in meshes(imported)),
                f"{case_id}: imported vertex weights missing")
        character_summary[case_id] = {
            "actions": len(imported["actions"]),
            "fcurves": curve_count(imported),
        }

    source_nla = next(
        obj["animation"] for obj in cases["character_nla"]["source_snapshot"]["objects"]
        if obj["type"] == "ARMATURE"
    )
    require(any(track["name"] == "WaveTrack" and track["strips"] for track in source_nla["nla_tracks"]),
            "NLA source fixture has no WaveTrack strip")

    print(f"OK: {len(cases)} cases, {actual_files} FBX files, {actual_bytes} bytes")
    print("Shape keys: Basis, Smile; coordinates present")
    for case_id, summary in character_summary.items():
        print(f"{case_id}: {summary['actions']} actions, {summary['fcurves']} F-curves")
    print("Hierarchy, triangulation, material deletion, bones and weights: OK")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("baseline", type=Path)
    args = parser.parse_args()
    validate(args.baseline.expanduser().resolve())


if __name__ == "__main__":
    main()
