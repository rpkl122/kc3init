"""Rebase each editable shot's library links inside the portable source tree."""

import json
import sys
from pathlib import Path

import bpy

job = json.loads(Path(sys.argv[-1]).read_text(encoding="utf-8"))
for shot in job["shots"]:
    bpy.ops.wm.open_mainfile(filepath=shot["source"])
    for lib in bpy.data.libraries:
        original = str(Path(bpy.path.abspath(lib.filepath)).resolve())
        if original not in job["libraries"]:
            raise ValueError(f"Missing registered library for {original}")
        lib.filepath = "//../" + job["libraries"][original]
    bpy.ops.wm.save_as_mainfile(
        filepath=shot["dest"], relative_remap=False, compress=True
    )
