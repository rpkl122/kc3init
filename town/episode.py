import math
import re
from pathlib import Path

import soundfile as sf

from .common import RATE, ROOT, digest, read

ID = re.compile(r"[a-zA-Z0-9][a-zA-Z0-9_-]{0,79}\Z")
POSES = {"watch", "look", "walk", "reach", "pull", "hold"}


def check(value, message):
    if not value:
        raise ValueError(message)


def child(root, path):
    path = (root / path).resolve()
    check(path.is_relative_to(root.resolve()), f"Path outside {root}: {path}")
    return path


def numbers(values, count):
    return (
        isinstance(values, list)
        and len(values) == count
        and all(isinstance(v, (float, int)) and math.isfinite(v) for v in values)
    )


def load_episode(arg):
    folder = Path(arg)
    if not folder.exists():
        folder = ROOT / "episodes" / arg
    if folder.is_dir():
        folder = folder / "episode.json"
    path = folder.resolve()
    ep = read(path)
    check(ep["schema"] == 1 and ID.fullmatch(ep["id"]), "Invalid episode ID or schema")
    check(ep["shots"], "Episode needs shots")
    reg = read(ROOT / "assets/registry.json")
    assets = {}
    for role, pin in ep["cast"].items():
        used = [s["id"] for s in ep["shots"] if role in s["actors"]]
        asset = reg.get(pin["version"])
        prefix = f"{role} in {used}"
        check(asset and ID.fullmatch(role), f"{prefix}: missing registry entry")
        lib = child(ROOT, asset["file"])
        check(
            lib.is_file() and digest(lib) == asset["sha256"] == pin["sha256"],
            f"{prefix}: cast identity changed",
        )
        assets[role] = {**asset, "path": str(lib)}
    voice = child(ROOT, ep["voice"]["file"])
    check(digest(voice) == ep["voice"]["sha256"], "Episode voice lock changed")
    ids, lines = set(), set()
    for s in ep["shots"]:
        sid = s["id"]
        check(ID.fullmatch(sid) and sid not in ids, f"Duplicate or invalid shot {sid}")
        ids.add(sid)
        check(
            ID.fullmatch(s["line_id"]) and s["line_id"] not in lines,
            f"{sid}: duplicate or invalid line",
        )
        lines.add(s["line_id"])
        check(
            s["text"].strip() and 0 <= s.get("pause", 0) <= 20,
            f"{sid}: invalid text/pause",
        )
        check(
            s["set"] in ("fair", "street", "doorstep")
            and s["light"] in ("day", "night"),
            f"{sid}: unknown set or light",
        )
        for view in [
            s["camera"]["start"],
            s["camera"].get("end", s["camera"]["start"]),
        ]:
            check(numbers(view, 3) and view[2] > 0, f"{sid}: invalid camera")
        for role, actor in s["actors"].items():
            check(
                role in assets
                and numbers(actor["xy"], 2)
                and numbers(actor.get("move", [0, 0]), 2),
                f"{sid}: invalid actor {role}",
            )
            check(
                actor.get("pose", "watch") in POSES
                and actor.get("hand", "L") in ("L", "R"),
                f"{sid}: invalid pose/hand for {role}",
            )
        if "ribbon" in s:
            wrists = s["ribbon"]["wrists"]
            check(
                len(wrists) == 2
                and all(r in s["actors"] and h in ("L", "R") for r, h in wrists),
                f"{sid}: invalid ribbon attachment",
            )
        cue = s.get("cue")
        if cue:
            check(
                ID.fullmatch(cue["sound"])
                and (
                    ROOT / "third_party/rblx-animates/kit/sfx" / (cue["sound"] + ".wav")
                ).is_file(),
                f"{sid}: missing sound",
            )
            check(
                0 <= cue["word"] < len(s["text"].split()) and 0 <= cue["gain"] <= 1,
                f"{sid}: invalid cue",
            )
        if "caption" in s:
            check(
                len(s["caption"].split()) == len(s["text"].split()),
                f"{sid}: word counts differ; use caption_groups for a free rewrite",
            )
        if "caption_groups" in s:
            end = 0
            for group in s["caption_groups"]:
                check(
                    end <= group["first"] <= group["last"] < len(s["text"].split())
                    and group["text"].strip(),
                    f"{sid}: invalid caption range",
                )
                end = group["last"] + 1
        if "recording" in s:
            take = s["recording"]
            wav = child(path.parent, take["wav"])
            words = read(child(path.parent, take["words"]))
            info = sf.info(wav)
            check(
                info.samplerate == RATE and info.channels == 1,
                f"{sid}: recording must be mono 24 kHz",
            )
            check(
                [w["word"] for w in words] == s["text"].split(),
                f"{sid}: recording transcript mismatch",
            )
            end = 0
            for w in words:
                check(
                    end <= w["start"] < w["end"] <= info.frames,
                    f"{sid}: recording timing mismatch",
                )
                end = w["end"]
    return path, ep, assets, voice
