# meshvet

Cross-engine 3D asset & VFX flipbook linter with an MCP bridge for Blender.

```bash
uv run meshvet check path/to/character.fbx --engine roblox
uv run meshvet fix path/to/character.fbx --engine roblox
uv run meshvet flipbook path/to/spark_sheet.png --rows 4 --cols 4
uv run meshvet-mcp
```

Engines: `roblox`, `godot`, `threejs`. Blender is found via `--blender-path`, `BLENDER_PATH`, `PATH`, or the default install location.
