"""Compatibility tests for checker geometry operators (issue #58).

Run with Blender, for example:
	blender --background --factory-startup --python-exit-code 1 \
		--python tests/test_geometry_compatibility.py
"""

import os
import sys

import bmesh
import bpy

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if ROOT not in sys.path:
	sys.path.insert(0, ROOT)

FAILURES = []
PASSED = 0
TOTAL = 0


def check(case, condition, detail=""):
	global PASSED, TOTAL
	TOTAL += 1
	if condition:
		PASSED += 1
		print(f"PASS {case}", flush=True)
	else:
		FAILURES.append(f"{case}: {detail}")
		print(f"FAIL {case}: {detail}", flush=True)


def prepare_grid():
	bpy.ops.wm.read_factory_settings(use_empty=True)
	bpy.ops.preferences.addon_enable(module="act")
	bpy.ops.mesh.primitive_grid_add(x_subdivisions=5, y_subdivisions=5, size=2)
	obj = bpy.context.active_object
	obj.name = "CheckerGrid"
	bpy.context.scene.tool_settings.mesh_select_mode = (False, True, False)

	bm = bmesh.new()
	bm.from_mesh(obj.data)
	bm.edges.ensure_lookup_table()
	edge = next(edge for edge in bm.edges if not edge.is_boundary and len(edge.link_faces) == 2)
	for candidate in bm.edges:
		candidate.select = candidate == edge
	bm.to_mesh(obj.data)
	bm.free()
	obj.data.update()
	return obj, (len(obj.data.vertices), len(obj.data.edges), len(obj.data.polygons))


def run_case(label, operator):
	obj = None
	try:
		obj, before = prepare_grid()
		result = operator()
		if bpy.context.object.mode != "OBJECT":
			bpy.ops.object.mode_set(mode="OBJECT")
		after = (len(obj.data.vertices), len(obj.data.edges), len(obj.data.polygons))
		check(label + " finishes", result == {"FINISHED"}, repr(result))
		check(label + " changes grid topology", after != before, f"before={before}, after={after}")
	except Exception as err:
		check(label, False, f"{type(err).__name__}: {err}")


run_case("Dissolve Checker Loops", bpy.ops.object.act_dissolve_checker_loops)
run_case("Collapse Checker Edges", bpy.ops.object.act_collapse_checker_edges)

print(f"RESULT: {PASSED}/{TOTAL} checks passed in Blender {bpy.app.version_string}", flush=True)
if FAILURES:
	raise AssertionError("Failed checks:\n" + "\n".join(FAILURES))
