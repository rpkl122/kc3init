"""Render a neutral-light front, three-quarter and side view of one locked collection."""

import json
import math
import sys
from pathlib import Path

import bpy
from mathutils import Vector

job = json.loads(Path(sys.argv[-1]).read_text())
bpy.ops.wm.read_factory_settings(use_empty=True)
scene = bpy.context.scene
with bpy.data.libraries.load(job["library"], link=True) as (src, dst):
    dst.collections = [job["collection"]]
instance = bpy.data.objects.new("Locked master", None)
instance.instance_type = "COLLECTION"
instance.instance_collection = dst.collections[0]
scene.collection.objects.link(instance)
scene.world = bpy.data.worlds.new("Neutral grey")
scene.world.use_nodes = True
bg = scene.world.node_tree.nodes.get("Background")
bg.inputs[0].default_value = (0.24, 0.24, 0.24, 1)
bg.inputs[1].default_value = 0.75
for loc, energy, size in [((-4, -6, 8), 1150, 5), ((3, 1, 7), 850, 4)]:
    light = bpy.data.lights.new("Softbox", "AREA")
    light.energy, light.size = energy, size
    obj = bpy.data.objects.new("Softbox", light)
    scene.collection.objects.link(obj)
    obj.location = loc
    obj.rotation_euler = (
        (Vector((0, 0, 3)) - obj.location).to_track_quat("-Z", "Y").to_euler()
    )
camera = bpy.data.cameras.new("Turntable lens")
camera.type = "ORTHO"
camera.ortho_scale = 6.4
obj = bpy.data.objects.new("Turntable camera", camera)
scene.collection.objects.link(obj)
obj.location = (0, -13, 3.15)
obj.rotation_euler = (
    (Vector((0, 0, 2.78)) - obj.location).to_track_quat("-Z", "Y").to_euler()
)
scene.camera = obj
scene.render.engine = "CYCLES"
scene.cycles.samples = 24
scene.cycles.use_denoising = False
(
    scene.render.resolution_x,
    scene.render.resolution_y,
    scene.render.resolution_percentage,
) = 220, 330, 100
for idx, yaw in enumerate((0, 35, 90)):
    instance.rotation_euler.z = math.radians(yaw)
    scene.render.filepath = str(Path(job["dest"]) / f"{idx}.png")
    bpy.ops.render.render(write_still=True)
