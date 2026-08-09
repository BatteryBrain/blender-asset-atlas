"""Build 5x4 contact-sheet navigation pages and tile-map JSON sidecars.

Run:
  blender --background --factory-startup --python blender/contact_sheets.py -- index.json atlas_root output_dir [source]
"""
import json
import sys
from collections import defaultdict
from pathlib import Path
import bpy

COLS, ROWS, TILE = 5, 4, 240
WIDTH, HEIGHT = COLS * TILE, ROWS * TILE

def copy_preview(canvas, column, row, path):
    image = bpy.data.images.load(str(path))
    try:
        source_w, source_h = image.size
        source = list(image.pixels)
        scale = min(TILE / source_w, TILE / source_h)
        draw_w, draw_h = max(1, int(source_w * scale)), max(1, int(source_h * scale))
        offset_x, offset_y = column * TILE + (TILE - draw_w) // 2, row * TILE + (TILE - draw_h) // 2
        for y in range(draw_h):
            source_y = source_h - 1 - min(source_h - 1, int(y / scale))
            for x in range(draw_w):
                source_x = min(source_w - 1, int(x / scale))
                source_index = (source_y * source_w + source_x) * 4
                target_index = ((offset_y + y) * WIDTH + offset_x + x) * 4
                canvas[target_index:target_index + 4] = source[source_index:source_index + 4]
    finally:
        bpy.data.images.remove(image)

def save_page(records, group, page, atlas_root, output_dir):
    canvas = [0.92, 0.92, 0.92, 1.0] * (WIDTH * HEIGHT)
    tiles = []
    for index, record in enumerate(records):
        row, column = divmod(index, COLS)
        preview = record.get("preview_path")
        if record["result"] == "SUCCESS" and preview and (atlas_root / preview).is_file():
            copy_preview(canvas, column, row, atlas_root / preview)
        else:
            color = (0.36, 0.39, 0.43, 1.0) if record["result"] == "EXCLUDED" else (0.55, 0.24, 0.22, 1.0)
            for y in range(row * TILE, (row + 1) * TILE):
                for x in range(column * TILE, (column + 1) * TILE):
                    start = (y * WIDTH + x) * 4
                    canvas[start:start + 4] = color
        tiles.append({"tile_index": index, "atlas_asset_id": record["atlas_asset_id"],
                      "asset_name": record["asset_name"], "result": record["result"]})
    flipped = [0.0] * len(canvas)
    stride = WIDTH * 4
    for y in range(HEIGHT):
        flipped[(HEIGHT - y - 1) * stride:(HEIGHT - y) * stride] = canvas[y * stride:(y + 1) * stride]
    safe_group = "".join(char if char.isalnum() or char in "-_" else "_" for char in group)
    path = output_dir / f"{safe_group}_page_{page:03d}.png"
    output = bpy.data.images.new(path.stem, width=WIDTH, height=HEIGHT, alpha=False)
    output.pixels = flipped
    output.filepath_raw = str(path)
    output.file_format = "PNG"
    output.save()
    bpy.data.images.remove(output)
    path.with_suffix(".tiles.json").write_text(json.dumps({"group": group, "page": page, "tiles": tiles}, indent=2) + "\n")

def main():
    args = sys.argv[sys.argv.index("--") + 1:]
    index_path, atlas_root, output_dir = map(Path, args[:3])
    group_field = args[3] if len(args) > 3 else "source"
    records = json.loads(index_path.read_text(encoding="utf-8-sig"))["records"]
    groups = defaultdict(list)
    for record in records:
        if record["result"] != "PENDING":
            groups[record.get(group_field) or "unknown"].append(record)
    output_dir.mkdir(parents=True, exist_ok=True)
    for group, rows in sorted(groups.items()):
        rows.sort(key=lambda row: (row["asset_type"], row["asset_name"].casefold()))
        for page, start in enumerate(range(0, len(rows), COLS * ROWS), 1):
            save_page(rows[start:start + COLS * ROWS], group, page, atlas_root, output_dir)

if __name__ == "__main__":
    main()

