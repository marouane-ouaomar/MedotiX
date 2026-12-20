"""Stage only MedotiX runtime files for a FastAPI Cloud CLI deployment."""

import json
from pathlib import Path

from package import runtime_files

ENTRYPOINT = '''"""Refuse to run an emulator on a public host."""
import os

if os.getenv("MEDOTIX_MODE") != "hosted":
    raise RuntimeError("FastAPI Cloud requires MEDOTIX_MODE=hosted")

os.environ.setdefault("OPENBLAS_NUM_THREADS", "1")
os.environ.setdefault("OMP_NUM_THREADS", "1")

from medotix.main import app as app
'''


def package_cloud():
    root = Path(__file__).resolve().parents[1]
    output = root / "dist" / "fastapi-cloud"
    requirements = (root / "requirements.txt").read_text().splitlines()
    deps = [
        line.replace("fastapi>=", "fastapi[standard]>=", 1)
        for line in requirements
        if line.strip() and not line.startswith("#")
    ]
    metadata = f"""[project]
name = "medotix"
version = "0.1.0"
requires-python = "==3.12.*"
dependencies = {json.dumps(deps, indent=4)}

[tool.fastapi]
entrypoint = "main:app"
"""
    files = {
        "main.py": ENTRYPOINT.encode(),
        "pyproject.toml": metadata.encode(),
        ".fastapicloudignore": (root / ".gitignore").read_bytes(),
    }
    for path in runtime_files(root):
        if path.is_symlink() or not path.resolve().is_relative_to(root):
            raise ValueError("External runtime file")
        files[path.relative_to(root).as_posix()] = path.read_bytes()
    if any(b"-----BEGIN PRIVATE KEY-----" in data for data in files.values()):
        raise ValueError("Private key in runtime files")
    if output.resolve() != output:
        raise ValueError("Unexpected staging path")
    # Preserve the CLI's local app link across rebuilds. It is excluded from uploads.
    allowed = set(files) | {
        ".fastapicloud/cloud.json",
        ".fastapicloud/README.md",
        ".fastapicloud/.gitignore",
    }
    for path in output.rglob("*"):
        if path.resolve() != path or (
            path.is_file() and path.relative_to(output).as_posix() not in allowed
        ):
            raise ValueError(
                f"Review unexpected staging file before rebuilding: {path}"
            )
    for name, data in files.items():
        target = output / name
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(data)
    print("Staged", len(files), "files in", output)


if __name__ == "__main__":
    package_cloud()
