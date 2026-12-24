"""Build an Azure source archive from a small explicit allow list."""

from pathlib import Path
from zipfile import ZIP_DEFLATED, ZipFile


def runtime_files(root: Path):
    sources = [
        root / f
        for f in (
            "LICENSE",
            "docs/results/standard.json",
            "medotix/forecast.json",
            "medotix/routes.json",
        )
    ]
    sources.extend((root / "medotix").glob("*.py"))
    sources.extend((root / "medotix/templates").glob("*.html"))
    static = root / "medotix/static"
    sources.extend(
        static / name
        for name in (
            "vendor/firebase-app.js",
            "vendor/firebase-auth.js",
            "app.js",
            "app.css",
            "land.json",
            "vendor/leaflet.js",
            "vendor/leaflet.css",
            "vendor/leaflet-LICENSE.txt",
            "map.js",
            "mark.svg",
        )
    )
    sources.extend(
        p
        for p in (static / "brand").iterdir()
        if p.suffix in {".svg", ".png", ".txt", ".ttf", ".css"}
    )
    return sources


def package():
    root = Path(__file__).resolve().parents[1]
    output = root / "dist"
    output.mkdir(exist_ok=True)
    archive = output / "medotix.zip"
    sources = [root / "requirements.txt", root / "startup.sh", *runtime_files(root)]
    with ZipFile(archive, "w", compression=ZIP_DEFLATED) as bundle:
        for path in sources:
            if path.is_symlink() or not path.resolve().is_relative_to(root):
                raise ValueError("External archive source")
            bundle.write(path, path.relative_to(root))
    with ZipFile(archive) as bundle:
        if bundle.testzip() or "medotix/main.py" not in bundle.namelist():
            raise RuntimeError("Archive verification failed")
        print("Verified", len(bundle.namelist()), "files in", archive)


if __name__ == "__main__":
    package()
