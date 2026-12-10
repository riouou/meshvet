import argparse
import json
import sys
from pathlib import Path

import bpy


def parse_args() -> argparse.Namespace:
    argv = sys.argv[sys.argv.index("--") + 1 :] if "--" in sys.argv else []
    parser = argparse.ArgumentParser()
    # A manifest file instead of per-file args avoids Windows command-line length limits
    parser.add_argument("--manifest", required=True)
    return parser.parse_args(argv)


def load_asset(path: Path) -> None:
    # Empty scene before every asset so nothing leaks between files in a batch
    bpy.ops.wm.read_factory_settings(use_empty=True)
    ext = path.suffix.lower()
    if ext == ".blend":
        bpy.ops.wm.open_mainfile(filepath=str(path))
    elif ext == ".fbx":
        bpy.ops.import_scene.fbx(filepath=str(path))
    elif ext in {".glb", ".gltf"}:
        bpy.ops.import_scene.gltf(filepath=str(path))
    elif ext == ".obj":
        bpy.ops.wm.obj_import(filepath=str(path))
    else:
        raise ValueError(f"Unsupported 3D asset format: {ext}")


def inspect_scene(profile: dict) -> list[dict]:
    issues: list[dict] = []
    for obj in bpy.data.objects:
        if obj.type != "MESH":
            continue

        if profile.get("require_applied_scale") and any(abs(s - 1.0) > 1e-4 for s in obj.scale):
            issues.append({
                "object": obj.name,
                "rule": "unapplied_scale",
                "severity": "error",
                "detail": f"Scale is {[round(s, 3) for s in obj.scale]} (expected [1.0, 1.0, 1.0])",
            })

        if profile.get("require_applied_rotation") and any(abs(r) > 1e-4 for r in obj.rotation_euler):
            issues.append({
                "object": obj.name,
                "rule": "unapplied_rotation",
                "severity": "error",
                "detail": f"Rotation is {[round(r, 3) for r in obj.rotation_euler]} rad (expected [0, 0, 0])",
            })

        tri_count = sum(max(len(p.vertices) - 2, 0) for p in obj.data.polygons)
        max_tris = profile.get("max_triangles", 10000)
        if tri_count > max_tris:
            issues.append({
                "object": obj.name,
                "rule": "triangle_budget",
                "severity": "error",
                "detail": f"{tri_count:,} triangles exceeds {profile['engine']} limit of {max_tris:,}",
            })

        if profile.get("require_uv_map") and len(obj.data.uv_layers) == 0:
            issues.append({
                "object": obj.name,
                "rule": "missing_uv",
                "severity": "warning",
                "detail": "Mesh has no UV map layer",
            })

    return issues


def apply_fixes(input_path: Path, output_path: Path) -> list[str]:
    applied: list[str] = []
    meshes = [o for o in bpy.data.objects if o.type == "MESH"]
    if not meshes:
        return applied

    bpy.ops.object.select_all(action="DESELECT")
    for obj in meshes:
        obj.select_set(True)
    bpy.context.view_layer.objects.active = meshes[0]

    bpy.ops.object.transform_apply(location=False, rotation=True, scale=True)
    applied.append("Applied scale and rotation transforms on all mesh objects")

    ext = output_path.suffix.lower()
    if ext == ".blend":
        bpy.ops.wm.save_as_mainfile(filepath=str(output_path))
    elif ext == ".fbx":
        bpy.ops.export_scene.fbx(filepath=str(output_path), use_selection=False)
    elif ext in {".glb", ".gltf"}:
        bpy.ops.export_scene.gltf(filepath=str(output_path))
    elif ext == ".obj":
        bpy.ops.wm.obj_export(filepath=str(output_path))
    else:
        raise ValueError(f"Unsupported output format: {ext}")

    applied.append(f"Exported fixed asset to {output_path}")
    return applied


def process_asset(input_path: Path, output: str, profile: dict, fix: bool) -> dict:
    load_asset(input_path)
    issues = inspect_scene(profile)
    fixes: list[str] = []
    remaining_issues = issues
    reported_path = input_path

    if fix and issues:
        out = Path(output).resolve() if output else input_path.with_stem(f"{input_path.stem}_fixed")
        fixes = apply_fixes(input_path, out)
        remaining_issues = inspect_scene(profile)
        reported_path = out

    return {
        "file": str(reported_path),
        "engine": profile["engine"],
        "issue_count": len(remaining_issues),
        "issues": remaining_issues,
        "fixes_applied": fixes,
    }


def error_report(input_path: Path, engine: str, message: str) -> dict:
    return {
        "file": str(input_path),
        "engine": engine,
        "error": message,
        "issue_count": 1,
        "issues": [{"object": "-", "rule": "asset_error", "severity": "error", "detail": message}],
        "fixes_applied": [],
    }


def main() -> None:
    args = parse_args()
    manifest = json.loads(Path(args.manifest).read_text(encoding="utf-8"))
    profile = json.loads(Path(manifest["profile"]).read_text(encoding="utf-8"))

    for item in manifest["items"]:
        input_path = Path(item["input"]).resolve()
        try:
            payload = process_asset(input_path, item.get("output", ""), profile, manifest["fix"])
        except Exception as exc:  # noqa: BLE001 -- one bad file must not sink the batch
            payload = error_report(input_path, profile["engine"], f"{type(exc).__name__}: {exc}")
        # Emitted per file so results survive a Blender crash later in the batch
        print("MESHVET_JSON_START")
        print(json.dumps(payload))
        print("MESHVET_JSON_END", flush=True)


if __name__ == "__main__":
    main()
