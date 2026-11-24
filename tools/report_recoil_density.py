"""Persist bounded-presentation evidence; this never approves a release."""
import argparse
import hashlib
import json
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]
OUTPUT=ROOT/'docs/planning/recoil-cannon-density-v1.json'
HUMAN_ARCHIVE=ROOT/'docs/planning/recoil-cannon-human-acceptance-20261118.json'
WEBKIT_MOTION=ROOT/'docs/planning/qa250-webkit-motion-observation.json'
PROJECTS=('desktop-chromium','android-chrome-emulated','iphone-safari-emulated')
SOURCES=('client/src/app.js','client/src/module-device-art.js','client/src/battle/module-motion.js','client/src/battle/graphics-tier.js',
         'client/src/module-layers-v15.css','client/src/battle/module-vfx.js',
         'client/src/battle/module-fx-canvas.js','client/src/gridshard-audio.js',
         'tools/recoil_cannon_browser_fixture.py','e2e/recoil-density-audit.js',
         'e2e/recoil-cannon-battle.spec.js')
LIMITS=dict(parts=520,rings=64,beams=48,shots=96,arcs=64,timers=1024)
HUMAN_SOURCES=('client/src/module-device-art.js','client/src/battle/module-motion.js',
               'client/src/module-layers-v15.css','client/src/gridshard-audio.js')


def hashes(paths):
    return {p:hashlib.sha256((ROOT/p).read_bytes().replace(b'\r\n',b'\n')).hexdigest() for p in paths}


def validate_case(case):
    busy=case['busy'];cleared=case['cleared'];p=busy['peaks'];g=busy['geometry']
    if (g['cards'],g['recoil'],g['healthBars'])!=(30,12,30):
        raise ValueError('Dense scene did not contain the accepted population')
    if not g['imagesLoaded'] or not g['bodyFits'] or g['canvases']>1:
        raise ValueError('Dense scene art/geometry failed')
    for key,cap in {**LIMITS,'effects':24,'actions':30,'routineStartsInWindow':3}.items():
        if p.get(key,0)>cap:raise ValueError(f'Presentation cap exceeded: {key}')
    if busy['rigReads'] or busy['candidateSoundAttempts']<1:
        raise ValueError('Unexpected per-rig layout reads or missing sound path')
    c=cleared['current'];queues=c['canvasQueues']
    if c['effects'] or c['strikes'] or c['actions'] or not c['coreIdleOnly']:
        raise ValueError('Attack presentation did not drain')
    if queues.get('parts',0)>30 or any(v for k,v in queues.items() if k!='parts'):
        raise ValueError('Non-idle canvas queues remained')


def validate_motion(motion):
    if motion['quality']!='yuksek' or motion['reduced'] or motion['hidden']:
        raise ValueError('Motion sample was not a visible explicit-high session')
    zero={'none','0px','0px 0px','0% 0%'}
    if not any(s['phase']=='work' and s['translate'] not in zero for s in motion['samples']):
        raise ValueError('No moving recoil sled was observed')
    if any(s['pedestal'] not in zero for s in motion['samples']):
        raise ValueError('The cannon pedestal moved')


def validate_failed_motion(attempt):
    # Preserve a failed gate instead of reusing an earlier successful capture.
    if (attempt['origin']!='windows_playwright_webkit' or attempt['status']!='failed'
        or attempt['project']!='iphone-safari-emulated'
        or attempt['reason']!='no_moving_sled_observed'
        or attempt['performance_accepted'] is not False or attempt['release_accepted'] is not False
        or attempt['source_sha256']!=hashes(SOURCES)):
        raise ValueError('Invalid or stale failed motion observation')
    motion=attempt['motion'];samples=motion['samples'];zero={'none','0px','0px 0px','0% 0%'}
    if (motion['quality']!='yuksek' or motion['reduced'] or motion['hidden'] or not samples
        or any(s['pedestal'] not in zero for s in samples)
        or any(s['translate'] not in zero for s in samples)
        or attempt['observed_frames']!=len(samples) or attempt['observation_ms']!=samples[-1]['at']):
        raise ValueError('Failed motion observation does not describe the actual capture')


