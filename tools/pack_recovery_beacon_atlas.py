"""Pack an authored transparent 4×4 module sheet into runtime WebP tiles."""
import argparse
from hashlib import sha256
import json
from pathlib import Path

from PIL import Image

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "client/assets/ui/module-candidates-v1"
FRAME_SIZE = 256
MAX_SILHOUETTE = 238
FOOT_Y = 246
BODY_WIDTH_SCALE = 1.10


def pack(source, *, module_id="recovery_beacon", width_scale=BODY_WIDTH_SCALE, first_view=0,
         socket_fit=None, generator="pack_recovery_beacon_atlas.py", view_order=None,
         muzzle_points=None, icon_heading="y02", trial=False, recoil_split=False, asset_folder="",
         frame_size=FRAME_SIZE, ready_art=None):
    art = Image.open(source).convert("RGBA")
    if min(art.size) / max(art.size) < .95 or art.getchannel("A").getextrema() != (0, 255):
        raise ValueError("Expected a nearly square, transparent 4×4 atlas")
    columns = [round(i * art.width / 4) for i in range(5)]
    rows = [round(i * art.height / 4) for i in range(5)]
    tiles = []
    view_order = tuple((index + first_view) % 16 for index in range(16)) if view_order is None else view_order
    if sorted(view_order) != list(range(16)) or muzzle_points is not None and len(muzzle_points) != 16:
        raise ValueError("Expected a complete sixteen-heading registration")
    for index, cell in enumerate(view_order):
        row, col = divmod(cell, 4)
        tile = art.crop((columns[col], rows[row], columns[col + 1], rows[row + 1]))
        box = tile.getchannel("A").point(lambda alpha: 255 if alpha > 8 else 0).getbbox()
        if box is None or min(box[2] - box[0], box[3] - box[1]) < art.width / 4 * .45:
            raise ValueError(f"Missing direction {index}")
        tiles.append((tile, box))

    # A wider chassis reads at the same size as the other tactical modules.
    # Keep one proportional fit and one floor line across the sixteen headings.
    pixel_scale = frame_size / FRAME_SIZE
    foot_y = round(FOOT_Y * pixel_scale)
    scale = MAX_SILHOUETTE * pixel_scale / max(
        max((right - left) * width_scale, bottom - top)
        for _, (left, top, right, bottom) in tiles
    )
    output = OUT / asset_folder
    output.mkdir(exist_ok=True)
    heads, frames = {}, []
    ready_frames = []
    if ready_art is not None and (ready_art.size != art.size or ready_art.mode != 'RGBA'):
        raise ValueError("Ready drawings require the same registered sheet")
    for index, (tile, box) in enumerate(tiles):
        inset_left, inset_top, right, bottom = box
        width = round((right - inset_left) * scale * width_scale)
        height = round((bottom - inset_top) * scale)
        left, top = (frame_size - width) // 2, foot_y - height
        frame = Image.new("RGBA", (frame_size, frame_size))
        frame.paste(tile.crop(box).resize((width, height), Image.Resampling.LANCZOS), (left, top))
        name = f"{module_id}-y{index:02}.webp"
        path = output / name
        frame.save(path, lossless=True)
        key = f"y{index:02}"
        digest = sha256(path.read_bytes()).hexdigest()
        frames.append({"id": key, "angle_deg": index * 22.5,
                       "file": path.relative_to(OUT).as_posix(), "sha256": digest})
        muzzle_x, muzzle_y = (.5, .36) if muzzle_points is None else muzzle_points[index]
        emitter_x = left + (tile.width * muzzle_x - inset_left) * width / (right - inset_left)
        emitter_y = top + (tile.height * muzzle_y - inset_top) * height / (bottom - inset_top)
        heads[key] = {"src": path.relative_to(ROOT / "client").as_posix(), "left": 0, "top": 0, "size": 1,
                      "emitter": {"x": round(emitter_x / frame_size, 5), "y": round(emitter_y / frame_size, 5)}}
        if ready_art is not None:
            row, col = divmod(view_order[index], 4)
            ready_tile = ready_art.crop((columns[col], rows[row], columns[col + 1], rows[row + 1]))
            ready_frame = Image.new("RGBA", frame.size)
            ready_frame.paste(ready_tile.crop(box).resize((width, height), Image.Resampling.LANCZOS), (left, top))
            ready_path = output / f"{module_id}-{key}-ready.webp"
            ready_frame.save(ready_path, lossless=True)
            heads[key + "-ready"] = {**heads[key], "src": ready_path.relative_to(ROOT / "client").as_posix()}
            ready_frames.append({"id": key, "file": ready_path.relative_to(OUT).as_posix(),
                                 "sha256": sha256(ready_path.read_bytes()).hexdigest()})
    if len({row["sha256"] for row in frames}) != 16:
        raise ValueError("Atlas requires sixteen distinct yaw tiles")
    (OUT / f"{module_id}-directions.json").write_text(json.dumps({
        "module_id": module_id, "source_sha256": sha256(source.read_bytes()).hexdigest(), "frames": frames,
        **({"ready_frames": ready_frames} if ready_frames else {}),
    }, indent=2) + "\n", encoding="utf-8")
    registry = {"kind": "layered", "icon": heads[icon_heading]["src"],
                "socketFit": socket_fit or {"left": -.02, "top": 0, "size": 1.04},
                "heads": heads}
    if recoil_split:
        registry["recoilSplit"] = True
    file_name = module_id.replace("_", "-") + "-art-data.js"
    gate = "" if trial else f'  if (!root.GRIDSHARD_CANON_MODULES?.some(module => module.id === "{module_id}")) return;\n'
    (ROOT / "client/src/battle" / file_name).write_text(
        f"// Generated by tools/{generator}.\n(function(root){{\n"
        + gate
        + f"  root.GridshardModuleLayerData = Object.freeze({{...root.GridshardModuleLayerData, {module_id}: "
        + json.dumps(registry, indent=2) + "});\n})(globalThis);\n", encoding="utf-8")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path)
    pack(parser.parse_args().source)
