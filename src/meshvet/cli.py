import json
from pathlib import Path

import typer
from rich.console import Console
from rich.table import Table

from meshvet.runner import run_blender_batch, run_blender_check
from meshvet.sprites import validate_flipbook

app = typer.Typer(no_args_is_help=True, help="Validate and fix 3D assets and VFX flipbooks.")
console = Console()


def _render_report(report: dict, as_json: bool) -> None:
    if as_json:
        console.print_json(json.dumps(report))
        return

    issues = report["issues"]
    if not issues:
        console.print(f"[bold green]PASS[/bold green] {report['file']} (0 issues)")
        return

    table = Table(title=f"MeshVet Report — {report['file']}")
    table.add_column("Severity", style="bold")
    table.add_column("Rule")
    table.add_column("Target")
    table.add_column("Detail")

    for item in issues:
        color = "red" if item["severity"] == "error" else "yellow"
        table.add_row(
            f"[{color}]{item['severity'].upper()}[/{color}]",
            item["rule"],
            item.get("object", "sheet"),
            item["detail"],
        )
    console.print(table)


def _has_errors(report: dict) -> bool:
    return any(i["severity"] == "error" for i in report["issues"])


def _run_assets(
    files: list[str],
    engine: str,
    fix: bool,
    output: str | None,
    blender_path: str | None,
    recursive: bool,
    as_json: bool,
) -> None:
    single = len(files) == 1 and not Path(files[0]).is_dir()
    if output and not single:
        raise typer.BadParameter("--output only works with a single file.", param_hint="--output")

    if single:
        reports = [run_blender_check(files[0], engine=engine, fix=fix, output_path=output, blender_path=blender_path)]
    else:
        reports = run_blender_batch(files, engine=engine, fix=fix, blender_path=blender_path, recursive=recursive)

    if as_json:
        console.print_json(json.dumps(reports[0] if single else reports))
    else:
        for report in reports:
            for note in report.get("fixes_applied", []):
                console.print(f"[cyan]FIXED[/cyan] {note}")
            _render_report(report, as_json=False)
        if not single:
            failed = sum(_has_errors(r) for r in reports)
            color = "red" if failed else "green"
            console.print(f"[bold {color}]{len(reports)} files, {failed} with errors[/bold {color}]")

    if any(_has_errors(r) for r in reports):
        raise typer.Exit(code=1)


FILES_ARG = typer.Argument(..., help="Asset files and/or directories (.blend, .fbx, .glb, .gltf, .obj).")


@app.command()
def check(
    files: list[str] = FILES_ARG,
    engine: str = typer.Option("roblox", "--engine", "-e"),
    recursive: bool = typer.Option(False, "--recursive", "-R", help="Search directories recursively."),
    blender_path: str | None = typer.Option(None, "--blender-path"),
    as_json: bool = typer.Option(False, "--json"),
) -> None:
    """Validate 3D assets (files or directories) against an engine profile in one Blender run."""
    _run_assets(files, engine, False, None, blender_path, recursive, as_json)


@app.command()
def fix(
    files: list[str] = FILES_ARG,
    engine: str = typer.Option("roblox", "--engine", "-e"),
    output: str | None = typer.Option(None, "--output", "-o", help="Output path (single file only)."),
    recursive: bool = typer.Option(False, "--recursive", "-R", help="Search directories recursively."),
    blender_path: str | None = typer.Option(None, "--blender-path"),
    as_json: bool = typer.Option(False, "--json"),
) -> None:
    """Auto-fix unapplied transforms and export clean `<name>_fixed` copies of the assets."""
    _run_assets(files, engine, True, output, blender_path, recursive, as_json)


@app.command()
def flipbook(
    image: str,
    rows: int = typer.Option(4, "--rows", "-r"),
    cols: int = typer.Option(4, "--cols", "-c"),
    max_px: int = typer.Option(1024, "--max-px"),
    as_json: bool = typer.Option(False, "--json"),
) -> None:
    """Validate VFX flipbook sprite sheet dimensions, grid alignment, and alpha bleed."""
    report = validate_flipbook(image, rows=rows, cols=cols, max_px=max_px)
    _render_report(report, as_json)
    if any(i["severity"] == "error" for i in report["issues"]):
        raise typer.Exit(code=1)
