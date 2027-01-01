"""Generate and compare ACT OBJ and glTF/GLB regression baselines.

Examples:
    blender --background --factory-startup --python-exit-code 1 \
        --python tests/obj_gltf_baseline.py -- --format OBJ \
        --output tests/baselines/obj/2027.1

    blender --background --factory-startup --python-exit-code 1 \
        --python tests/obj_gltf_baseline.py -- --format GLTF \
        --output tests/baselines/gltf/2027.1

Use --compare with an existing baseline to compare semantic re-import snapshots.
The fixtures and snapshot implementation are shared with the FBX baseline.
"""

import argparse
import json
from pathlib import Path
import shutil
import sys
from datetime import datetime, timezone

import bpy

TESTS_DIR = Path(__file__).resolve().parent
if str(TESTS_DIR) not in sys.path:
    sys.path.insert(0, str(TESTS_DIR))

import fbx_baseline as base


STATIC_ALL = {"export_mode": "ALL"}

OBJ_CASES = [
    ("all_unity_default", "static", STATIC_ALL),
    ("all_unreal_default", "static", {
        "export_mode": "ALL", "export_target_engine": "UNREAL",
    }),
    ("all_unity_pre_rotated", "static", {
        "export_mode": "ALL", "export_target_engine": "UNITY_PRE_ROTATED",
    }),
    ("all_combined_named", "static", {
        "export_mode": "ALL", "export_combine_meshes": True,
        "set_custom_fbx_name": True, "custom_fbx_name": "Combined Asset",
    }),
    ("individual_unity", "static", {"export_mode": "INDIVIDUAL"}),
    ("individual_unreal_no_transforms", "static", {
        "export_mode": "INDIVIDUAL", "export_target_engine": "UNREAL",
        "apply_rot": False, "apply_scale": False, "apply_loc": False,
    }),
    ("parent_hierarchy_unity", "hierarchy", {"export_mode": "PARENT"}),
    ("parent_hierarchy_unreal_keep_location", "hierarchy", {
        "export_mode": "PARENT", "export_target_engine": "UNREAL", "apply_loc": False,
    }),
    ("collection_separate", "collections", {"export_mode": "COLLECTION"}),
    ("collection_combined", "collections", {
        "export_mode": "COLLECTION", "export_combine_meshes": True,
    }),
    ("collection_instance_offset", "collections", {
        "export_mode": "COLLECTION", "use_collection_instance_offset": True,
    }),
    ("collection_combined_offset", "collections", {
        "export_mode": "COLLECTION", "export_combine_meshes": True,
        "use_collection_instance_offset": True,
    }),
    ("custom_scale_axes", "static", {
        "export_mode": "ALL", "export_custom_options": True,
        "use_custom_export_scale": True, "custom_export_scale_value": 2.0,
        "use_custom_export_axes": True,
        "custom_export_forward_axis": "X", "custom_export_up_axis": "Z",
    }),
    ("custom_groups_disabled", "modifiers", {
        "export_mode": "ALL", "export_custom_options": True,
        "obj_export_smooth_groups": False, "obj_separate_by_materials": False,
    }),
    ("modifiers_triangulated", "modifiers", {
        "export_mode": "ALL", "triangulate_before_export": True,
    }),
    ("modifiers_delete_materials", "modifiers", {
        "export_mode": "ALL", "delete_mats_before_export": True,
    }),
    ("shape_keys_geometry", "shape_keys", STATIC_ALL),
]

