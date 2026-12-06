import os
import shutil
import tempfile
import zipfile
from pathlib import Path

from filelock import FileLock

from .common import ROOT, executable, read, run, save
from .episode import child, load_episode
from .film import latest, verify


def package(arg, profile, build=None):
    path, ep, assets, lock = load_episode(arg)
    from .common import OUT

    with FileLock(str(OUT / ep["id"] / "episode.lock")):
        dest = build or latest(arg, profile)
        if ep != read(dest / "episode.json"):
            raise ValueError("The script or asset pins changed after this render. Render the episode again before packaging.")
        verify(dest, profile)
        output = Path(str(dest) + ".zip")
        editable = Path(str(dest) + "-editable.zip")
        with tempfile.TemporaryDirectory(dir=dest.parent) as staging:
            staging = Path(staging)
            project = staging / "project"
            (project / "shots").mkdir(parents=True)
            libraries = {}
            for asset in assets.values():
                libraries[str(Path(asset["path"]).resolve())] = asset["file"]
                target = child(project, asset["file"])
                target.parent.mkdir(parents=True, exist_ok=True)
                shutil.copyfile(asset["path"], target)
            narrator = child(project, ep["voice"]["file"])
            narrator.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(lock, narrator)
            for name in [
                "episode.json",
                "director.py",
                "pitches.json",
                "script-prompt.md",
                "directing-prompt.md",
                "review.md",
                "timing.json",
                "CREDITS.md",
                "narration.wav",
                "score.wav",
                "effects.wav",
                "captions.srt",
            ]:
                if (dest / name).exists():
                    shutil.copyfile(dest / name, project / name)
            for shot in ep["shots"]:
                for rel in shot.get("recording", {}).values():
                    target = child(project, rel)
                    target.parent.mkdir(parents=True, exist_ok=True)
                    shutil.copyfile(child(path.parent, rel), target)
            sources = read(dest / "sources.json")
            jobs = [
                {
                    "source": s["editable"],
                    "dest": str(project / "shots" / (s["shot"] + ".blend")),
                }
                for s in sources["shots"]
            ]
            save(staging / "job.json", {"libraries": libraries, "shots": jobs})
            with (staging / "blender.log").open("w") as log:
                run(
                    [
                        executable("blender"),
                        "-b",
                        "-t",
                        "2",
                        "--factory-startup",
                        "--python-exit-code",
                        "1",
                        "-P",
                        ROOT / "blender/portable.py",
                        "--",
                        staging / "job.json",
                    ],
                    stdout=log,
                    stderr=log,
                )
            for s in sources["shots"]:
                s["editable"] = "shots/" + s["shot"] + ".blend"
            save(project / "sources.json", sources)
            for sub in ["lasenu", "rblx-animates"]:
                shutil.copyfile(
                    ROOT / "third_party" / sub / "LICENSE",
                    project / (sub + "-LICENSE.txt"),
                )
            (project / "README.txt").write_text(
                "Open a .blend file in shots/ with the assets/ folder alongside shots/. Each file has its camera and keyed action. timing.json records the shot order and narration-clock sample offsets.\n"
            )
            srczip = shutil.make_archive(str(staging / "editable"), "zip", project)
            movzip = shutil.make_archive(str(staging / "delivery"), "zip", dest)
            for archive in [srczip, movzip]:
                with zipfile.ZipFile(archive) as z:
                    if z.testzip() is not None:
                        raise ValueError("ZIP integrity check failed")
            os.replace(srczip, editable)
            os.replace(movzip, output)
    return f"{output}\n{editable}"
