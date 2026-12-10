# meshvet

[![PyPI](https://img.shields.io/pypi/v/meshvet)](https://pypi.org/project/meshvet/)
[![CI](https://github.com/riouou/meshvet/actions/workflows/ci.yml/badge.svg)](https://github.com/riouou/meshvet/actions/workflows/ci.yml)
[![License: MIT](https://img.shields.io/badge/license-MIT-blue.svg)](LICENSE)

Lint and auto-fix 3D assets and VFX flipbooks for **Roblox**, **Godot**, and **Three.js**, from the terminal, CI, or any MCP-capable AI agent.

https://github.com/user-attachments/assets/9bc81b98-ae6f-4be9-931d-33b177331b3f

## Install

```bash
pip install meshvet
# or
uv tool install meshvet
```

3D checks need [Blender](https://www.blender.org/download/) 5.3+ or newer installed locally. meshvet finds it via `--blender-path`, the `BLENDER_PATH` env var, your `PATH`, or the default install location on Windows and macOS. Flipbook checks need nothing extra.

## Usage

### Check a 3D asset (`.blend`, `.fbx`, `.glb`, `.gltf`, `.obj`)

```console
$ meshvet check crate.blend --engine roblox
┌──────────┬────────────────────┬────────┬──────────────────────────────────────────────────────┐
│ Severity │ Rule               │ Target │ Detail                                               │
├──────────┼────────────────────┼────────┼──────────────────────────────────────────────────────┤
│ ERROR    │ unapplied_scale    │ Cube   │ Scale is [2.5, 1.0, 1.0] (expected [1.0, 1.0, 1.0])  │
│ ERROR    │ unapplied_rotation │ Cube   │ Rotation is [0.5, 0.0, 0.0] rad (expected [0, 0, 0]) │
│ WARNING  │ missing_uv         │ Cube   │ Mesh has no UV map layer                             │
└──────────┴────────────────────┴────────┴──────────────────────────────────────────────────────┘
```

Exits with code `1` when any error is found, so it drops straight into CI. Add `--json` for machine-readable output.

### Auto-fix transforms

```console
$ meshvet fix crate.blend --engine roblox
FIXED Applied scale and rotation transforms on all mesh objects
FIXED Exported fixed asset to crate_fixed.blend
```

The original file is never overwritten. Output goes to `<name>_fixed.<ext>` unless you pass `--output`.

### Check or fix many assets at once

Pass several files, a directory, or both. Everything runs in a single Blender startup, so a folder of 50 props doesn't pay Blender's boot time 50 times.

```console
$ meshvet check assets/props/ hero.fbx
...one report per file...
3 files, 2 with errors

$ meshvet fix assets/ --recursive --engine godot
```

- `-R/--recursive` searches subfolders. Earlier `*_fixed.*` outputs are skipped when scanning directories.
- A file that fails to load or export is reported as an `asset_error` and the rest of the batch keeps going.
- `--json` returns a list of reports for batches (a single object for one file, as before).
- The exit code is `1` if any file has an error.

### Check a VFX flipbook sprite sheet

```console
$ meshvet flipbook spark_sheet.png --rows 4 --cols 4
PASS spark_sheet.png (0 issues)
```

Checks grid alignment, power-of-two sizing, a `--max-px` size ceiling, and opaque pixels bleeding into neighbouring frames.

## Rules

| Rule | Severity | Applies to |
|---|---|---|
| `unapplied_scale` | error | 3D (auto-fixable) |
| `unapplied_rotation` | error | 3D (auto-fixable) |
| `triangle_budget` | error | 3D |
| `missing_uv` | warning | 3D |
| `asset_error` | error | 3D (file failed to load/export) |
| `max_dimensions` | error | flipbook |
| `grid_alignment` | error | flipbook |
| `power_of_two` | warning | flipbook |
| `frame_edge_bleed` | warning | flipbook |

## Engine profiles

| Engine | `--engine` | Max triangles | Max texture | Default export |
|---|---|---|---|---|
| Roblox | `roblox` | 10,000 | 1024px | FBX |
| Godot | `godot` | 50,000 | 2048px | GLB |
| Three.js | `threejs` | 25,000 | 2048px | GLB |

## MCP server

`meshvet-mcp` exposes `validate_3d_asset`, `validate_3d_assets` (files and/or directories in one Blender startup), and `check_flipbook_sheet` to Claude Code, Claude Desktop, Cursor, and other MCP clients.

**Claude Code**

```bash
claude mcp add meshvet -- uvx --from meshvet meshvet-mcp
```

**Claude Desktop / Cursor** (`claude_desktop_config.json` / `.cursor/mcp.json`)

```json
{
  "mcpServers": {
    "meshvet": {
      "command": "uvx",
      "args": ["--from", "meshvet", "meshvet-mcp"]
    }
  }
}
```

## Development

```bash
uv sync
uv run pytest
uv run ruff check .
```

Blender tests are skipped automatically when Blender isn't installed.

## License

MIT
