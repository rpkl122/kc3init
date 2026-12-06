import argparse
import json
import shutil
import sys

from .common import CACHE, ROOT, executable
from .delivery import package
from .episode import load_episode
from .film import latest, produce, verify, version
from .voice import Narrator, models


def main():
    parser = argparse.ArgumentParser(description="Make a local In This Town film")
    sub = parser.add_subparsers(dest="command", required=True)
    for name in ["setup-models", "audition", "doctor"]:
        sub.add_parser(name)
    for name in ["validate", "preview", "render", "produce", "verify", "package"]:
        p = sub.add_parser(name)
        p.add_argument("episode")
        p.add_argument(
            "--profile",
            choices=["preview", "motion", "test", "final"],
            default="preview" if name == "preview" else "final",
        )
        p.add_argument("--engine", choices=["cycles", "eevee"], default="cycles")
        p.add_argument("--device", choices=["cpu", "optix"], default=None)
    cast = sub.add_parser("portraits")
    cast.add_argument("--publish-new", action="store_true")
    bench = sub.add_parser("benchmark")
    bench.add_argument("episode")
    bench.add_argument("--shots", nargs="+")
    bench.add_argument(
        "--engines", choices=["cycles", "eevee"], nargs="+", default=["cycles", "eevee"]
    )
    bench.add_argument("--device", choices=["cpu", "optix"], default="optix")
    args = parser.parse_args()
    if args.command == "setup-models":
        models(download=True)
        print("Pinned local model and timing output ready.")
    elif args.command == "doctor":
        print("Python", sys.version)
        for tool in ["blender", "ffmpeg", "ffprobe"]:
            print(executable(tool), version(tool))
        print("Free GB", round(shutil.disk_usage(ROOT).free / 1e9, 1))
        for kit in [
            "third_party/lasenu/references/story.md",
            "third_party/rblx-animates/kit/rbx/core.py",
        ]:
            if not (ROOT / kit).is_file():
                raise ValueError("Initialize both Git submodules")
        models()
        print(
            "Model hashes OK. Run preview smoke --profile test to exercise Blender and FFmpeg."
        )
    elif args.command == "audition":
        n = Narrator()
        folder = CACHE / "audition"
        folder.mkdir(parents=True, exist_ok=True)
        for voice in ["am_michael", "am_fenrir", "am_puck"]:
            wav, _ = n.take(
                "In this town, every promise leaves a ribbon. Great. Another knot. At the doorstep, she took my hand anyway.",
                voice,
            )
            shutil.copyfile(wav, folder / (voice + ".wav"))
        print(folder)
    elif args.command == "portraits":
        from .portraits import portraits

        print(portraits(args.publish_new))
    elif args.command == "benchmark":
        from .bench import benchmark

        print(benchmark(args.episode, args.shots, args.engines, args.device))
    elif args.command == "validate":
        _, ep, _, _ = load_episode(args.episode)
        print(f"{ep['id']}: {len(ep['shots'])} shots, cast and narrator pins OK")
    elif args.command == "verify":
        print(
            json.dumps(
                verify(latest(args.episode, args.profile), args.profile), indent=2
            )
        )
    elif args.command == "package":
        print(package(args.episode, args.profile))
    else:
        device = args.device or ("optix" if args.profile == "final" else "cpu")
        engine = {"eevee": "BLENDER_EEVEE_NEXT", "cycles": "CYCLES"}[args.engine]
        target = produce(args.episode, args.profile, engine, device)
        print(
            package(args.episode, args.profile, target) if args.command == "produce" else target
        )


if __name__ == "__main__":
    try:
        main()
    except (ValueError, OSError, KeyError) as exc:
        sys.exit(str(exc))