def current_failed_motion():
    current_sources = hashes(SOURCES)
    for path in sorted(WEBKIT_MOTION.parent.glob('qa250-webkit-motion-observation*.json'), reverse=True):
        attempt = json.loads(path.read_text(encoding='utf-8'))
        if attempt['source_sha256'] == current_sources:
            validate_failed_motion(attempt)
            return path.relative_to(ROOT).as_posix(), attempt['motion']
    return None


def validate(report):
    if report['release_accepted'] or report['human_balance_accepted'] or report['packaged_native_accepted']:
        raise ValueError('Presentation evidence cannot grant the remaining release gates')
    if set(report['browser'])!=set(PROJECTS):raise ValueError('Incomplete browser matrix')
    # A known later failure cannot be bypassed by changing only a status label.
    failure=current_failed_motion()
    if failure and report['browser']['iphone-safari-emulated']['motion_status']!='failed':
        raise ValueError('Known failed motion gate cannot be relabelled as passed')
    for name,row in report['browser'].items():
        validate_case(row['density'])
        if row['motion_status']=='passed':
            validate_motion(row['motion'])
        elif row['motion_status']=='failed' and name=='iphone-safari-emulated':
            if failure != (row.get('failed_motion_evidence'), row['motion']):
                raise ValueError('Failed motion capture was replaced or concealed')
        else:raise ValueError('Unknown motion status')
    accepted=all(row['motion_status']=='passed' for row in report['browser'].values())
    if report['browser_motion_accepted'] is not accepted:
        raise ValueError('A failed browser motion gate cannot be marked accepted')
    validate_case(report['physical_density_baseline'])
    validate_motion(report['physical_motion'])
    archived=json.loads(HUMAN_ARCHIVE.read_text(encoding='utf-8'))
    if report['human_acceptance']!=archived:
        raise ValueError('Human directions/sound acceptance belongs to an earlier presentation revision')
    matches=archived['render_source_hashes']==hashes(HUMAN_SOURCES)
    if report.get('human_acceptance_current_source_match') is not matches:
        raise ValueError('Historical approval cannot be relabelled as a current presentation review')
    expected=hashes(SOURCES)
    if report['current_browser_source_hashes']!=expected:raise ValueError('Presentation evidence is stale')


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--write',action='store_true');args=parser.parse_args()
    if args.write:
        read=lambda name:json.loads((ROOT/'qa_reports'/name).read_text(encoding='utf-8'))
        # User confirmation is immutable historical evidence. A new music or
        # rendering revision must never receive a freshly invented confirmation.
        human=json.loads(HUMAN_ARCHIVE.read_text(encoding='utf-8'))
        browser={}
        failure=current_failed_motion()
        for project in PROJECTS:
            density=read(f'card01-dense-{project}.json')
            if project=='iphone-safari-emulated' and failure:
                evidence,motion=failure
                browser[project]=dict(density=density,motion=motion,motion_status='failed',
                                      failed_motion_evidence=evidence)
            else:
                browser[project]=dict(density=density,motion=read(f'card01-motion-{project}.json'),
                                      motion_status='passed')
        report=dict(schema_version=3,release='2.5.0',release_accepted=False,
            human_balance_accepted=False,packaged_native_accepted=False,
            browser=browser,browser_motion_accepted=all(row['motion_status']=='passed' for row in browser.values()),
            physical_density_baseline=read('card01-dense-physical-chrome.json'),
            physical_density_scope='Physical Android Chrome before the final visual stroke/duration adjustment; not packaged-native or a post-adjustment performance guarantee.',
            physical_motion=read('card01-phone-motion.json'),
            human_acceptance=human,
            human_acceptance_current_source_match=human['render_source_hashes']==hashes(HUMAN_SOURCES),
            timing_scope='Method and frame timings are observations of the QA host, not a guaranteed FPS budget.',
            current_browser_source_hashes=hashes(SOURCES))
        validate(report)
        OUTPUT.write_text(json.dumps(report,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
    else:
        validate(json.loads(OUTPUT.read_text(encoding='utf-8')))
    print('CARD-01 evidence verified; browser_motion_accepted='+str(json.loads(OUTPUT.read_text(encoding='utf-8'))['browser_motion_accepted'])+'; publication and native/balance gates remain closed')


if __name__=='__main__':main()
