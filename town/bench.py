"""Render one delivery-sized frame of each difficult shot with a measured device."""

import json
import shutil
import subprocess
import time

from .common import OUT, ROOT, executable, read, save
from .episode import load_episode
from .film import PROFILES, timeline


def gpu_memory():
    if not shutil.which("nvidia-smi"):
        return None
    result = subprocess.run(
        ["nvidia-smi", "--query-gpu=memory.used", "--format=csv,noheader,nounits"],
        check=False,
        capture_output=True,
        text=True,
    )
    if result.returncode:
        return None
    return max(
        (int(s.strip()) for s in result.stdout.splitlines() if s.strip().isdigit()),
        default=None,
    )


def benchmark(arg, ids, engines, device):
    path, ep, assets, lock = load_episode(arg)
    seq = timeline(path, ep, lock)
    selection = set(
        ids or [ep["shots"][i]["id"] for i in sorted({0, len(seq) // 2, len(seq) - 1})]
    )
    unknown = selection - {s[0]["id"] for s in seq}
    if unknown:
        raise ValueError(f"Unknown benchmark shots: {unknown}")
    report = []
    stamp = time.strftime("%Y%m%d-%H%M%S")
    out = OUT / ep["id"] / "benchmark" / stamp
    for shot, wav, words, frames in seq:
        if shot["id"] not in selection:
            continue
        for engine in engines:
            dest = out / shot["id"] / engine
            dest.mkdir(parents=True, exist_ok=False)
            frame = max(1, frames // 2)
            width, height, samples = PROFILES["final"]
            director = path.parent / "director.py"
            save(
                dest / "job.json",
                {
                    "dest": str(dest),
                    "shot": shot,
                    "assets": {r: assets[r] for r in shot["actors"]},
                    "frames": frames,
                    "render_frames": [frame],
                    "words": [
                        {
                            "first": 1 + w["start"] // 800,
                            "last": max(1, (w["end"] + 799) // 800),
                        }
                        for w in words
                    ],
                    "engine": "CYCLES" if engine == "cycles" else "BLENDER_EEVEE_NEXT",
                    "device": device,
                    "size": [width, height],
                    "samples": samples,
                    "director": str(director) if director.exists() else None,
                },
            )
            start = time.monotonic()
            peak = gpu_memory()
            with (dest / "blender.log").open("w") as log:
                proc = subprocess.Popen(
                    [
                        executable("blender"),
                        "-b",
                        "-t",
                        "4",
                        "--factory-startup",
                        "--python-exit-code",
                        "1",
                        "-P",
                        str(ROOT / "blender/shot.py"),
                        "--",
                        str(dest / "job.json"),
                    ],
                    stdout=log,
                    stderr=subprocess.STDOUT,
                )
                while proc.poll() is None:
                    value = gpu_memory()
                    if value is not None:
                        peak = max(peak or 0, value)
                    time.sleep(1)
            result = {
                "shot": shot["id"],
                "engine": engine,
                "seconds_with_startup": round(time.monotonic() - start, 2),
                "peak_total_gpu_used_mib": peak,
                "exit_code": proc.returncode,
            }
            if proc.returncode == 0:
                result.update(
                    read(dest / "renderer.json"),
                    image=f"{shot['id']}/{engine}/{frame:05d}.png",
                )
            report.append(result)
            save(out / "benchmark.json", report)
            print(json.dumps(result), flush=True)
    if any(r["exit_code"] for r in report):
        raise ValueError(f"Some benchmark frames failed. See {out}")
    return out
