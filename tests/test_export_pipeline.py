"""Unit tests for ACT's export settings, presets and pipeline registry."""

import os
import sys

import bpy

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)

from act.import_export import utils as export_utils
from act.import_export.pipeline import (
    ExportContext,
    ExportPipeline,
    ExportPreset,
    ExportRequest,
    ExportSettings,
    ExportStep,
)
from act.import_export.presets import default_preset
from act.import_export.steps import STEP_REGISTRY, create_pipeline


def check(condition, message):
    if not condition:
        raise AssertionError(message)
    print(f"PASS {message}", flush=True)


bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.ops.preferences.addon_enable(module="act")
act = bpy.context.scene.act
act.export_mode = "ALL"
settings = ExportSettings.from_act(act)
act.export_mode = "COLLECTION"
check(settings.export_mode == "ALL", "ExportSettings is an immutable snapshot")
check(settings.as_dict()["export_mode"] == "ALL", "ExportSettings is serializable")

act.export_format = "FBX"
act.export_target_engine = "UNITY"
settings = ExportSettings.from_act(act)
act.export_target_engine = "UNREAL"
format_calls = []
original_export_fbx = export_utils.export_fbx


def capture_fbx(path, name, settings=None):
    format_calls.append((path, name, settings))
    return {"FINISHED"}


export_utils.export_fbx = capture_fbx
try:
    export_utils.export_model("", "Preset", settings)
    export_utils.export_model("", "Legacy")
finally:
    export_utils.export_fbx = original_export_fbx
check(format_calls[0][2] is settings, "Pipeline settings reach the format exporter")
check(format_calls[0][2].export_target_engine == "UNITY",
      "Exporter uses preset values instead of mutated scene settings")
check(format_calls[1][2].export_target_engine == "UNREAL",
      "Legacy direct export falls back to current scene settings")

expected_modes = {
    "ALL": "export_all",
    "PARENT": "export_parent",
    "INDIVIDUAL": "export_parent",
    "COLLECTION": "export_collection",
}
for mode, step_id in expected_modes.items():
    act.export_mode = mode
    preset = default_preset(ExportSettings.from_act(act))
    expected_steps = ("prepare_objects", step_id)
    if mode == "PARENT":
        expected_steps = ("expand_parent_selection",) + expected_steps
    check(preset.steps == expected_steps, f"Default {mode} preset")
    pipeline = create_pipeline(preset)
    check(tuple(step.step_id for step in pipeline.steps) == preset.steps,
          f"Registry creates {mode} pipeline")

unknown = ExportPreset("unknown", "Unknown", ("missing_step",))
try:
    create_pipeline(unknown)
except ValueError as err:
    check("missing_step" in str(err), "Unknown steps fail explicitly")
else:
    raise AssertionError("Unknown pipeline step was accepted")


class RecordingStep(ExportStep):
    def __init__(self, step_id):
        self.step_id = step_id

    def execute(self, context):
        context.selected_objects.append(self.step_id)


request = ExportRequest(settings, "", None, (), "Asset")
context = ExportContext(None, request)
custom = ExportPreset("custom", "Custom", ("first", "second"))
ExportPipeline(custom, [RecordingStep("first"), RecordingStep("second")]).run(context)
check(context.executed_steps == ["first", "second"], "Pipeline executes steps in preset order")
check(context.selected_objects == ["first", "second"], "Steps share mutable run context")
print("RESULT: export pipeline tests passed", flush=True)
