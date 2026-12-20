"""Fetch the two official modular browser SDK files for local use."""

from pathlib import Path
from urllib.request import urlopen

base = "https://www.gstatic.com/firebasejs/12.6.0/"
target = Path("medotix/static/vendor")
target.mkdir(parents=True, exist_ok=True)
for name in ("firebase-app.js", "firebase-auth.js"):
    with urlopen(base + name, timeout=100) as response:
        payload = response.read().decode()
    (target / name).write_text(
        payload.replace(base + "firebase-app.js", "./firebase-app.js"), encoding="utf8"
    )
