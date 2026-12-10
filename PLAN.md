# MeshVet (`meshvet`) — End-to-End Execution Plan

## 1. Project Overview
**MeshVet** is a lightweight, MIT-licensed open-source Python CLI and MCP server that validates and auto-fixes 3D assets (`.blend`, `.fbx`, `.glb`, `.gltf`, `.obj`) and 2D VFX flipbook sprite sheets for indie game engines (**Roblox Studio**, **Godot**, and **Three.js**).

- **GitHub Repository:** `https://github.com/riouou/meshvet`
- **PyPI Package Name:** `meshvet`
- **License:** MIT
- **Primary Dev Environment:** Windows 11, Python 3.10+, `uv`, Blender 5.3+ (must also remain cross-platform for macOS/Linux and Ubuntu GitHub Actions runners)

---

## 2. Architecture & Strict Constraints

### Core Design
1. **Thin Python Orchestrator (`runner.py`)**: Shells out to the user's locally installed Blender binary in headless mode (`blender --background --factory-startup --python worker.py -- ...`). Never depend on standalone `bpy` PyPI wheels.
2. **Headless Blender Worker (`worker.py`)**: Runs inside Blender's embedded Python interpreter.
   - **STRICT RULE:** `worker.py` may ONLY import Python standard library modules and `bpy`. Never import `typer`, `rich`, `pillow`, or `fastmcp` inside `worker.py`.
   - **STRICT RULE:** Wrap JSON stdout output between `MESHVET_JSON_START` and `MESHVET_JSON_END` sentinel tags so Blender's noisy startup logs never break JSON parsing.
   - **STRICT RULE:** Auto-fix (`--fix`) must NEVER overwrite the user's original file destructively. Default output should be `<stem>_fixed.<ext>` unless `--output` is explicitly provided.
3. **Pure-Python Flipbook Validator (`sprites.py`)**: Uses `Pillow` to validate VFX sprite sheets in milliseconds without launching Blender.
4. **Dual Interface (`cli.py` + `mcp_server.py`)**: Both the Typer/Rich CLI and the FastMCP server call the exact same underlying functions in `runner.py` and `sprites.py`.

### Target Directory Structure
```text
meshvet/
├── .github/
│   └── workflows/
│       └── ci.yml
├── .gitignore
├── LICENSE
├── README.md
├── pyproject.toml
├── src/
│   └── meshvet/
│       ├── __init__.py
│       ├── cli.py
│       ├── mcp_server.py
│       ├── runner.py
│       ├── sprites.py
│       ├── worker.py
│       └── profiles/
│           ├── roblox.json
│           ├── godot.json
│           └── threejs.json
└── tests/
    ├── test_runner.py
    ├── test_sprites.py
    └── test_cli.py
```

---

## 3. Step-by-Step Execution Phases

### Phase 1: Repository & Package Scaffolding
1. Initialize git and create the folder structure above.
2. Create `LICENSE` (standard MIT License, copyright 2026 Enricko Sistona / `riouou`).
3. Create `.gitignore` covering Python (`__pycache__/`, `.venv/`, `dist/`, `*.egg-info/`), `.pytest_cache/`, `.DS_Store`, and temporary test `.blend`/`.fbx` exports.
4. Create `pyproject.toml` using `hatchling`:
   - Dependencies: `typer>=0.12`, `rich>=13.0`, `pillow>=10.0`, `fastmcp>=2.0`
   - Dev dependencies: `pytest>=8.0`, `ruff>=0.6`
   - Entry points:
     - `meshvet = "meshvet.cli:app"`
     - `meshvet-mcp = "meshvet.mcp_server:main"`
5. Run `uv sync` and verify `uv run meshvet --help` executes cleanly.

### Phase 2: Engine Constraint Profiles
Create three JSON files in `src/meshvet/profiles/`:
1. **`roblox.json`**:
   - `max_triangles`: `10000`
   - `require_applied_scale`: `true`
   - `require_applied_rotation`: `true`
   - `require_uv_map`: `true`
   - `max_texture_px`: `1024`
   - `require_power_of_two_textures`: `true`
   - `default_export`: `"fbx"`
2. **`godot.json`**:
   - `max_triangles`: `50000`
   - `require_applied_scale`: `true`
   - `require_applied_rotation`: `true`
   - `require_uv_map`: `true`
   - `max_texture_px`: `2048`
   - `require_power_of_two_textures`: `false`
   - `default_export`: `"glb"`
3. **`threejs.json`**:
   - `max_triangles`: `25000`
   - `require_applied_scale`: `true`
   - `require_applied_rotation`: `true`
   - `require_uv_map`: `true`
   - `max_texture_px`: `2048`
   - `require_power_of_two_textures`: `true`
   - `default_export`: `"glb"`

### Phase 3: Core Validation & Auto-Fix Engine
1. **Implement `src/meshvet/worker.py`**:
   - Parse CLI args after `--`: `--input`, `--profile`, `--fix`, `--output`.
   - Load `.blend` via `bpy.ops.wm.open_mainfile`, or reset to an empty scene and import `.fbx`, `.glb`/`.gltf`, or `.obj`.
   - Run v0.1 mesh checks on every `MESH` object:
     - `unapplied_scale` (error): any axis deviates from `1.0` by `> 1e-4`.
     - `unapplied_rotation` (error): any Euler axis deviates from `0.0` by `> 1e-4`.
     - `triangle_budget` (error): triangulated polygon count exceeds `profile["max_triangles"]`.
     - `missing_uv` (warning): `len(obj.data.uv_layers) == 0`.
   - If `--fix` is enabled:
     - Select all mesh objects and apply rotation + scale (`bpy.ops.object.transform_apply(location=False, rotation=True, scale=True)`).
     - Export non-destructively to `--output` (or `<stem>_fixed.<ext>`).
     - Re-run inspection and return remaining issues + `fixes_applied` list.
   - Emit structured JSON between `MESHVET_JSON_START` and `MESHVET_JSON_END`.

