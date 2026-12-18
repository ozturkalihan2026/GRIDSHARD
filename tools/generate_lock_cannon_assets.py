"""Assemble the original-design turntable and its matching rear-left drawings."""
from statistics import median

from PIL import Image

from pack_recovery_beacon_atlas import ROOT, pack


ATLAS_DIR = ROOT / 'native-assets/module-atlases'
SOURCE = ATLAS_DIR / 'lock-cannon.png'
CELL = 512
BASELINE = 475
HEIGHT = 380
# The original sheet turns counterclockwise from its first profile. The
# matching rear-left strip is in ground-yaw order and replaces y09–y11.
MAIN_CELLS = (8, 7, 6, 5, 4, 3, 2, 1, 0, None, None, None, 12, 11, 10, 9)
LENS_POINTS = (
    (.733, .401), (.675, .394), (.665, .442), (.608, .427),
    (.498, .433), (.458, .463), (.398, .459), (.357, .437),
    (.310, .466), (.281, .385), (.278, .360), (.285, .335),
    (.517, .235), (.732, .273), (.751, .346), (.760, .397),
)


def registered_tiles(source, columns, rows):
    sheet = Image.open(source).convert('RGBA')
    tiles = []
    for index in range(columns * rows):
        row, col = divmod(index, columns)
        tile = sheet.crop((
            round(col * sheet.width / columns), round(row * sheet.height / rows),
            round((col + 1) * sheet.width / columns), round((row + 1) * sheet.height / rows),
        ))
        bounds = tile.getchannel('A').point(lambda opacity: 255 if opacity >= 12 else 0).getbbox()
        if not bounds or bounds[2] - bounds[0] < tile.width * .35:
            raise ValueError(f'Incomplete art tile {index} in {source.name}')
        tiles.append((tile, bounds))
    scale = HEIGHT / median(bottom - top for _, (_, top, _, bottom) in tiles)
    return tiles, scale


def assemble():
    main, main_scale = registered_tiles(ATLAS_DIR / 'lock-cannon-turnaround.png', 4, 4)
    rear, rear_scale = registered_tiles(ATLAS_DIR / 'lock-cannon-rear-left.png', 3, 1)
    atlas = Image.new('RGBA', (CELL * 4, CELL * 4))
    emitters = []
    for index, (main_cell, (lens_x, lens_y)) in enumerate(zip(MAIN_CELLS, LENS_POINTS)):
        (tile, bounds), scale = (rear[index - 9], rear_scale) if main_cell is None else (main[main_cell], main_scale)
        left, top, right, bottom = bounds
        width, height = round((right - left) * scale), round((bottom - top) * scale)
        x, y = (CELL - width) // 2, BASELINE - height
        if min(x, y) < 8 or x + width >= CELL - 8:
            raise ValueError(f'Direction {index} exceeds its cell')
        row, col = divmod(index, 4)
        artwork = tile.crop(bounds).resize((width, height), Image.Resampling.LANCZOS)
        atlas.paste(artwork, (col * CELL + x, row * CELL + y))
        emitters.append(((x + (lens_x * tile.width - left) * width / (right - left)) / CELL,
                         (y + (lens_y * tile.height - top) * height / (bottom - top)) / CELL))
    atlas.save(SOURCE, optimize=True)
    return emitters


if __name__ == '__main__':
    pack(SOURCE, module_id='lock_cannon', width_scale=1.,
         socket_fit={'left': .01, 'top': .0583, 'size': .98},
         muzzle_points=assemble(), trial=True, recoil_split=True, icon_heading='y06',
         asset_folder='lock-cannon-graphite-v2', frame_size=384,
         generator='generate_lock_cannon_assets.py')
