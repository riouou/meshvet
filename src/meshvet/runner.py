import glob
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

PACKAGE_DIR = Path(__file__).parent
PROFILES_DIR = PACKAGE_DIR / "profiles"
WORKER_SCRIPT = PACKAGE_DIR / "worker.py"
ASSET_EXTENSIONS = {".blend", ".fbx", ".glb", ".gltf", ".obj"}
_SENTINEL_RE = re.compile(r"MESHVET_JSON_START\s*(.*?)\s*MESHVET_JSON_END", re.DOTALL)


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


def collect_assets(paths: list[str], recursive: bool = False) -> list[Path]:
    """Expand files and directories into a de-duplicated list of 3D asset paths."""
    assets: list[Path] = []
    for raw in paths:
        path = Path(raw).resolve()
        if not path.exists():
            raise FileNotFoundError(f"Asset not found: {path}")
        if path.is_dir():
            found = sorted(
                p for p in (path.rglob("*") if recursive else path.iterdir())
                # skip earlier `fix` outputs so re-running doesn't produce *_fixed_fixed files
                if p.is_file() and p.suffix.lower() in ASSET_EXTENSIONS and not p.stem.endswith("_fixed")
            )
            if not found:
                raise ValueError(f"No 3D assets ({', '.join(sorted(ASSET_EXTENSIONS))}) found in {path}")
            assets.extend(found)
        else:
            assets.append(path)
    return list(dict.fromkeys(assets))


def _profile_path(engine: str) -> Path:
    profile = PROFILES_DIR / f"{engine.lower()}.json"
    if not profile.exists():
        available = [p.stem for p in PROFILES_DIR.glob("*.json")]
        raise ValueError(f"Unknown engine '{engine}'. Available profiles: {available}")
    return profile


def _run_worker(items: list[dict], profile: Path, fix: bool, blender_path: str | None) -> list[dict]:
    """Run every item through one headless Blender process and return one report per item."""
    blender_bin = find_blender(blender_path)
    with tempfile.TemporaryDirectory() as tmp:
        manifest = Path(tmp) / "manifest.json"
        manifest.write_text(json.dumps({"profile": str(profile), "fix": fix, "items": items}), encoding="utf-8")
        cmd = [
            blender_bin,
            "--background",
            "--factory-startup",
            "--python",
            str(WORKER_SCRIPT),
            "--",
            "--manifest",
            str(manifest),
        ]
        proc = subprocess.run(cmd, capture_output=True, text=True, check=False)

    reports = [json.loads(raw) for raw in _SENTINEL_RE.findall(proc.stdout)]
    if not reports:
        raise RuntimeError(
            f"Blender worker failed (exit {proc.returncode}).\nSTDERR:\n{proc.stderr.strip()}"
        )
    engine = profile.stem
    for item in items[len(reports) :]:
        # Blender died mid-batch; keep finished results and flag the rest
        message = f"Blender exited (code {proc.returncode}) before this file was processed"
        reports.append({
            "file": item["input"],
            "engine": engine,
            "error": message,
            "issue_count": 1,
            "issues": [{"object": "-", "rule": "asset_error", "severity": "error", "detail": message}],
            "fixes_applied": [],
        })
    return reports


def run_blender_batch(
    paths: list[str],
    engine: str = "roblox",
    fix: bool = False,
    blender_path: str | None = None,
    recursive: bool = False,
) -> list[dict]:
    """Check or fix many assets (files and/or directories) in a single Blender process.

    Per-file failures come back as reports with an `error` key and an `asset_error` issue.
    """
    profile = _profile_path(engine)
    assets = collect_assets(paths, recursive=recursive)
    return _run_worker([{"input": str(a)} for a in assets], profile, fix, blender_path)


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

    profile = _profile_path(engine)
    item = {"input": str(asset)}
    if output_path:
        out = Path(output_path).resolve()
        if out == asset:
            raise ValueError("Refusing to overwrite the original asset; choose a different --output path.")
        item["output"] = str(out)

    report = _run_worker([item], profile, fix, blender_path)[0]
    if "error" in report:
        raise RuntimeError(f"Blender worker failed on {asset}: {report['error']}")
    return report
