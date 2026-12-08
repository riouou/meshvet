import json

import typer
from rich.console import Console
from rich.table import Table

from meshvet.runner import run_blender_check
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


@app.command()
def check(
    file: str,
    engine: str = typer.Option("roblox", "--engine", "-e"),
    blender_path: str | None = typer.Option(None, "--blender-path"),
    as_json: bool = typer.Option(False, "--json"),
) -> None:
    """Validate a .blend, .fbx, .glb, or .obj file against an engine profile."""
    report = run_blender_check(file, engine=engine, fix=False, blender_path=blender_path)
    _render_report(report, as_json)
    if any(i["severity"] == "error" for i in report["issues"]):
        raise typer.Exit(code=1)


@app.command()
def fix(
    file: str,
    engine: str = typer.Option("roblox", "--engine", "-e"),
    output: str | None = typer.Option(None, "--output", "-o"),
    blender_path: str | None = typer.Option(None, "--blender-path"),
) -> None:
    """Auto-fix unapplied transforms and export a clean copy of the asset."""
    report = run_blender_check(
        file, engine=engine, fix=True, output_path=output, blender_path=blender_path
    )
    for note in report.get("fixes_applied", []):
        console.print(f"[cyan]FIXED[/cyan] {note}")
    _render_report(report, as_json=False)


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
