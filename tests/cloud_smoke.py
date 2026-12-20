"""Run offline against the staged FastAPI Cloud app with a stub credential."""

import json
import os
import sys
import tomllib
from importlib import import_module
from pathlib import Path
from unittest.mock import patch

from fastapi.testclient import TestClient
from google.auth.credentials import AnonymousCredentials

root = Path(__file__).resolve().parents[1] / "dist" / "fastapi-cloud"
os.chdir(root)
sys.path.insert(0, str(root))
config = tomllib.loads(Path("pyproject.toml").read_text())
module, name = config["tool"]["fastapi"]["entrypoint"].split(":")
os.environ["MEDOTIX_MODE"] = "emulator"
try:
    import_module(module)
except RuntimeError as error:
    assert "MEDOTIX_MODE=hosted" in str(error)
else:
    raise AssertionError("Cloud entry point allowed emulators")

host = "medotix.example.invalid"
project = "offline-test"
os.environ.update(
    MEDOTIX_MODE="hosted",
    PUBLIC_HOST=host,
    FIREBASE_PROJECT_ID=project,
    FIREBASE_WEB_CONFIG=json.dumps(
        dict(projectId=project, apiKey="stub", authDomain=host, appId="stub")
    ),
    FIREBASE_SERVICE_ACCOUNT=json.dumps(
        dict(type="service_account", project_id=project)
    ),
)
with patch(
    "firebase_admin.credentials.Certificate", return_value=AnonymousCredentials()
):
    app = getattr(import_module(module), name)
assert Path(sys.modules["medotix.main"].__file__).resolve().is_relative_to(root)
with TestClient(app, base_url=f"https://{host}") as client:
    assert client.get("/health").json() == {"service": "MedotiX", "mode": "hosted"}
    assert client.get("/").status_code == 200
    assert client.get("/static/app.js").status_code == 200
    assert client.get("/workspace").status_code == 401
    assert client.get("/health", headers={"host": "localhost"}).status_code == 400
print("Cloud package offline checks passed")
