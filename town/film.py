import json
import math
import os
import shutil
import subprocess
from pathlib import Path

import numpy as np
import soundfile as sf
from PIL import Image, ImageDraw

from .common import (
    CACHE,
    FPS,
    OUT,
    RATE,
    ROOT,
    digest,
    executable,
    key,
    read,
    run,
    save,
)
from .episode import check, child, load_episode
from .voice import Narrator

SPF = RATE // FPS
PROFILES = {
    "motion": (270, 480, 6),
    "preview": (360, 640, 12),
    "test": (144, 256, 1),
    "final": (1080, 1920, 48),
}


def version(tool):
    flag = "--version" if tool == "blender" else "-version"
    return subprocess.check_output([executable(tool), flag], text=True).splitlines()[0]


def engine_id(name):
    if name == "cycles":
        return "CYCLES"
    if name != "eevee":
        raise ValueError(f"Unknown Blender engine: {name}")
    major = int(version("blender").split()[1].split(".")[0])
    return "BLENDER_EEVEE" if major >= 5 else "BLENDER_EEVEE_NEXT"


def ff(args, cwd=None):
    return run([executable("ffmpeg"), "-loglevel", "error", "-y", *args], cwd=cwd)


def timeline(path, ep, lock):
    narrator = None
    sequence = []
    for shot in ep["shots"]:
        if "recording" in shot:
            info = shot["recording"]
            wav = child(path.parent, info["wav"])
            words = read(child(path.parent, info["words"]))
        else:
            if narrator is None:
                narrator = Narrator(lock)
            wav, words = narrator.take(shot["text"])
        frames = math.ceil((sf.info(wav).frames + shot.get("pause", 0.35) * RATE) / SPF)
        sequence.append((shot, wav, words, frames))
    return sequence


def valid_frame(path, size):
    if not path.is_file():
        return False
    try:
        with Image.open(path) as img:
            if img.size != size:
                return False
            img.verify()
    except (ValueError, OSError, SyntaxError):
        return False
    return True


def frames_for(frames, profile):
    # Stepped previews sample four poses each second. The final samples every frame.
    stride = 1 if profile in {"motion", "final"} else 8
    return sorted({1, frames, *range(1, frames + 1, stride)})


