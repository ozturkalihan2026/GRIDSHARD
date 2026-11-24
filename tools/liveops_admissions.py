"""Operator-local atomic admission controls. No remote shell, SQL or restore."""
import argparse
import json
from pathlib import Path
import sys
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT/'server'))
from app.liveops_control import SOURCES,read_control,write_control

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--runtime-dir',type=Path,required=True)
    p.add_argument('--pause',action='append',choices=sorted(SOURCES),default=[])
    p.add_argument('--resume',action='append',choices=sorted(SOURCES),default=[])
    p.add_argument('--reason',choices=('manual_stop','rollback_review','incident'),default='manual_stop')
    p.add_argument('--replace-corrupt',action='store_true');args=p.parse_args()
    if not args.runtime_dir.is_absolute():p.error('runtime-dir must be absolute')
    result=write_control(args.runtime_dir,pause=args.pause,resume=args.resume,reason=args.reason,replace_corrupt=args.replace_corrupt) if args.pause or args.resume else read_control(args.runtime_dir/'liveops_admission_pauses.json')
    print(json.dumps(result,indent=2))