GLTF_CASES = [
    ("all_default", "static", STATIC_ALL),
    ("all_unreal_target", "static", {
        "export_mode": "ALL", "export_target_engine": "UNREAL",
    }),
    ("all_combined_named", "static", {
        "export_mode": "ALL", "export_combine_meshes": True,
        "set_custom_fbx_name": True, "custom_fbx_name": "Combined Asset",
    }),
    ("individual", "static", {"export_mode": "INDIVIDUAL"}),
    ("individual_no_transforms", "static", {
        "export_mode": "INDIVIDUAL",
        "apply_rot": False, "apply_scale": False, "apply_loc": False,
    }),
    ("parent_hierarchy", "hierarchy", {"export_mode": "PARENT"}),
    ("parent_hierarchy_keep_location", "hierarchy", {
        "export_mode": "PARENT", "apply_loc": False,
    }),
    ("parent_hierarchy_combined", "hierarchy", {
        "export_mode": "PARENT", "export_combine_meshes": True,
    }),
    ("collection_separate", "collections", {"export_mode": "COLLECTION"}),
    ("collection_combined", "collections", {
        "export_mode": "COLLECTION", "export_combine_meshes": True,
    }),
    ("collection_instance_offset", "collections", {
        "export_mode": "COLLECTION", "use_collection_instance_offset": True,
    }),
    ("collection_combined_offset", "collections", {
        "export_mode": "COLLECTION", "export_combine_meshes": True,
        "use_collection_instance_offset": True,
    }),
    ("custom_scale_axes", "static", {
        "export_mode": "ALL", "export_custom_options": True,
        "use_custom_export_scale": True, "custom_export_scale_value": 2.0,
        "use_custom_export_axes": True,
        "custom_export_forward_axis": "X", "custom_export_up_axis": "Z",
    }),
    ("custom_options", "static", {
        "export_mode": "ALL", "export_custom_options": True,
        "export_tangent_space": True, "gltf_export_attributes": True,
        "export_custom_props": False, "export_only_deform_bones": True,
    }),
    ("modifiers_triangulated", "modifiers", {
        "export_mode": "ALL", "triangulate_before_export": True,
    }),
    ("modifiers_delete_materials", "modifiers", {
        "export_mode": "ALL", "delete_mats_before_export": True,
    }),
    ("shape_keys", "shape_keys", STATIC_ALL),
    ("character_single_action", "character", STATIC_ALL),
    ("character_nla", "character_nla", STATIC_ALL),
]

CASES = {"OBJ": OBJ_CASES, "GLTF": GLTF_CASES}


def format_defaults(export_format):
    if export_format == "OBJ":
        return {
            "export_format": "OBJ",
            "obj_separate_by_materials": True,
            "obj_export_smooth_groups": True,
        }
    return {
        "export_format": "GLTF",
        "gltf_export_image_format": "AUTO",
        "gltf_export_attributes": False,
    }


def parse_args():
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--format", required=True, choices=sorted(CASES))
    parser.add_argument("--output", required=True, type=Path)
    parser.add_argument("--compare", type=Path)
    parser.add_argument("--overwrite", action="store_true")
    return parser.parse_args(argv)


def main():
    args = parse_args()
    output = args.output.expanduser().resolve()
    reference = args.compare.expanduser().resolve() if args.compare else None
    if output.exists() and any(output.iterdir()):
        if not args.overwrite:
            raise FileExistsError(f"Refusing to overwrite non-empty baseline: {output}")
        shutil.rmtree(output)
    output.mkdir(parents=True, exist_ok=True)

    defaults = format_defaults(args.format)
    cases = []
    for case_id, fixture, overrides in CASES[args.format]:
        settings = dict(defaults)
        settings.update(overrides)
        cases.append(base.run_case(case_id, fixture, settings, output))

    manifest = {
        "format_version": 1,
        "reference_version": base.REFERENCE_VERSION,
        "export_format": args.format,
        "created_utc": datetime.now(timezone.utc).isoformat(),
        "blender": {
            "version": bpy.app.version_string,
            "build_hash": bpy.app.build_hash.decode("ascii")
            if isinstance(bpy.app.build_hash, bytes) else bpy.app.build_hash,
            "platform": base.platform.platform(),
        },
        "source": base.source_metadata(),
        "comparison": "case.json semantic snapshots; export hashes and sizes are informational only",
        "case_count": len(cases),
        "file_count": sum(len(case["files"]) for case in cases),
        "auxiliary_file_count": sum(
            len(item.get("auxiliary_files", [])) for case in cases for item in case["files"]
        ),
        "status": "ok" if all(case["status"] == "ok" for case in cases) else "error",
        "cases": [{
            "case_id": case["case_id"],
            "path": case["case_id"] + "/case.json",
            "status": case["status"],
            "file_count": len(case["files"]),
        } for case in cases],
    }
    (output / "manifest.json").write_text(
        json.dumps(manifest, indent=2, sort_keys=True, ensure_ascii=False) + "\n",
        encoding="utf-8",
    )
    print(
        f"BASELINE {manifest['status']}: {args.format}, {manifest['case_count']} cases, "
        f"{manifest['file_count']} files at {output}",
        flush=True,
    )
    if reference:
        base.compare_baselines(output, reference)
    if manifest["status"] != "ok":
        raise RuntimeError("One or more baseline cases failed; inspect case.json tracebacks")


if __name__ == "__main__":
    main()
