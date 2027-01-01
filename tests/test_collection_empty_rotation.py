"""Regression test for issue #24: collection export without Empty selection.

The reported setup disables Empty selectability in Blender, so only child
meshes are selected. Exported world-space geometry must not depend on whether
the parent Empty itself is included in the selection.
"""

import math
from pathlib import Path
import shutil
import sys
import tempfile

import bpy
from mathutils import Vector

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "tests"))

import fbx_baseline as baseline


OUT = Path(tempfile.mkdtemp(prefix="act_issue24_", dir=str(ROOT)))


def make_fixture(include_empty):
    collection = bpy.data.collections.new("ColA")
    bpy.context.scene.collection.children.link(collection)
    root = bpy.data.objects.new("AssetRoot", None)
    collection.objects.link(root)
    root.location = (2.0, -1.0, 0.5)
    root.rotation_euler = tuple(math.radians(value) for value in (15, 25, 35))

    body = baseline.make_mesh("Body", collection, location=(0.5, 0.25, 1.0))
    detail = baseline.make_mesh(
        "Detail", collection, location=(-0.5, 0.75, 1.5),
        rotation=(0.1, -0.2, 0.3), scale=(0.75, 1.25, 0.5),
    )
    body.parent = root
    detail.parent = root
    objects = [root, body, detail] if include_empty else [body, detail]
    baseline.select_objects(objects, body)
    return objects


def world_geometry(snapshot):
    points = []
    for obj in snapshot["objects"]:
        if obj["type"] != "MESH":
            continue
        matrix = obj["matrix_world"]
        for coordinate in obj["mesh"]["vertices"]:
            vector = Vector(coordinate)
            transformed = Vector(tuple(
                sum(matrix[row][column] * (vector[column] if column < 3 else 1.0)
                    for column in range(4))
                for row in range(3)
            ))
            points.append(tuple(round(value, 5) for value in transformed))
    return sorted(points)


def geometry_difference(first, second):
    if len(first) != len(second):
        return float("inf")
    return max(
        (abs(a - b) for point_a, point_b in zip(first, second) for a, b in zip(point_a, point_b)),
        default=0.0,
    )


def export_case(target, combine, include_empty):
    case_id = f"{target}_{combine}_{include_empty}"
    case_dir = OUT / case_id
    case_dir.mkdir(parents=True)
    baseline.reset_scene(enable_addon=True)
    make_fixture(include_empty)
    settings = baseline.case_settings({
        "export_mode": "COLLECTION",
        "export_target_engine": target,
        "export_combine_meshes": combine,
    })
    baseline.apply_settings(settings, case_dir)
    result = bpy.ops.object.act_export()
    if "FINISHED" not in result:
        raise RuntimeError(f"Export failed: {case_id}: {result}")
    path = case_dir / "ColA.fbx"
    snapshot = baseline.import_snapshot(path)
    return world_geometry(snapshot), snapshot


FAILURES = []
try:
    for target in ("UNITY", "UNITY_PRE_ROTATED", "UNREAL"):
        for combine in (False, True):
            without_empty, snapshot = export_case(target, combine, False)
            with_empty, _ = export_case(target, combine, True)
            difference = geometry_difference(without_empty, with_empty)
            label = f"{target}, combine={combine}"
            if difference > 1e-4:
                FAILURES.append(f"{label}: world geometry differs by {difference}")
                print(f"FAIL {label}: {difference}", flush=True)
                for obj in snapshot["objects"]:
                    print(obj["name"], obj["parent"], obj["matrix_world"], flush=True)
            else:
                print(f"PASS {label}: max delta {difference}", flush=True)
finally:
    shutil.rmtree(OUT, ignore_errors=True)

if FAILURES:
    raise AssertionError("\n".join(FAILURES))
print("RESULT: collection export is independent of Empty selection", flush=True)
