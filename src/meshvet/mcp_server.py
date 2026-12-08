from fastmcp import FastMCP

from meshvet.runner import run_blender_check
from meshvet.sprites import validate_flipbook

mcp = FastMCP("meshvet")


@mcp.tool
def validate_3d_asset(file_path: str, engine: str = "roblox", auto_fix: bool = False) -> dict:
    """Validate (and optionally auto-fix) a .blend, .fbx, .glb, or .obj file against an engine profile."""
    return run_blender_check(file_path=file_path, engine=engine, fix=auto_fix)


@mcp.tool
def check_flipbook_sheet(image_path: str, rows: int = 4, cols: int = 4, max_px: int = 1024) -> dict:
    """Check a VFX flipbook PNG for grid alignment, power-of-two sizing, and frame-edge alpha bleed."""
    return validate_flipbook(image_path=image_path, rows=rows, cols=cols, max_px=max_px)


def main() -> None:
    mcp.run()


if __name__ == "__main__":
    main()
