"""Conservative binary rollback compatibility; never restores or edits data."""
from hashlib import sha256
from pathlib import Path
import re

ROOT=Path(__file__).resolve().parents[2]

def compiled_contract():
    from .version import VERSION
    from .cosmetic_releases import REGISTRY
    from .game.catalog import BASIC_MODULE_DEFINITIONS
    from .product_analytics import EVENT_DIMENSIONS
    # This is a compiled capability declaration, not a runtime enable flag.
    # Locked future cosmetics are conservatively retained too: an emergency
    # rollback must not depend on guessing whether an item was ever granted.
    return {'schema_version':1,'build_version':VERSION,'intended_release':'2.5.0',
        'readable_module_ids':sorted(BASIC_MODULE_DEFINITIONS),
        'readable_cosmetic_ids':sorted(REGISTRY.items),
        'reward_snapshot_versions':[1],'reward_kinds':['choice','fixed','random'],
        'analytics_event_types':sorted(EVENT_DIMENSIONS),
        'migrations':{p.name:sha256(p.read_bytes()).hexdigest() for p in sorted((ROOT/'server/migrations').glob('*.sql'))},
        'source_hashes':{str(p.relative_to(ROOT)).replace('\\','/'):sha256(p.read_bytes().replace(b'\r\n',b'\n')).hexdigest()
            for p in sorted((ROOT/'server/app').rglob('*.py'))}}

def checked(value):
    keys={'schema_version','build_version','intended_release','readable_module_ids','readable_cosmetic_ids',
          'reward_snapshot_versions','reward_kinds','analytics_event_types','migrations','source_hashes'}
    if not isinstance(value,dict) or set(value)!=keys or value['schema_version']!=1:raise ValueError('Missing compiled target contract')
    for key in ('build_version','intended_release'):
        if not isinstance(value[key],str) or not re.fullmatch(r'\d+\.\d+\.\d+',value[key]):raise ValueError('Invalid build version')
    for key in ('readable_module_ids','readable_cosmetic_ids','reward_kinds','analytics_event_types'):
        entries=value[key]
        if not isinstance(entries,list) or len(entries)!=len(set(entries)) or any(not isinstance(v,str) or not re.fullmatch('[a-z0-9_]+',v) for v in entries):
            raise ValueError('Invalid compiled capability')
    if not isinstance(value['reward_snapshot_versions'],list) or not value['reward_snapshot_versions'] or any(type(v)is not int or v<1 for v in value['reward_snapshot_versions']):raise ValueError('Missing snapshot decoder versions')
    for key in ('migrations','source_hashes'):
        if not isinstance(value[key],dict) or not value[key] or any(not isinstance(v,str) or not re.fullmatch('[a-f0-9]{64}',v) for v in value[key].values()):
            raise ValueError('Missing source provenance')
    return value

def rollback_report(current,target):
    current=checked(current);target=checked(target);issues=[]
    for key in ('readable_module_ids','readable_cosmetic_ids','reward_snapshot_versions','reward_kinds','analytics_event_types'):
        missing=sorted(set(current[key])-set(target[key]))
        if missing:issues.append({'capability':key,'missing':missing})
    for name,digest in current['migrations'].items():
        if target['migrations'].get(name)!=digest:issues.append({'capability':'immutable_migration','name':name})
    return {'schema_version':1,'current_build':current['build_version'],'target_build':target['build_version'],
        'compatible':not issues,'issues':issues,'automatic_restore':False,'delete_or_reset_data':False,
        'action':'review_and_smoke_test_target' if not issues else 'pause_new_admissions_and_roll_forward',
        'earned_rights_must_remain_claimable':True}
