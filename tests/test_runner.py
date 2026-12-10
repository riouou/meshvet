import subprocess
from pathlib import Path

import pytest

from meshvet import runner
from meshvet.runner import (
    collect_assets,
    find_blender,
    run_blender_batch,
    run_blender_check,
)

try:
    BLENDER = find_blender()
except FileNotFoundError:
    BLENDER = None

needs_blender = pytest.mark.skipif(BLENDER is None, reason="Blender not installed")

MAKE_BROKEN_CUBE = """
import bpy, sys
cube = bpy.data.objects["Cube"]
cube.scale = (2.5, 1.0, 1.0)
cube.rotation_euler = (0.5, 0.0, 0.0)
while cube.data.uv_layers:
    cube.data.uv_layers.remove(cube.data.uv_layers[0])
bpy.ops.wm.save_as_mainfile(filepath=sys.argv[sys.argv.index("--") + 1])
"""


@pytest.fixture
def broken_blend(tmp_path):
    path = tmp_path / "broken.blend"
    subprocess.run(
        [BLENDER, "--background", "--factory-startup", "--python-expr", MAKE_BROKEN_CUBE, "--", str(path)],
        check=True,
        capture_output=True,
    )
    return path


MAKE_BATCH = """
import bpy, sys
from pathlib import Path
out = Path(sys.argv[sys.argv.index("--") + 1])
cube = bpy.data.objects["Cube"]
cube.scale = (2.5, 1.0, 0.75)
cube.rotation_euler = (0.45, 0.0, 1.2)
bpy.ops.export_scene.fbx(filepath=str(out / "a_broken.fbx"))
bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.ops.mesh.primitive_cube_add()
bpy.context.active_object.name = "CleanCube"
bpy.ops.export_scene.fbx(filepath=str(out / "b_clean.fbx"))
(out / "c_corrupt.fbx").write_bytes(b"not an fbx file")
"""


@pytest.fixture
def batch_dir(tmp_path):
    subprocess.run(
        [BLENDER, "--background", "--factory-startup", "--python-expr", MAKE_BATCH, "--", str(tmp_path)],
        check=True,
        capture_output=True,
    )
    return tmp_path


@pytest.fixture
def count_blender_calls(monkeypatch):
    calls = []
    real_run = subprocess.run

    def counting_run(cmd, *args, **kwargs):
        calls.append(cmd)
        return real_run(cmd, *args, **kwargs)

    monkeypatch.setattr(runner.subprocess, "run", counting_run)
    return calls


def _rules(report: dict) -> set[str]:
    return {i["rule"] for i in report["issues"]}


@needs_blender
def test_check_finds_issues(broken_blend):
    report = run_blender_check(str(broken_blend), engine="roblox")
    assert {"unapplied_scale", "unapplied_rotation", "missing_uv"} <= _rules(report)


@needs_blender
def test_fix_writes_copy_and_resolves_transforms(broken_blend):
    run_blender_check(str(broken_blend), engine="roblox", fix=True)
    fixed = broken_blend.with_name("broken_fixed.blend")
    assert fixed.exists()

    rules = _rules(run_blender_check(str(fixed), engine="roblox"))
    assert not {"unapplied_scale", "unapplied_rotation"} & rules
    assert "missing_uv" in rules
    # original untouched
    assert "unapplied_scale" in _rules(run_blender_check(str(broken_blend), engine="roblox"))


def test_unknown_engine(tmp_path):
    asset = tmp_path / "a.blend"
    asset.touch()
    with pytest.raises(ValueError, match="Unknown engine"):
        run_blender_check(str(asset), engine="unity")


def test_refuses_to_overwrite_original(tmp_path):
    asset = tmp_path / "a.blend"
    asset.touch()
    with pytest.raises(ValueError, match="overwrite"):
        run_blender_check(str(asset), fix=True, output_path=str(asset), blender_path="unused")


@needs_blender
def test_batch_check_one_blender_call_no_state_leak(batch_dir, count_blender_calls):
    reports = {Path(r["file"]).name: r for r in run_blender_batch([str(batch_dir)], engine="roblox")}

    assert len(count_blender_calls) == 1
    assert set(reports) == {"a_broken.fbx", "b_clean.fbx", "c_corrupt.fbx"}
    assert {"unapplied_scale", "unapplied_rotation"} <= _rules(reports["a_broken.fbx"])
    # the broken cube loaded first must not leak into the next file's scene
    assert reports["b_clean.fbx"]["issue_count"] == 0
    # a corrupt file is reported, not fatal to the batch
    assert "error" in reports["c_corrupt.fbx"]
    assert _rules(reports["c_corrupt.fbx"]) == {"asset_error"}


@needs_blender
def test_batch_fix_one_blender_call(batch_dir, count_blender_calls):
    files = [str(batch_dir / "a_broken.fbx"), str(batch_dir / "b_clean.fbx"), str(batch_dir / "c_corrupt.fbx")]
    reports = run_blender_batch(files, engine="roblox", fix=True)

    assert len(count_blender_calls) == 1
    assert reports[0]["file"].endswith("a_broken_fixed.fbx") and reports[0]["issue_count"] == 0
    assert (batch_dir / "a_broken_fixed.fbx").exists()
    assert not (batch_dir / "b_clean_fixed.fbx").exists()  # nothing to fix, nothing written
    assert "error" in reports[2]

    # fixed output really is clean on disk, and the original is untouched
    recheck = run_blender_batch([str(batch_dir / "a_broken_fixed.fbx"), files[0]], engine="roblox")
    assert recheck[0]["issue_count"] == 0
    assert "unapplied_scale" in _rules(recheck[1])


def test_collect_assets_directory(tmp_path):
    for name in ["a.fbx", "b.GLB", "a_fixed.fbx", "notes.txt", "sub/c.obj"]:
        (tmp_path / name).parent.mkdir(exist_ok=True)
        (tmp_path / name).touch()

    assert [p.name for p in collect_assets([str(tmp_path)])] == ["a.fbx", "b.GLB"]
    assert [p.name for p in collect_assets([str(tmp_path)], recursive=True)] == ["a.fbx", "b.GLB", "c.obj"]
    # explicit files are kept as-is and duplicates collapse
    assert collect_assets([str(tmp_path / "a_fixed.fbx"), str(tmp_path / "a_fixed.fbx")]) == [(tmp_path / "a_fixed.fbx").resolve()]


def test_collect_assets_empty_directory(tmp_path):
    with pytest.raises(ValueError, match="No 3D assets"):
        collect_assets([str(tmp_path)])
