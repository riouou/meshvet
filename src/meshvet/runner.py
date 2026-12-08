import glob
import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

PACKAGE_DIR = Path(__file__).parent
PROFILES_DIR = PACKAGE_DIR / "profiles"
WORKER_SCRIPT = PACKAGE_DIR / "worker.py"


def find_blender(override: str | None = None) -> str:
    if override:
        return override

    env_path = os.environ.get("BLENDER_PATH")
    if env_path and Path(env_path).exists():
        return env_path

    on_path = shutil.which("blender")
    if on_path:
        return on_path

    if sys.platform == "win32":
        matches = sorted(
            glob.glob(r"C:\Program Files\Blender Foundation\Blender *\blender.exe"),
            reverse=True,
        )
        if matches:
            return matches[0]
    elif sys.platform == "darwin":
        mac_bin = "/Applications/Blender.app/Contents/MacOS/Blender"
        if Path(mac_bin).exists():
            return mac_bin

    raise FileNotFoundError(
        "Blender executable not found. Add Blender to PATH, set BLENDER_PATH, or pass --blender-path."
    )


def run_blender_check(
    file_path: str,
    engine: str = "roblox",
    fix: bool = False,
    output_path: str | None = None,
    blender_path: str | None = None,
) -> dict:
    asset = Path(file_path).resolve()
    if not asset.exists():
        raise FileNotFoundError(f"Asset not found: {asset}")

    profile = PROFILES_DIR / f"{engine.lower()}.json"
    if not profile.exists():
        available = [p.stem for p in PROFILES_DIR.glob("*.json")]
        raise ValueError(f"Unknown engine '{engine}'. Available profiles: {available}")

    blender_bin = find_blender(blender_path)
    cmd = [
        blender_bin,
        "--background",
        "--factory-startup",
        "--python",
        str(WORKER_SCRIPT),
        "--",
        "--input",
        str(asset),
        "--profile",
        str(profile),
    ]
    if fix:
        cmd.append("--fix")
    if output_path:
        out = Path(output_path).resolve()
        if out == asset:
            raise ValueError("Refusing to overwrite the original asset; choose a different --output path.")
        cmd.extend(["--output", str(out)])

    proc = subprocess.run(cmd, capture_output=True, text=True, check=False)
    stdout = proc.stdout

    start_tag, end_tag = "MESHVET_JSON_START", "MESHVET_JSON_END"
    if start_tag not in stdout or end_tag not in stdout:
        raise RuntimeError(
            f"Blender worker failed (exit {proc.returncode}).\nSTDERR:\n{proc.stderr.strip()}"
        )

    raw_json = stdout.split(start_tag, 1)[1].split(end_tag, 1)[0].strip()
    return json.loads(raw_json)
