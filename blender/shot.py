"""Render a manifest shot. Run through town so identities and paths are verified."""

import json
import math
import os
import runpy
import sys
import time
from pathlib import Path

import bpy
from mathutils import Vector

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "third_party/rblx-animates/kit"))
from rbx.core import box, cyl, hexc, mat, sphere, world

job = json.loads(Path(sys.argv[-1]).read_text(encoding="utf-8"))
shot, frames = job["shot"], job["frames"]
dest = Path(job["dest"])
bpy.ops.wm.read_factory_settings(use_empty=True)
scene = bpy.context.scene
scene.render.fps = 30
scene.frame_end = frames
scene.render.engine = job["engine"]
scene.render.resolution_x, scene.render.resolution_y = job["size"]
scene.render.resolution_percentage = 100
scene.render.image_settings.file_format = "PNG"
scene.render.image_settings.color_mode = "RGB"
device = "EEVEE"
if scene.render.engine == "CYCLES":
    device = "CPU"
    scene.cycles.samples = job["samples"]
    import _cycles

    scene.cycles.use_denoising = bool(getattr(_cycles, "with_openimagedenoise", False))
    scene.cycles.max_bounces = 5
    if job["device"] == "optix":
        prefs = bpy.context.preferences.addons["cycles"].preferences
        prefs.compute_device_type = "OPTIX"
        prefs.get_devices()
        for d in prefs.devices:
            d.use = d.type == "OPTIX"
        names = [d.name for d in prefs.devices if d.use]
        if not names:
            raise RuntimeError("No OptiX device. Select --device cpu to render on CPU.")
        scene.cycles.device = "GPU"
        device = "OPTIX " + ", ".join(names)

night = shot["light"] == "night"
world((0.13, 0.19, 0.38) if night else (0.71, 0.84, 1), 0.32 if night else 0.65)


def material(name, color, glow=0):
    rgb = hexc(color)
    return mat(name, rgb, emit=rgb if glow else None, estr=glow)


def area(name, location, aim, power, size, color):
    data = bpy.data.lights.new(name, "AREA")
    data.energy, data.shape, data.size, data.color = power, "DISK", size, color
    obj = bpy.data.objects.new(name, data)
    scene.collection.objects.link(obj)
    obj.location = location
    obj.rotation_euler = (
        (Vector(aim) - obj.location).to_track_quat("-Z", "Y").to_euler()
    )


area("Lantern key", (-5, -7, 9), (0, 0, 3), 1050 if night else 1750, 7, (1, 0.77, 0.55))
area("Sky fill", (5, -4, 6), (0, 0, 3), 460 if night else 770, 6, (0.52, 0.72, 1))
area(
    "Rim",
    (2, 5, 8),
    (0, 0, 2.5),
    1550,
    5,
    (1, 0.54, 0.27) if night else (1, 0.85, 0.63),
)

slate = material("Marine", "#25465c")
trim = material("Ivory", "#f1d9aa")
glass = material("Window light", "#ffd890", 0.8 if night else 0.18)
bricks = [material("Facade " + c, c) for c in ["#b56b59", "#508788", "#cd925e"]]
box("Paving", (80, 60, 0.25), (0, 2, -0.15), material("Paving", "#8d8f88"), 0.02)
for i in range(-3, 4):
    x = i * 5
    y = 5 + abs(i) % 2
    b = bricks[(i + 3) % 3]
    box("Shop", (4.84, 3, 8), (x, y + 1.5, 3.95), b, 0.08)
    box("Cornice", (5.05, 3.25, 0.3), (x, y + 1.5, 8), trim)
    for xx in [-1.4, 1.4]:
        for z in [2, 5.7]:
            box("Window surround", (1.28, 0.18, 1.9), (x + xx, y - 0.08, z), slate)
            box("Pane", (1.06, 0.19, 1.63), (x + xx, y - 0.12, z), glass)
            box("Mullion", (0.08, 0.22, 1.67), (x + xx, y - 0.16, z), trim, 0.01)
    box("Door frame", (1.72, 0.2, 3.4), (x, y - 0.09, 1.69), trim)
    box("Door", (1.46, 0.24, 3.2), (x, y - 0.13, 1.58), slate)
    sphere("Brass knob", 0.10, (x + 0.5, y - 0.30, 1.45), glass)
