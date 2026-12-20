"""Count authored application source by bytes, separately from tests and tools."""

from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
excluded = {
    ".git",
    ".local",
    ".venv",
    "Style",
    "brand",
    "vendor",
    "node_modules",
    "data",
    "dist",
    "__pycache__",
    ".pytest_cache",
    ".ruff_cache",
    ".mypy_cache",
}
metadata = {
    ".md",
    ".json",
    ".txt",
    ".toml",
    ".rules",
    ".lock",
    ".csv",
    ".log",
    ".pyc",
    ".png",
    ".ico",
    ".webp",
    ".woff2",
    ".ttf",
    ".example",
    ".zip",
    ".jpg",
    ".map",
    ".sh",
    ".ps1",
}


def measure(path: Path):
    totals = Counter()
    for child in path.iterdir():
        if child.name in excluded or child.is_symlink():
            continue
        if child.is_dir():
            totals.update(measure(child))
        elif child.suffix.lower() not in metadata:
            totals[child.suffix.lower()] += child.stat().st_size
    return totals


if __name__ == "__main__":
    results = {name: measure(ROOT / name) for name in ("medotix", "tests", "scripts")}
    for name, sizes in results.items():
        print(name, dict(sizes), sizes.total())
    production = results["medotix"]
    share = 100 * production[".py"] / production.total()
    print(f"Production Python {share:.2f}%")
    print(
        "Excluded tools, tests, original brand, vendor SDK, documentation, datasets, caches and infrastructure"
    )
    raise SystemExit(int(share < 70))
