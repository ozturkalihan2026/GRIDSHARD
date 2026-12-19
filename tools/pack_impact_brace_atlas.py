"""Register the Impact Brace turntable with the standard battle sprite fit."""
from pack_recovery_beacon_atlas import ROOT, pack


if __name__ == '__main__':
    pack(ROOT / 'native-assets/module-atlases/impact-brace.png',
         module_id='impact_brace', width_scale=1, frame_size=384,
         socket_fit={'left': .01, 'top': .0583, 'size': .98},
         icon_heading='y10', trial=True, asset_folder='impact-brace',
         generator='pack_impact_brace_atlas.py')