if shot["set"] == "fair":
    for i in range(-9, 10):
        x = i * 0.95
        z = 6.7 + 0.68 * abs(math.sin(x * 0.30))
        cyl("Festoon cord", 0.035, 0.99, (x, 2.1, z), slate, 12, rot=(0, 90, 0))
        sphere("Fair bulb", 0.12, (x, 2.1, z - 0.13), glass)
    for i in [-1, 1]:
        for j in range(7):
            box(
                "Canvas stripe",
                (0.56, 2.1, 0.15),
                (i * 6 + (j - 3) * 0.54, 2, 3.05),
                bricks[0] if j % 2 else trim,
                rot=(12, 0, 0),
            )
        box("Fair stall", (3.75, 1.15, 1.2), (i * 6, 2, 0.6), bricks[1])
elif shot["set"] == "doorstep":
    box("Threshold", (6.5, 1.8, 0.24), (0, 2.5, 0.1), trim)
    box("Porch", (6, 1, 6.8), (0, 3.5, 3.3), bricks[1])
    box("Front door", (2.6, 0.18, 4.85), (0, 2.95, 2.4), slate)
    box("Door glass", (1.85, 0.2, 1.45), (0, 2.84, 3.66), glass)
    sphere("Door knob", 0.15, (0.89, 2.72, 2), glass)

actors = {}


def actor(role, spec):
    lib = job["assets"][role]
    with bpy.data.libraries.load(lib["path"], link=True) as (src, dst):
        dst.collections = [lib["collection"]]
    src = dst.collections[0]
    parts = {ob: ob.copy() for ob in src.objects}
    for original, ob in parts.items():
        scene.collection.objects.link(ob)
        ob.parent = parts.get(original.parent)
        ob.animation_data_clear()
    rig = {
        original.name.removeprefix(src.name + "_"): ob for original, ob in parts.items()
    }
    root = rig["root"]
    x, y = spec["xy"]
    dx, dy = spec.get("move", [0, 0])
    yaw = math.radians(spec.get("yaw", 0))
    pose = spec.get("pose", "watch")
    for f in sorted({1, frames, *range(1, frames, 5)}):
        t = (f - 1) / max(1, frames - 1)
        step = math.sin((f - 1) * 0.26)
        walk = 1 if pose == "walk" else 0
        beat = min(1, t * 4)
        root.location = (x + dx * t, y + dy * t, abs(step) * 0.10 * walk)
        root.rotation_euler.z = yaw
        root.keyframe_insert(data_path="location", frame=f)
        rig["neck"].rotation_euler = (
            0.06 * math.sin(t * 5) + (0.18 if pose == "look" else 0),
            0,
            0.13 * math.sin(t * 4),
        )
        rig["neck"].keyframe_insert(data_path="rotation_euler", frame=f)
        for side, sign in [("L", 1), ("R", -1)]:
            arm = rig["sh" + side]
            arm.rotation_euler.x = -step * 0.42 * walk * sign
            arm.rotation_euler.y = -sign * 0.07
            if pose in ("reach", "pull", "hold") and side == spec.get("hand", "L"):
                # Extend the arm towards the other actor on this side.
                arm.rotation_euler.y = (
                    -sign * beat * {"reach": 1.05, "pull": 0.68, "hold": 0.38}[pose]
                )
                arm.rotation_euler.x = -0.19
            arm.keyframe_insert(data_path="rotation_euler", frame=f)
            hip = rig["hp" + side]
            hip.rotation_euler.x = step * 0.45 * sign * walk
            hip.keyframe_insert(data_path="rotation_euler", frame=f)
    for side in ("-1", "1"):
        eye = rig["eye" + side]
        original = eye.scale.z
        for blink in range(28, frames, 88):
            for off, fac in [(-2, 1), (0, 0.12), (3, 1)]:
                eye.scale.z = original * fac
                eye.keyframe_insert(data_path="scale", frame=min(frames, blink + off))
    if spec.get("speaks"):
        mouth = rig["mouth"]
        for word in job["words"]:
            for f, scale in [
                (word["first"], 0.27),
                (word["first"] + 1, 0.85),
                (word["last"], 0.27),
            ]:
                mouth.scale.z = scale
                mouth.keyframe_insert(data_path="scale", frame=min(frames, f))
    return rig


