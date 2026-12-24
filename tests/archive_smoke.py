"""Check an extracted deployment archive using the local interpreter and TestClient."""

import subprocess
import sys
from pathlib import Path
from tempfile import TemporaryDirectory
from zipfile import ZipFile

with TemporaryDirectory(dir=".local") as tmp:
    with ZipFile("dist/medotix.zip") as archive:
        archive.extractall(tmp)
    root = Path(tmp)
    assert not (root / ".env").exists()
    subprocess.run(
        [
            sys.executable,
            "-c",
            """
from fastapi.testclient import TestClient
from medotix.main import app
from medotix.forecast import load
with TestClient(app) as client:
    assert client.get("/").status_code==200
    assert client.get("/static/app.js").status_code==200
    assert client.get("/workspace").status_code==401
    assert len(load())==15
    print("Archive smoke passed")
""",
        ],
        cwd=root,
        check=True,
    )
