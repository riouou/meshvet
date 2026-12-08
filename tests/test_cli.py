import json

from PIL import Image
from typer.testing import CliRunner

from meshvet import cli

runner = CliRunner()


def _sheet(tmp_path, size):
    path = tmp_path / "sheet.png"
    Image.new("RGBA", size, (0, 0, 0, 0)).save(path)
    return str(path)


def test_flipbook_pass_exits_0(tmp_path):
    result = runner.invoke(cli.app, ["flipbook", _sheet(tmp_path, (512, 512))])
    assert result.exit_code == 0
    assert "PASS" in result.output


def test_flipbook_error_exits_1(tmp_path):
    result = runner.invoke(cli.app, ["flipbook", _sheet(tmp_path, (510, 510))])
    assert result.exit_code == 1


def test_flipbook_json(tmp_path):
    result = runner.invoke(cli.app, ["flipbook", _sheet(tmp_path, (512, 512)), "--json"])
    assert json.loads(result.output)["issue_count"] == 0


def test_check_error_exits_1(monkeypatch):
    report = {"file": "x.fbx", "issues": [{"rule": "unapplied_scale", "severity": "error", "object": "Cube", "detail": "d"}]}
    monkeypatch.setattr(cli, "run_blender_check", lambda *a, **k: report)
    assert runner.invoke(cli.app, ["check", "x.fbx"]).exit_code == 1


def test_check_warning_only_exits_0(monkeypatch):
    report = {"file": "x.fbx", "issues": [{"rule": "missing_uv", "severity": "warning", "object": "Cube", "detail": "d"}]}
    monkeypatch.setattr(cli, "run_blender_check", lambda *a, **k: report)
    assert runner.invoke(cli.app, ["check", "x.fbx"]).exit_code == 0