for role, spec in shot["actors"].items():
    actors[role] = actor(role, spec)


def wrist(role, side):
    return actors[role]["sh" + side].matrix_world @ Vector((0, -0.43, -1.3))


if shot.get("ribbon"):
    ribbon = shot["ribbon"]
    data = bpy.data.curves.new("Promise silk", "CURVE")
    data.dimensions = "3D"
    data.bevel_depth = 0.083
    data.bevel_resolution = 3
    data.resolution_u = 16
    curve = bpy.data.objects.new("Promise ribbon", data)
    scene.collection.objects.link(curve)
    data.materials.append(material("Vermilion", "#ff374b", 0.85 if night else 0.25))
    spline = data.splines.new("BEZIER")
    spline.bezier_points.add(2)
    for p in spline.bezier_points:
        p.handle_left_type = p.handle_right_type = "AUTO"
    for f in sorted({1, frames, *range(1, frames, 3)}):
        scene.frame_set(f)
        a, b = [wrist(*pair) for pair in ribbon["wrists"]]
        t = (f - 1) / max(frames - 1, 1)
        fall = min(1, max(0, (t - ribbon.get("drop", 2)) * 4))
        for p, co in zip(
            spline.bezier_points, [a, (a + b) / 2 + Vector((0, -0.13, -0.38)), b]
        ):
            co.z = co.z * (1 - fall) + 0.04 * fall
            p.co = co
            p.keyframe_insert(data_path="co", frame=f)

cam = bpy.data.cameras.new("Lens")
camera = bpy.data.objects.new("Camera", cam)
scene.collection.objects.link(camera)
scene.camera = camera
cam.type = "ORTHO"
for f, view in [
    (1, shot["camera"]["start"]),
    (frames, shot["camera"].get("end", shot["camera"]["start"])),
]:
    x, z, span = view
    camera.location = (x + 1.8, -32, z + 8.5)
    camera.rotation_euler = (
        (Vector((x, 0, z)) - camera.location).to_track_quat("-Z", "Y").to_euler()
    )
    cam.ortho_scale = span
    camera.keyframe_insert(data_path="location", frame=f)
    camera.keyframe_insert(data_path="rotation_euler", frame=f)
    cam.keyframe_insert(data_path="ortho_scale", frame=f)
if job.get("director"):
    runpy.run_path(job["director"])["direct"](scene, shot, actors, job)
scene.frame_set(1)
# Editable shot includes the locked library links and animation curves.
bpy.ops.wm.save_as_mainfile(filepath=str(dest / "shot.blend"), compress=True)
began = time.monotonic()
for f in job["render_frames"]:
    output = dest / f"{f:05d}.png"
    scene.frame_set(f)
    scene.render.filepath = str(dest / "working.png")
    bpy.ops.render.render(write_still=True)
    os.replace(scene.render.filepath, output)
(dest / "renderer.json").write_text(
    json.dumps(
        {
            "device": device,
            "blender": bpy.app.version_string,
            "engine": scene.render.engine,
            "seconds_last_batch": time.monotonic() - began,
        }
    )
)
