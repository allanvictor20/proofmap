"""Start proofmap: python run.py

Builds the map the first time (this needs Node.js), then starts the server.
"""

import shutil
import subprocess
import sys
from pathlib import Path

WEB = Path(__file__).parent / "web"


def newest(paths) -> float:
    return max((path.stat().st_mtime for path in paths if path.is_file()), default=0)


def build_map() -> None:
    built = newest((WEB / "dist").rglob("*"))
    if built and built >= newest([*(WEB / "src").rglob("*"), WEB / "index.html", WEB / "package.json"]):
        return
    npm = shutil.which("npm")
    if npm is None:
        sys.exit("Node.js is needed to build the map. Get it from https://nodejs.org")
    print("Building the map...")
    subprocess.run([npm, "ci"], cwd=WEB, check=True)
    subprocess.run([npm, "run", "build"], cwd=WEB, check=True)


if __name__ == "__main__":
    try:
        import sgp4, uvicorn, websockets  # noqa: E401, F401
    except ImportError as missing:
        sys.exit(f"{missing.name} is not installed yet. Run: python -m pip install -r requirements.txt")
    build_map()

    print("\nOpen http://localhost:8000\n")
    uvicorn.run("api.main:app", host="127.0.0.1", port=8000)
