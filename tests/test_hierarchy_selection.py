"""Regression tests for context-independent recursive hierarchy selection."""

from pathlib import Path
import sys

import bpy

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from act.import_export.steps import select_children_recursive


def check(condition, message):
    if not condition:
        raise AssertionError(message)
    print("PASS " + message, flush=True)


def make_object(name, parent=None):
    obj = bpy.data.objects.new(name, None)
    bpy.context.scene.collection.objects.link(obj)
    obj.parent = parent
    return obj


bpy.ops.wm.read_factory_settings(use_empty=True)
root = make_object("Root")
child = make_object("Child", root)
grandchild = make_object("Grandchild", child)
unrelated = make_object("Unrelated")

bpy.ops.object.select_all(action="DESELECT")
root.select_set(True)
unrelated.select_set(True)
bpy.context.view_layer.objects.active = root
select_children_recursive(root)
check(set(bpy.context.selected_objects) == {root, child, grandchild, unrelated},
      "Extended selection adds every descendant without removing existing selections")

select_children_recursive(root, extend=False)
check(set(bpy.context.selected_objects) == {child, grandchild},
      "Non-extended selection contains only the recursive descendants")
check(bpy.context.view_layer.objects.active == root,
      "Hierarchy selection keeps the active object unchanged")

print(f"RESULT: hierarchy selection tests passed in {bpy.app.version_string}", flush=True)
