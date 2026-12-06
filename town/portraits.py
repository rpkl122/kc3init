import numpy as np
from PIL import Image, ImageFilter

from .common import OUT, ROOT, digest, executable, read, run, save


def portraits(publish=False):
    registry = read(ROOT / "assets/registry.json")
    results = {}
    for version, asset in registry.items():
        lib = ROOT / asset["file"]
        if digest(lib) != asset["sha256"]:
            raise ValueError(f"{version} failed model integrity")
        out = OUT / "portraits" / version
        out.mkdir(parents=True, exist_ok=True)
        save(
            out / "job.json",
            {"library": str(lib), "dest": str(out), "collection": asset["collection"]},
        )
        with (out / "blender.log").open("w") as log:
            run(
                [
                    executable("blender"),
                    "-b",
                    "-t",
                    "3",
                    "--factory-startup",
                    "--python-exit-code",
                    "1",
                    "-P",
                    ROOT / "blender/portraits.py",
                    "--",
                    out / "job.json",
                ],
                stdout=log,
                stderr=log,
            )
        sheet = Image.new("RGB", (660, 330))
        for idx in range(3):
            with Image.open(out / f"{idx}.png") as im:
                sheet.paste(im, (220 * idx, 0))
        sheet.save(out / "sheet.jpg", quality=92)
        baseline = ROOT / "assets/portraits" / (version.replace("@", "-") + ".jpg")
        if publish and not baseline.exists():
            baseline.parent.mkdir(parents=True, exist_ok=True)
            sheet.save(baseline, quality=92)
        if not baseline.exists():
            raise ValueError(f"No approved portrait for {version}")

        def coarse(image):
            return (
                np.array(
                    image.filter(ImageFilter.GaussianBlur(2)).resize((132, 66)),
                    dtype=float,
                )
                / 255
            )

        with Image.open(baseline) as ref:
            error = float(np.abs(coarse(sheet) - coarse(ref)).mean())
        results[version] = {
            "mean_absolute_rgb_error": round(error, 4),
            "review": error > 0.04,
        }
    save(OUT / "portraits/report.json", results)
    if any(r["review"] for r in results.values()):
        raise ValueError(
            "Portrait drift requires review. See out/portraits/report.json"
        )
    return results