def visuals(sequence, ep, assets, path, profile, engine, device):
    width, height, samples = PROFILES[profile]
    director = path.parent / "director.py"
    renderer = ROOT / "blender/shot.py"
    signature = [
        digest(renderer),
        version("blender"),
        engine,
        device,
        width,
        height,
        samples,
        digest(director) if director.exists() else None,
        digest(ROOT / "third_party/rblx-animates/kit/rbx/core.py"),
    ]
    rendered = []
    for shot, wav, words, frames in sequence:
        visual = {
            k: v
            for k, v in shot.items()
            if k
            not in {
                "caption",
                "caption_groups",
                "recording",
                "text",
                "cue",
                "pause",
                "purpose",
                "in",
                "out",
            }
        }
        subset = {r: assets[r] for r in shot["actors"]}
        marks = [
            {"first": 1 + w["start"] // SPF, "last": max(1, math.ceil(w["end"] / SPF))}
            for w in words
        ]
        selected = frames_for(frames, profile)
        ident = key(
            signature,
            visual,
            {r: a["sha256"] for r, a in subset.items()},
            marks,
            frames,
            selected,
        )
        dest = CACHE / "shots" / ep["id"] / shot["id"] / ident
        dest.mkdir(parents=True, exist_ok=True)
        missing = [
            f
            for f in selected
            if not valid_frame(dest / f"{f:05d}.png", (width, height))
        ]
        if missing or not (dest / "renderer.json").exists():
            job = {
                "dest": str(dest),
                "shot": visual,
                "assets": subset,
                "frames": frames,
                "render_frames": missing,
                "words": marks,
                "engine": engine,
                "device": device,
                "size": [width, height],
                "samples": samples,
                "director": str(director) if director.exists() else None,
            }
            save(dest / "job.json", job)
            print(f"{shot['id']}: rendering {len(missing)} frames", flush=True)
            with (dest / "blender.log").open("ab") as log:
                try:
                    run(
                        [
                            executable("blender"),
                            "-b",
                            "-t",
                            "4",
                            "-noaudio",
                            "--factory-startup",
                            "--python-exit-code",
                            "1",
                            "-P",
                            renderer,
                            "--",
                            dest / "job.json",
                        ],
                        stdout=log,
                        stderr=subprocess.STDOUT,
                    )
                except subprocess.CalledProcessError:
                    raise ValueError(
                        f"{shot['id']}: Blender failed, see {dest / 'blender.log'}"
                    ) from None
        else:
            print(f"{shot['id']}: reusing frames", flush=True)
        clip = dest / "clip.mp4"
        clip_stamp = dest / "clip.sha256"
        if (
            missing
            or not clip.exists()
            or not clip_stamp.exists()
            or clip_stamp.read_text() != digest(clip)
        ):
            # Input concat timestamps use the film timebase, including intentional preview holds.
            listing = []
            for i, f in enumerate(selected):
                until = selected[i + 1] if i + 1 < len(selected) else frames + 1
                listing.extend(
                    [
                        f"file '{f:05d}.png'",
                        "option framerate 30",
                        f"duration {(until - f) / FPS:.12f}",
                    ]
                )
            listing += [f"file '{selected[-1]:05d}.png'", "option framerate 30"]
            (dest / "frames.txt").write_text("\n".join(listing) + "\n")
            ff(
                [
                    "-f",
                    "concat",
                    "-safe",
                    "0",
                    "-i",
                    "frames.txt",
                    "-frames:v",
                    str(frames),
                    "-r",
                    "30",
                    "-c:v",
                    "libx264",
                    "-threads",
                    "3",
                    "-crf",
                    "15",
                    "-pix_fmt",
                    "yuv420p",
                    "clip.tmp.mp4",
                ],
                dest,
            )
            os.replace(dest / "clip.tmp.mp4", clip)
            clip_stamp.write_text(digest(clip))
        rendered.append((dest, selected))
    return rendered


def caption_marks(shot, words):
    if "caption_groups" in shot:
        return [
            (g["text"], words[g["first"]]["start"], words[g["last"]]["end"])
            for g in shot["caption_groups"]
        ]
    txt = shot.get("caption", shot["text"]).split()
    return [
        (
            " ".join(txt[i : i + 3]),
            words[i]["start"],
            words[min(i + 2, len(words) - 1)]["end"],
        )
        for i in range(0, len(words), 3)
    ]


def stamp(samples):
    ms = round(samples * 1000 / RATE)
    return f"{ms // 3600000:02d}:{ms // 60000 % 60:02d}:{ms // 1000 % 60:02d},{ms % 1000:03d}"


def sound(sequence, dest):
    count = sum(s[3] for s in sequence) * SPF
    narration = np.zeros(count, np.float32)
    effects = np.zeros_like(narration)
    score = np.zeros_like(narration)
    cues = []
    lines = []
    offset = 0
    for idx, (shot, wav, words, frames) in enumerate(sequence):
        take, _ = sf.read(wav, dtype="float32")
        narration[offset : offset + len(take)] = take
        end = offset + frames * SPF
        # Original two-note score, ducked under speech, with a fade at each change of harmony.
        t = np.arange(end - offset) / RATE
        freq = [146.83, 174.61, 130.81, 164.81][idx % 4]
        env = np.minimum(1, np.minimum(t, (end - offset) / RATE - t) * 2)
        score[offset:end] = (
            0.023
            * env
            * (np.sin(2 * np.pi * freq * t) + 0.45 * np.sin(2 * np.pi * freq * 1.5 * t))
        )
        score[offset : offset + len(take)] *= 0.47
        if shot.get("cue"):
            cue = shot["cue"]
            source = (
                ROOT / "third_party/rblx-animates/kit/sfx" / (cue["sound"] + ".wav")
            )
            data, rate = sf.read(source, always_2d=True, dtype="float32")
            mono = data.mean(axis=1)
            resampled = np.interp(
                np.arange(round(len(mono) * RATE / rate)) * rate / RATE,
                np.arange(len(mono)),
                mono,
            )
            pos = offset + words[cue["word"]]["start"]
            n = min(len(resampled), count - pos)
            effects[pos : pos + n] += cue["gain"] * resampled[:n]
        cues.extend(
            (text, offset + a, offset + b) for text, a, b in caption_marks(shot, words)
        )
        lines.append(
            {
                "shot": shot["id"],
                "line": shot["line_id"],
                "start_frame": offset // SPF + 1,
                "frames": frames,
                "words": [
                    {**w, "start": offset + w["start"], "end": offset + w["end"]}
                    for w in words
                ],
            }
        )
        offset = end
    mix = narration + effects + score
    gain = min(0.94 / max(1e-5, float(np.abs(mix).max())), 1.6)
    for name, data in [
        ("narration", narration),
        ("score", score),
        ("effects", effects),
        ("mix", mix * gain),
    ]:
        sf.write(dest / (name + ".wav"), data, RATE, subtype="PCM_24")
    (dest / "captions.srt").write_text(
        "\n".join(
            f"{i}\n{stamp(a)} --> {stamp(b)}\n{text}\n"
            for i, (text, a, b) in enumerate(cues, 1)
        ),
        encoding="utf-8",
    )
    save(dest / "timing.json", {"sample_rate": RATE, "lines": lines, "captions": cues})
    return count // SPF


def verify(folder, profile):
    folder = Path(folder)
    timings = read(folder / "timing.json")
    expected = sum(line["frames"] for line in timings["lines"])
    width, height, _ = PROFILES[profile]
    report = {}
    for filename in ["clean.mp4", "captioned.mp4"]:
        streams = json.loads(
            subprocess.check_output(
                [
                    executable("ffprobe"),
                    "-v",
                    "error",
                    "-show_streams",
                    "-of",
                    "json",
                    str(folder / filename),
                ]
            )
        )["streams"]
        video = next(s for s in streams if s["codec_type"] == "video")
        audio = next(s for s in streams if s["codec_type"] == "audio")
        check(
            video["codec_name"] == "h264"
            and audio["codec_name"] == "aac"
            and video["r_frame_rate"] == "30/1"
            and int(video["nb_frames"]) == expected
            and (video["width"], video["height"]) == (width, height),
            f"{filename}: video mismatch",
        )
        check(
            abs(float(audio["duration"]) - expected / FPS) <= 1 / FPS,
            f"{filename}: audio/video mismatch",
        )
        run(
            [
                executable("ffmpeg"),
                "-v",
                "error",
                "-xerror",
                "-i",
                folder / filename,
                "-f",
                "null",
                "-",
            ]
        )
        report[filename] = {
            "frames": expected,
            "width": width,
            "height": height,
            "fps": FPS,
            "audio_seconds": float(audio["duration"]),
            "sha256": digest(folder / filename),
        }
    diagnostics = subprocess.run(
        [
            executable("ffmpeg"),
            "-hide_banner",
            "-i",
            str(folder / "clean.mp4"),
            "-an",
            "-vf",
            "blackdetect=d=0.2:pix_th=0.02,freezedetect=n=-50dB:d=1",
            "-f",
            "null",
            "-",
        ],
        capture_output=True,
        text=True,
        check=True,
    )
    report["picture_review_flags"] = [
        line.split("] ", 1)[-1]
        for line in diagnostics.stderr.splitlines()
        if "black_start:" in line or "lavfi.freezedetect." in line
    ]
    previous = 0
    for text, a, b in timings["captions"]:
        check(
            text and previous <= a < b <= expected * SPF,
            "Captions overlap or exceed timeline",
        )
        previous = b
    for name in ["narration", "score", "effects", "mix"]:
        check(
            sf.info(folder / (name + ".wav")).frames == expected * SPF,
            f"{name} duration mismatch",
        )
    mix, _ = sf.read(folder / "mix.wav")
    check(0 < np.abs(mix).max() < 1, "Silent or clipped final mix")
    report.update(
        {
            "mix_peak_dbfs": round(20 * math.log10(np.abs(mix).max()), 2),
            "caption_groups": len(timings["captions"]),
            "seconds": expected / FPS,
        }
    )
    return report


def assemble(path, ep, sequence, rendered, dest, profile):
    sound(sequence, dest)
    thumbs = []
    clips = []
    for i, (folder, selected) in enumerate(rendered):
        clip = dest / f"part{i}.mp4"
        try:
            os.link(folder / "clip.mp4", clip)
        except OSError:
            shutil.copyfile(folder / "clip.mp4", clip)
        clips.append(f"file '{clip.name}'")
        with Image.open(folder / f"{selected[len(selected) // 2]:05d}.png") as image:
            thumbs.append(image.resize((144, 256)))
    (dest / "edit.txt").write_text("\n".join(clips) + "\n")
    ff(
        [
            "-f",
            "concat",
            "-safe",
            "0",
            "-i",
            "edit.txt",
            "-i",
            "mix.wav",
            "-map",
            "0:v",
            "-map",
            "1:a",
            "-c:v",
            "copy",
            "-c:a",
            "aac",
            "-b:a",
            "160k",
            "-movflags",
            "+faststart",
            "clean.mp4",
        ],
        dest,
    )
    fonts = ROOT / "third_party/rblx-animates/kit/assets/fonts"
    shutil.copy(fonts / "Poppins-ExtraBold.ttf", dest / "Poppins-ExtraBold.ttf")
    style = "FontName=Poppins ExtraBold,FontSize=15,Alignment=2,MarginV=48,Outline=1.5,Shadow=0"
    ff(
        [
            "-i",
            "clean.mp4",
            "-vf",
            f"subtitles=captions.srt:fontsdir=.:force_style='{style}'",
            "-c:v",
            "libx264",
            "-threads",
            "3",
            "-crf",
            "16",
            "-c:a",
            "copy",
            "-movflags",
            "+faststart",
            "captioned.mp4",
        ],
        dest,
    )
    (dest / "Poppins-ExtraBold.ttf").unlink()
    (dest / "edit.txt").unlink()
    for i in range(len(clips)):
        (dest / f"part{i}.mp4").unlink()
    sheet = Image.new(
        "RGB",
        (144 * min(4, len(thumbs)), 280 * math.ceil(len(thumbs) / 4)),
        (25, 27, 30),
    )
    draw = ImageDraw.Draw(sheet)
    for i, img in enumerate(thumbs):
        pos = (i % 4 * 144, i // 4 * 280)
        sheet.paste(img, pos)
        draw.text((pos[0] + 6, pos[1] + 258), ep["shots"][i]["id"], fill="white")
    sheet.save(dest / "contact.jpg", quality=92)
    folder, selected = rendered[0]
    shutil.copy(folder / f"{selected[len(selected) // 2]:05d}.png", dest / "cover.png")
    (dest / "metadata.txt").write_text(
        ep["title"] + "\n\n" + ep["description"] + "\n", encoding="utf-8"
    )
    for source in [
        "episode.json",
        "director.py",
        "pitches.json",
        "script-prompt.md",
        "directing-prompt.md",
        "review.md",
    ]:
        if (path.parent / source).exists():
            shutil.copy(path.parent / source, dest / source)
    save(
        dest / "sources.json",
        {
            "voice": ep["voice"],
            "cast": ep["cast"],
            "assets": "See CREDITS.md in the source checkout",
            "shots": [
                {
                    "shot": s[0]["id"],
                    "editable": str(d / "shot.blend"),
                    **read(d / "renderer.json"),
                }
                for s, (d, _) in zip(sequence, rendered)
            ],
        },
    )
    shutil.copy(ROOT / "CREDITS.md", dest / "CREDITS.md")
    shutil.copy(ROOT / "assets/licenses/Poppins-OFL.txt", dest / "Poppins-OFL.txt")
    # Preserve short review clips at meaningful cuts in the actual captioned edit.
    edit_points = read(dest / "timing.json")["lines"][1:]
    for cut in edit_points[-2:]:
        start = max(0, (cut["start_frame"] - 1) / FPS - 0.8)
        ff(
            [
                "-ss",
                str(start),
                "-i",
                "captioned.mp4",
                "-t",
                "1.6",
                "-c:v",
                "libx264",
                "-threads",
                "2",
                "-crf",
                "18",
                "-c:a",
                "aac",
                "-movflags",
                "+faststart",
                "cut-" + cut["shot"] + ".mp4",
            ],
            dest,
        )
    qa = verify(dest, profile)
    qa["profile"] = profile
    save(dest / "qa.json", qa)
    return qa


def produce(arg, profile, engine, device):
    from tempfile import mkdtemp

    from filelock import FileLock

    path, ep, assets, lock = load_episode(arg)
    base = OUT / ep["id"] / profile
    base.mkdir(parents=True, exist_ok=True)
    with FileLock(str(base.parent / "episode.lock")):
        seq = timeline(path, ep, lock)
        rendered = visuals(seq, ep, assets, path, profile, engine, device)
        signature = key(
            ep,
            [d.name for d, _ in rendered],
            [digest(w) for _, w, _, _ in seq],
            digest(Path(__file__)),
            version("ffmpeg"),
            digest(ROOT / "CREDITS.md"),
            [digest(p) for p in sorted(path.parent.glob("*")) if p.is_file()],
        )
        target = base / signature[:20]
        if target.exists():
            verify(target, profile)
        else:
            temp = Path(mkdtemp(prefix="build-", dir=base))
            assemble(path, ep, seq, rendered, temp, profile)
            os.replace(temp, target)
        save(base / "latest.json", {"folder": target.name})
    return target


def latest(arg, profile):
    _, ep, _, _ = load_episode(arg)
    base = OUT / ep["id"] / profile
    return base / read(base / "latest.json")["folder"]
