"""Core data structures for ACT's configurable export pipeline.

The current UI still supplies a default preset. These objects deliberately do
not depend on Blender PropertyGroups, so a future preset can be loaded from
JSON and executed through the same pipeline.
"""

from dataclasses import asdict, dataclass, field


@dataclass(frozen=True)
class ExportSettings:
	export_mode: str
	export_format: str
	export_target_engine: str
	apply_rot: bool
	apply_rot_rotated: bool
	apply_scale: bool
	apply_loc: bool
	use_collection_instance_offset: bool
	export_full_hierarchy: bool
	export_combine_meshes: bool
	set_custom_fbx_name: bool
	custom_fbx_name: str
	delete_mats_before_export: bool
	triangulate_before_export: bool
	export_custom_options: bool
	export_loose_edges: bool
	export_tangent_space: bool
	export_smoothing: str
	export_custom_props: bool
	export_all_actions: bool
	export_nla_strips: bool
	export_force_start_end_keying: bool
	export_only_deform_bones: bool
	export_add_leaf_bones: bool
	export_vc_color_space: str
	use_custom_export_scale: bool
	custom_export_scale_value: float
	use_custom_export_axes: bool
	custom_export_forward_axis: str
	custom_export_up_axis: str
	obj_separate_by_materials: bool
	obj_export_smooth_groups: bool
	gltf_export_image_format: str
	gltf_export_attributes: bool

	@classmethod
	def from_act(cls, act):
		"""Take an immutable snapshot of all export-related addon settings."""
		field_names = cls.__dataclass_fields__
		return cls(**{name: getattr(act, name) for name in field_names})

	def as_dict(self):
		"""Return a serializable representation for a future preset store."""
		return asdict(self)


@dataclass(frozen=True)
class ExportPreset:
	"""An ordered pipeline plan; step implementations live in the registry."""

	preset_id: str
	label: str
	steps: tuple


@dataclass(frozen=True)
class ExportRequest:
	settings: ExportSettings
	path: str
	start_active_obj: object
	selected_objects: tuple
	active_name: str


@dataclass
class ExportContext:
	"""Mutable scene state shared by steps during one export run."""

	blender_context: object
	request: ExportRequest
	selected_objects: list = field(init=False)
	incorrect_names: list = field(default_factory=list)
	executed_steps: list = field(default_factory=list)

	def __post_init__(self):
		self.selected_objects = list(self.request.selected_objects)

	@property
	def settings(self):
		return self.request.settings


class ExportStep:
	"""Base class for named, registrable pipeline steps."""

	step_id = ""
	label = ""

	def execute(self, context):
		raise NotImplementedError


class ExportPipeline:
	def __init__(self, preset, steps):
		self.preset = preset
		self.steps = tuple(steps)

	def run(self, context):
		for step in self.steps:
			step.execute(context)
			context.executed_steps.append(step.step_id)
		return context
