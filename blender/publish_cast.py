"""Author a new immutable cast version with Blender's --python switch."""

import hashlib
import json
import re
import sys
from pathlib import Path

import bpy

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "third_party/rblx-animates/kit"))
from rbx.chars import Char
from rbx.core import collection, hexc, mat, sphere

cast = {
    "milo": ("#ae7155", "#257482", "#243949", "messy", "#372929", 1.0),
    "june": ("#bd8061", "#f2af52", "#44716c", "bob", "#463239", 0.76),
    "bea": ("#865844", "#9d5370", "#343349", "cap", "#ebaf63", 1.06),
}
version = sys.argv[sys.argv.index("--") + 1]
if not re.fullmatch(r"v[1-9]\d*", version):
    raise ValueError("Use v1, v2, ...")
registry = ROOT / "assets/registry.json"
entries = json.loads(registry.read_text()) if registry.exists() else {}
for name, (skin, shirt, pants, hair, hair_color, scale) in cast.items():
    slot = f"{name}@{version}"
    path = ROOT / f"assets/cast/{name}-{version}.blend"
    if slot in entries or path.exists():
        raise ValueError(f"{slot} already published")
    coll = collection(name)
    actor = Char(
        name,
        skin,
        shirt,
        pants,
        hair,
        hair_color,
        face=None,
        vneck="#e8ddc3",
        scale=scale,
        coll=coll,
    )
    ink = mat(name + "_ink", hexc("#33252c"))
    ivory = mat(name + "_ivory", hexc("#fff7df"))
    for side in [-1, 1]:
        x = side * 0.215
        eye = sphere(
            f"{name}_eye{side}",
            0.105,
            (x, -0.574, 0.075),
            ink,
            (0.78, 0.57, 1.10),
            parent=actor.head,
            coll=coll,
        )
        sphere(
            f"{name}_spark{side}",
            0.027,
            (-0.022, -0.096, 0.038),
            ivory,
            parent=eye,
            coll=coll,
        )
        sphere(
            f"{name}_brow{side}",
            0.11,
            (x, -0.561, 0.245),
            ink,
            (1, 0.46, 0.27),
            parent=actor.head,
            coll=coll,
            rot=(0, side * 8, 0),
        )
    sphere(
        name + "_mouth",
        0.115,
        (0, -0.612, -0.19),
        ink,
        (1, 0.35, 0.27),
        parent=actor.head,
        coll=coll,
    )
    bpy.data.libraries.write(str(path), {coll}, fake_user=True, compress=True)
    entries[slot] = {
        "file": path.relative_to(ROOT).as_posix(),
        "collection": name,
        "sha256": hashlib.sha256(path.read_bytes()).hexdigest(),
    }
registry.write_text(json.dumps(entries, indent=2) + "\n")
