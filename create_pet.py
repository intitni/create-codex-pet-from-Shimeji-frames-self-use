#!/usr/bin/env python3
"""Build a Codex pet package from per-frame image paths in a JSON config.

The output atlas is fixed to the Codex pet format:
8 columns x 9 rows, with 192x208 cells, for a 1536x1872 spritesheet.
"""

from __future__ import annotations

import argparse
import json
import re
from pathlib import Path
from typing import Any

from PIL import Image


CELL_WIDTH = 192
CELL_HEIGHT = 208
COLUMNS = 8
ROWS = 9
ATLAS_WIDTH = CELL_WIDTH * COLUMNS
ATLAS_HEIGHT = CELL_HEIGHT * ROWS

ROW_SPECS = [
    ("idle", 0, 6),
    ("running-right", 1, 8),
    ("running-left", 2, 8),
    ("waving", 3, 4),
    ("jumping", 4, 5),
    ("failed", 5, 8),
    ("waiting", 6, 6),
    ("running", 7, 6),
    ("review", 8, 6),
]


def parse_padding(config: dict[str, Any]) -> tuple[int, int]:
    value = config.get("padding", 0)
    if isinstance(value, int):
        padding_x = padding_y = value
    elif isinstance(value, dict):
        raw_x = value.get("x", 0)
        raw_y = value.get("y", 0)
        if not isinstance(raw_x, int) or not isinstance(raw_y, int):
            raise SystemExit("padding.x and padding.y must be integers")
        padding_x = raw_x
        padding_y = raw_y
    else:
        raise SystemExit("padding must be an integer or an object like {\"x\": 12, \"y\": 16}")

    if padding_x < 0 or padding_y < 0:
        raise SystemExit("padding cannot be negative")
    if padding_x * 2 >= CELL_WIDTH or padding_y * 2 >= CELL_HEIGHT:
        raise SystemExit(
            f"padding is too large for a {CELL_WIDTH}x{CELL_HEIGHT} cell"
        )
    return padding_x, padding_y


def slugify(value: str) -> str:
    value = value.strip().lower()
    value = re.sub(r"[^a-z0-9]+", "-", value)
    value = re.sub(r"-{2,}", "-", value)
    return value.strip("-")


def load_config(path: Path) -> dict[str, Any]:
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except json.JSONDecodeError as exc:
        raise SystemExit(f"invalid JSON in {path}: {exc}") from exc
    if not isinstance(data, dict):
        raise SystemExit("config must be a JSON object")
    return data


def required_text(config: dict[str, Any], key: str) -> str:
    value = config.get(key)
    if not isinstance(value, str) or not value.strip():
        raise SystemExit(f"config must include non-empty string field: {key}")
    return value.strip()


def resolve_frame_path(raw_path: str, script_dir: Path) -> Path:
    if not isinstance(raw_path, str) or not raw_path.strip():
        raise SystemExit("frame paths must be non-empty strings")

    # JSON configs may be authored on Windows or macOS. Treat both separators
    # as relative path separators when the path is not absolute.
    normalized = raw_path.replace("\\", "/")
    path = Path(normalized).expanduser()
    if not path.is_absolute():
        path = script_dir / path
    return path.resolve()


def validate_rows(config: dict[str, Any], script_dir: Path) -> dict[str, list[Path]]:
    rows: dict[str, list[Path]] = {}
    for state, _row_index, expected_count in ROW_SPECS:
        value = config.get(state)
        if not isinstance(value, list):
            raise SystemExit(f"config field {state!r} must be an array of frame paths")
        if len(value) != expected_count:
            raise SystemExit(
                f"{state!r} requires exactly {expected_count} frames, got {len(value)}"
            )

        paths = [resolve_frame_path(item, script_dir) for item in value]
        missing = [str(path) for path in paths if not path.is_file()]
        if missing:
            raise SystemExit(f"{state!r} contains missing frame file(s): {missing}")
        rows[state] = paths
    return rows


def load_frame(path: Path) -> Image.Image:
    try:
        with Image.open(path) as opened:
            return opened.convert("RGBA")
    except Exception as exc:  # noqa: BLE001
        raise SystemExit(f"could not open frame {path}: {exc}") from exc


def fit_frame(frame: Image.Image, padding: tuple[int, int]) -> Image.Image:
    padding_x, padding_y = padding
    target_width = CELL_WIDTH - padding_x * 2
    target_height = CELL_HEIGHT - padding_y * 2

    scale = min(target_width / frame.width, target_height / frame.height)
    resized_width = max(1, round(frame.width * scale))
    resized_height = max(1, round(frame.height * scale))
    fitted = frame.resize((resized_width, resized_height), Image.Resampling.LANCZOS)

    cell = Image.new("RGBA", (CELL_WIDTH, CELL_HEIGHT), (0, 0, 0, 0))
    left = padding_x + (target_width - fitted.width) // 2
    top = padding_y + (target_height - fitted.height) // 2
    cell.alpha_composite(fitted, (left, top))
    return cell


def compose_atlas(rows: dict[str, list[Path]], padding: tuple[int, int]) -> Image.Image:
    atlas = Image.new("RGBA", (ATLAS_WIDTH, ATLAS_HEIGHT), (0, 0, 0, 0))
    for state, row_index, expected_count in ROW_SPECS:
        for column_index, frame_path in enumerate(rows[state][:expected_count]):
            frame = fit_frame(load_frame(frame_path), padding)
            left = column_index * CELL_WIDTH
            top = row_index * CELL_HEIGHT
            atlas.alpha_composite(frame, (left, top))
    return atlas


def write_pet_json(config: dict[str, Any], output_dir: Path) -> None:
    pet_id = required_text(config, "id")
    display_name = required_text(config, "displayName")
    description = required_text(config, "description")

    if not slugify(pet_id):
        raise SystemExit("id must contain at least one ASCII letter or digit")

    manifest = {
        "id": pet_id,
        "displayName": display_name,
        "description": description,
        "spritesheetPath": "spritesheet.webp",
    }
    text = json.dumps(manifest, ensure_ascii=False, indent=2) + "\n"
    (output_dir / "pet.json").write_text(text, encoding="utf-8")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("config", help="UTF-8 JSON configuration file")
    parser.add_argument(
        "--output-dir",
        default="dist",
        help="Output directory, relative to this script unless absolute. Default: dist",
    )
    args = parser.parse_args()

    script_dir = Path(__file__).resolve().parent
    config_path = resolve_frame_path(args.config, script_dir)
    output_dir = resolve_frame_path(args.output_dir, script_dir)

    config = load_config(config_path)
    rows = validate_rows(config, script_dir)
    padding = parse_padding(config)

    output_dir.mkdir(parents=True, exist_ok=True)
    atlas = compose_atlas(rows, padding)
    atlas.save(output_dir / "spritesheet.webp", format="WEBP", lossless=True, quality=100, method=6)
    write_pet_json(config, output_dir)

    print(json.dumps({
        "ok": True,
        "spritesheet": str(output_dir / "spritesheet.webp"),
        "pet_json": str(output_dir / "pet.json"),
        "atlas": {
            "width": ATLAS_WIDTH,
            "height": ATLAS_HEIGHT,
            "cellWidth": CELL_WIDTH,
            "cellHeight": CELL_HEIGHT,
            "paddingX": padding[0],
            "paddingY": padding[1],
        },
    }, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