2. **Implement `src/meshvet/runner.py`**:
   - `find_blender(override=None)`: Check explicit override → `BLENDER_PATH` env var → `shutil.which("blender")` → Windows `C:\Program Files\Blender Foundation\Blender *\blender.exe` (sorted descending for newest version) → macOS `/Applications/Blender.app/Contents/MacOS/Blender`.
   - `run_blender_check(...)`: Validate paths and engine profile, invoke subprocess, capture stdout/stderr, extract JSON between sentinel tags, and raise descriptive errors on failure.

3. **Implement `src/meshvet/sprites.py`**:
   - `validate_flipbook(image_path, rows, cols, max_px=1024)`:
     - `max_dimensions` (error): width or height exceeds `max_px`.
     - `power_of_two` (warning): width or height is not a power of two.
     - `grid_alignment` (error): width not divisible by `cols` or height not divisible by `rows`.
     - `frame_edge_bleed` (warning): for RGBA images, scan the 1px outer border of every grid cell; flag frame indices where opaque pixels (`alpha > 0`) touch cell edges.

### Phase 4: CLI & MCP Server
1. **Implement `src/meshvet/cli.py`**:
   - Commands:
     - `meshvet check <file> --engine roblox [--json] [--blender-path ...]` (exit code `1` if any `error` severity issue exists, `0` otherwise).
     - `meshvet fix <file> --engine roblox [--output ...] [--blender-path ...]`
     - `meshvet flipbook <image> --rows 4 --cols 4 [--max-px 1024] [--json]` (exit code `1` on errors).
   - Render clean `rich` tables for human output and raw JSON when `--json` is passed.
2. **Implement `src/meshvet/mcp_server.py`**:
   - Expose two `FastMCP("meshvet")` tools:
     - `validate_3d_asset(file_path: str, engine: str = "roblox", auto_fix: bool = False) -> dict`
     - `check_flipbook_sheet(image_path: str, rows: int = 4, cols: int = 4, max_px: int = 1024) -> dict`
   - Ensure `uv run meshvet-mcp` starts cleanly over stdio.

### Phase 5: Automated Testing (`tests/`)
1. **`tests/test_sprites.py`** (runs anywhere, no Blender needed):
   - Programmatically generate temporary PNGs with `Pillow` to test:
     - Clean 512x512 4x4 grid (0 issues).
     - Oversized 2048x2048 sheet (triggers `max_dimensions`).
     - Non-divisible 500x500 4x4 sheet (triggers `grid_alignment` + `power_of_two`).
     - RGBA sheet with opaque pixels on cell borders (triggers `frame_edge_bleed`).
2. **`tests/test_runner.py`** (skips gracefully if Blender is not installed, runs in CI):
   - Use a small inline Blender script in a pytest fixture to programmatically generate a broken `.blend` file (cube with scale `(2.5, 1.0, 1.0)`, rotation `(0.5, 0, 0)`, and UV layer removed).
   - Assert `run_blender_check(..., fix=False)` catches `unapplied_scale`, `unapplied_rotation`, and `missing_uv`.
   - Assert `run_blender_check(..., fix=True)` produces a `_fixed.blend` file with `unapplied_scale` and `unapplied_rotation` resolved.
3. **`tests/test_cli.py`**:
   - Use Typer's `CliRunner` to verify exit codes (`0` on pass, `1` on error) and `--json` output format.
4. Run `uv run pytest` and `uv run ruff check .` until everything passes with zero warnings.

### Phase 6: Documentation & CI/CD
1. **Write `README.md`**:
   - Clear one-liner description + badges (MIT License, PyPI version, CI status).
   - Quickstart (`pip install meshvet` / `uv tool install meshvet`).
   - CLI usage examples (`check`, `fix`, `flipbook`) with sample terminal output.
   - MCP server configuration snippet for Claude Code / Claude Desktop / Cursor.
   - Supported engine profiles table (`roblox`, `godot`, `threejs`).
2. **Create `.github/workflows/ci.yml`**:
   - Trigger on `push` and `pull_request` to `main`.
   - Install `uv`, Python 3.11, and headless Blender on `ubuntu-latest`.
   - Run `uv run ruff check .` and `uv run pytest -v`.

### Phase 7: Ship v0.1.0 to GitHub & PyPI
1. Create public empty repo `github.com/riouou/meshvet`.
2. Commit and push:
   ```powershell
   git add .
   git commit -m "feat: initial v0.1.0 release of meshvet CLI and MCP server"
   git branch -M main
   git remote add origin [https://github.com/riouou/meshvet.git](https://github.com/riouou/meshvet.git)
   git push -u origin main
   git tag v0.1.0
   git push origin v0.1.0
   ```
3. Build and publish to PyPI:
   ```powershell
   uv build
   uv publish --token pypi-YOUR_TOKEN_HERE
   ```
4. Verify installation in a fresh terminal: `uvx meshvet --help`.
5. Update `github.com/riouou/riouou` profile README to feature `meshvet` under **Selected Builds** and pin the repository.

### Phase 8: Post-Launch & v0.2 Roadmap (Before Applying to Claude for OSS)
1. Record a 20-second screen capture GIF showing `meshvet check` catching a broken Roblox/Godot export and `meshvet fix` resolving it; embed it at the top of `README.md`.
2. Share the demo in Blender, Godot, Three.js, and Roblox developer communities to gather real downloads, feedback, and external GitHub issues.
3. Ship `v0.2.0` based on real user feedback (e.g., flipbook auto-repacker with 2px gutter, bone-naming validation, reusable GitHub Action `action.yml`).