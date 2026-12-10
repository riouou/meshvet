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


def _report(name, severity=None):
    issues = [{"rule": "r", "severity": severity, "object": "Cube", "detail": "d"}] if severity else []
    return {"file": name, "issues": issues, "issue_count": len(issues), "fixes_applied": []}


def test_check_batch_json_list_and_exit_1(monkeypatch, tmp_path):
    calls = []

    def fake_batch(paths, **kwargs):
        calls.append(paths)
        return [_report("a.fbx", "error"), _report("b.fbx")]

    monkeypatch.setattr(cli, "run_blender_batch", fake_batch)
    result = runner.invoke(cli.app, ["check", "a.fbx", "b.fbx", "--json"])
    assert result.exit_code == 1
    assert [r["file"] for r in json.loads(result.output)] == ["a.fbx", "b.fbx"]
    assert calls == [["a.fbx", "b.fbx"]]


def test_check_directory_uses_batch(monkeypatch, tmp_path):
    monkeypatch.setattr(cli, "run_blender_batch", lambda paths, **k: [_report("a.fbx", "warning")])
    result = runner.invoke(cli.app, ["check", str(tmp_path)])
    assert result.exit_code == 0
    assert "1 files, 0 with errors" in result.output


def test_fix_output_rejected_for_batch():
    result = runner.invoke(cli.app, ["fix", "a.fbx", "b.fbx", "--output", "x.fbx"])
    assert result.exit_code == 2
