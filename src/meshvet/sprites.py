from pathlib import Path

from PIL import Image


def _is_power_of_two(n: int) -> bool:
    return n > 0 and (n & (n - 1)) == 0


def validate_flipbook(image_path: str, rows: int, cols: int, max_px: int = 1024) -> dict:
    path = Path(image_path).resolve()
    if not path.exists():
        raise FileNotFoundError(f"Image not found: {path}")

    issues: list[dict] = []
    with Image.open(path) as img:
        w, h = img.size

        if w > max_px or h > max_px:
            issues.append({
                "rule": "max_dimensions",
                "severity": "error",
                "detail": f"Sheet is {w}x{h}px (exceeds {max_px}px ceiling)",
            })

        if not (_is_power_of_two(w) and _is_power_of_two(h)):
            issues.append({
                "rule": "power_of_two",
                "severity": "warning",
                "detail": f"Dimensions {w}x{h}px are not power-of-two",
            })

        if w % cols != 0 or h % rows != 0:
            issues.append({
                "rule": "grid_alignment",
                "severity": "error",
                "detail": f"{w}x{h}px does not divide evenly into {cols}x{rows} cells",
            })
        elif "A" in img.getbands():
            alpha = img.convert("RGBA").getchannel("A")
            cell_w, cell_h = w // cols, h // rows
            bleeding_frames: list[int] = []

            for r in range(rows):
                for c in range(cols):
                    x0, y0 = c * cell_w, r * cell_h
                    cell = alpha.crop((x0, y0, x0 + cell_w, y0 + cell_h))
                    px = cell.load()
                    top_bot = any(px[x, 0] > 0 or px[x, cell_h - 1] > 0 for x in range(cell_w))
                    left_right = any(px[0, y] > 0 or px[cell_w - 1, y] > 0 for y in range(cell_h))
                    if top_bot or left_right:
                        bleeding_frames.append(r * cols + c)

            if bleeding_frames:
                issues.append({
                    "rule": "frame_edge_bleed",
                    "severity": "warning",
                    "detail": f"Opaque pixels touch cell borders on frames: {bleeding_frames[:8]}",
                })

    return {
        "file": str(path),
        "dimensions": [w, h],
        "grid": f"{cols}x{rows}",
        "issue_count": len(issues),
        "issues": issues,
    }
