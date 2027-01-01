"""Built-in export pipeline presets.

Only the default preset is used by the current UI. Keeping preset resolution in
this module allows custom presets to reuse the same step registry later.
"""

from .pipeline import ExportPreset


PREPARE_OBJECTS_STEP = "prepare_objects"
MODE_STEPS = {
	"ALL": "export_all",
	"PARENT": "export_parent",
	"INDIVIDUAL": "export_parent",
	"COLLECTION": "export_collection",
}


def default_preset(settings):
	"""Map legacy settings to the equivalent modular pipeline plan."""
	try:
		mode_step = MODE_STEPS[settings.export_mode]
	except KeyError as exc:
		raise ValueError(f"Unsupported export mode: {settings.export_mode}") from exc

	preset_id = ".".join((
		"default",
		settings.export_format.lower(),
		settings.export_target_engine.lower(),
		settings.export_mode.lower(),
	))
	label = (
		f"Default / {settings.export_format} / {settings.export_target_engine} / "
		f"{settings.export_mode}"
	)
	prepare_steps = (PREPARE_OBJECTS_STEP,)
	if settings.export_mode == "PARENT":
		prepare_steps = ("expand_parent_selection",) + prepare_steps
	return ExportPreset(
		preset_id=preset_id,
		label=label,
		steps=prepare_steps + (mode_step,),
	)
