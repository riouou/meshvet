import subprocess

import pytest

from meshvet.runner import find_blender, run_blender_check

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
