"""Validate ACT OBJ or glTF/GLB baselines without requiring Blender.

Usage:
    python tests/validate_obj_gltf_baseline.py tests/baselines/obj/2027.1
    python tests/validate_obj_gltf_baseline.py tests/baselines/gltf/2027.1
"""

import argparse
import json
from pathlib import Path

from validate_fbx_baseline import armatures, curve_count, meshes, require, sha256


def validate_integrity(root):
    manifest = json.loads((root / "manifest.json").read_text(encoding="utf-8"))
    require(manifest["format_version"] == 1, "Unsupported baseline format")
    require(manifest["status"] == "ok", "Baseline contains failed cases")
    require(manifest["case_count"] == len(manifest["cases"]), "Incorrect case count")

    cases = {}
    actual_files = 0
    auxiliary_files = 0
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
            for auxiliary in item.get("auxiliary_files", []):
                auxiliary_path = root / case_id / auxiliary["path"]
                require(auxiliary_path.is_file(), f"Missing {auxiliary_path}")
                require(auxiliary_path.stat().st_size == auxiliary["size"] > 0,
                        f"Incorrect size: {auxiliary_path}")
                require(sha256(auxiliary_path) == auxiliary["sha256"],
                        f"Incorrect SHA-256: {auxiliary_path}")
                require(auxiliary_path.read_text(encoding="utf-8") == auxiliary["text"],
                        f"Incorrect recorded text: {auxiliary_path}")
                auxiliary_files += 1
                actual_bytes += auxiliary["size"]

    require(actual_files == manifest["file_count"], "Incorrect total file count")
    require(auxiliary_files == manifest.get("auxiliary_file_count", 0),
            "Incorrect auxiliary file count")
    require(len(cases) == manifest["case_count"], "Duplicate case IDs")
    return manifest, cases, actual_files, auxiliary_files, actual_bytes


def validate_obj(root, cases):
    for case_id, case in cases.items():
        for item in case["files"]:
            require(len(item.get("auxiliary_files", [])) == 1,
                    f"OBJ {case_id}/{item['path']}: MTL sidecar missing")
            require(not armatures(item["snapshot"]), f"OBJ {case_id}: unexpected armature")

    triangulated = meshes(cases["modifiers_triangulated"]["files"][0]["snapshot"])
    require(triangulated and all(
        len(polygon["vertices"]) == 3 for mesh in triangulated for polygon in mesh["mesh"]["polygons"]
    ), "Triangulated OBJ contains non-triangle polygons")

    no_materials = meshes(cases["modifiers_delete_materials"]["files"][0]["snapshot"])
    require(no_materials and all(not any(mesh["mesh"]["materials"]) for mesh in no_materials),
            "OBJ Delete Materials export retained materials")

    shape_snapshot = cases["shape_keys_geometry"]["files"][0]["snapshot"]
    shape_meshes = meshes(shape_snapshot)
    require(len(shape_meshes) == 1, "OBJ shape-key geometry export did not produce one mesh")
    require(shape_meshes[0]["mesh"]["shape_keys"] is None,
            "OBJ unexpectedly contains shape keys")

    custom_obj = root / "custom_groups_disabled" / "Body.obj"
    lines = custom_obj.read_text(encoding="utf-8").splitlines()
    smoothing_lines = [line for line in lines if line.startswith("s ")]
    require(all(line == "s 0" for line in smoothing_lines),
            "OBJ contains enabled smooth groups despite disabled option")
    require("g Body_BodyMaterial" not in lines and "g Body_AccentMaterial" not in lines,
            "OBJ material groups were not disabled")
    print("OBJ: MTL sidecars, triangles, disabled groups, materials and morph limitation: OK")


def validate_gltf(cases):
    require(len(meshes(cases["all_default"]["files"][0]["snapshot"])) == 2,
            "Default GLB expected two meshes")
    require(len(meshes(cases["all_combined_named"]["files"][0]["snapshot"])) == 1,
            "Combined GLB did not produce one mesh")

    hierarchy = cases["parent_hierarchy"]["files"][0]["snapshot"]["objects"]
    parents = {obj["name"]: obj["parent"] for obj in hierarchy}
    require(parents.get("Pivot") == "AssetRoot", "GLB lost AssetRoot -> Pivot")
    require(parents.get("Body") == "Pivot", "GLB lost Pivot -> Body")
    require(parents.get("Detail") == "Body", "GLB lost Body -> Detail")

    shape_meshes = meshes(cases["shape_keys"]["files"][0]["snapshot"])
    require(len(shape_meshes) == 1, "GLB shape-key export did not produce one mesh")
    keys = shape_meshes[0]["mesh"]["shape_keys"]
    require(keys and [key["name"] for key in keys["keys"]] == ["Basis", "Smile"],
            "GLB shape keys were not preserved")
    require(all(key["coordinates"] for key in keys["keys"]), "GLB shape-key coordinates are empty")

    for case_id in ("character_single_action", "character_nla"):
        imported = cases[case_id]["files"][0]["snapshot"]
        require(curve_count(imported) > 0, f"GLB {case_id}: imported animation has no F-curves")
        rigs = armatures(imported)
        require(len(rigs) == 1, f"GLB {case_id}: imported rig missing")
        require({bone["name"] for bone in rigs[0]["armature"]["bones"]} == {"Root", "Tip"},
                f"GLB {case_id}: imported bones changed")
        require(any(any(vertex for vertex in mesh["mesh"]["vertex_weights"]) for mesh in meshes(imported)),
                f"GLB {case_id}: imported vertex weights missing")
        print(f"GLB {case_id}: {len(imported['actions'])} actions, {curve_count(imported)} F-curves")
    print("GLB: hierarchy, shape keys, rigs, weights and animation: OK")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("baseline", type=Path)
    args = parser.parse_args()
    root = args.baseline.expanduser().resolve()
    manifest, cases, files, auxiliary, total_bytes = validate_integrity(root)
    if manifest["export_format"] == "OBJ":
        validate_obj(root, cases)
    else:
        validate_gltf(cases)
    print(
        f"OK: {manifest['export_format']}, {len(cases)} cases, {files} primary files, "
        f"{auxiliary} auxiliary files, {total_bytes} bytes"
    )


if __name__ == "__main__":
    main()
