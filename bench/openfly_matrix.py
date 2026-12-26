"""Run in a disposable, unlocked macOS account only. Uses the real desktop."""
from pathlib import Path
import argparse
import json
import subprocess
import sys


def summary(runs):
    if set(runs) != set('ABC'):
        raise ValueError('Missing mode')
    names = [c['name'] for c in runs['A']['checks']]
    if not names or any([c['name'] for c in r['checks']] != names for r in runs.values()):
        raise ValueError('Different check sequences. Inspect individual logs before comparing.')
    for m in 'BC':
        if not runs[m]['stats']['checks'] or (m=='C' and not runs[m]['stats']['directed']):
            raise ValueError('Visual path unexercised in '+m)
    return dict(total=len(names),passed={m:sum(c['passed'] for c in r['checks']) for m,r in runs.items()},
                differences=[dict(index=i,name=name,outcomes=values) for i,name in enumerate(names)
                             if len(set((values:={m:r['checks'][i]['passed'] for m,r in runs.items()}).values()))>1])


if __name__=='__main__':
    p = argparse.ArgumentParser()
    p.add_argument('--openfly',type=Path,required=True)
    p.add_argument('--out',type=Path,required=True)
    p.add_argument('--order',choices=['ABC','BCA','CAB'],default='ABC')
    p.add_argument('--isolated-desktop',action='store_true',required=True)
    a = p.parse_args()
    if sys.platform!='darwin':
        p.error('macOS required')
    a.out.mkdir(mode=0o700,parents=True,exist_ok=False)
    runs = {}
    for mode in a.order:
        input('Reset the test desktop, then press Return for '+mode+' or Ctrl-C to stop. ')
        result = subprocess.run([sys.executable,Path(__file__).with_name('openfly_abc.py'),
                                 '--openfly',a.openfly,'--live',mode],capture_output=True,text=True)
        (a.out/(mode+'.log')).write_text(result.stdout+'\n'+result.stderr)
        rows = [json.loads(line) for line in result.stdout.splitlines() if line.startswith('{"mode":')]
        if not rows or rows[-1]['mode']!=mode:
            raise SystemExit('No report for '+mode+'; see local log')
        runs[mode]=rows[-1]
        runs[mode]['exit']=result.returncode
        (a.out/'runs.json').write_text(json.dumps(runs,indent=2))
    report = json.dumps(summary(runs),indent=2)
    (a.out/'summary.json').write_text(report)
    print(report)
    sys.exit(int(any(r['exit'] for r in runs.values())))
