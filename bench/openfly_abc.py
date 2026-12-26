"""Matched ZeroDive visual checks. See OPENFLY.md for scope and setup."""
import argparse
import ast
import ctypes as ct
import json
from pathlib import Path
import re
import platform
import subprocess
import sys
import time
import tempfile
import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
FLY = 'dc157e734c45db40f01ade90a799ff16ba557b5f'
ZERO = 'fd49900bae29a22d4605daefb2f3320e42738804'


def native(repo, tmp):
    source = subprocess.check_output(['git','-C',repo,'show',FLY+':Sources/OpenFly/OpenFly.swift'])
    swift = tmp/'OpenFly.swift'
    swift.write_bytes(source + b"""
private var detector: Eyes?
@_cdecl("abc_reset") public func resetABC(_ w: Int32, _ h: Int32) {
    detector = Eyes(Int(w), Int(h))
}
@_cdecl("abc_scan") public func scanABC(_ base: UnsafePointer<UInt8>, _ bytes: Int32, _ t: Double) -> Int32 {
    return detector!.scan(base, Int(bytes), t) == nil ? 0 : 1
}
""")
    lib = tmp/'abc.dylib'
    subprocess.run(['swiftc','-O','-swift-version','5','-emit-library',swift,'-o',lib],check=True)
    api = ct.CDLL(str(lib))
    api.abc_reset.argtypes = [ct.c_int32,ct.c_int32]
    api.abc_reset.restype = None
    api.abc_scan.argtypes = [ct.c_void_p,ct.c_int32,ct.c_double]
    api.abc_scan.restype = ct.c_int32

    class Native:
        # One sequential Picture at a time, as in Runner._react.
        def __init__(self, rgb):
            api.abc_reset(rgb.shape[1],rgb.shape[0])
            self.scan(rgb,0.)
        def scan(self,rgb,t):
            buf = np.empty((*rgb.shape[:2],4),np.uint8)
            buf[:,:,:3] = rgb[:,:,::-1]
            buf[:,:,3] = 255
            return bool(api.abc_scan(buf.ctypes.data,buf.strides[0],t))
    return Native


def replay_symbols():
    # Extract upstream routines verbatim without importing platform desktop modules.
    import __future__
    ns = dict(np=np)
    for file, names in [('eyes',{'changed_fraction','Screen'}),('runner',{'Picture'})]:
        tree = ast.parse((ROOT/'zerodive'/(file+'.py')).read_text())
        tree.body = [n for n in tree.body if getattr(n,'name',None) in names]
        exec(compile(tree,file,'exec',flags=__future__.annotations.compiler_flag),ns)
    return ns


class Reference:
    """First nomination only, two frames, no prior heat or focus. Replay only."""
    def __init__(self,rgb):
        h,w = rgb.shape[:2]
        self.step = max(1,(w+959)//960,(h+599)//600)
        self.old = self.luma(rgb)
    def luma(self,rgb):
        s = self.step
        a = rgb[:len(rgb)//s*s:s,:rgb.shape[1]//s*s:s].astype(np.int16)
        return (a[:,:,0]+2*a[:,:,1]+a[:,:,2])//4
    def scan(self,rgb,t):
        y,x = np.where(abs(self.luma(rgb)-self.old)>21)
        for pitch,shift,minimum in [(29,0,75),(9,.4,3)]:
            v = y/(pitch*np.sqrt(.75))+shift
            r = v.astype(int)
            u = x/pitch+shift
            a,b = u-(r%2)*.5,u-((r+1)%2)*.5
            ca,cb = np.floor(a+.5),np.floor(b+.5)
            first = (a-ca)**2+.75*(v-r)**2 <= (b-cb)**2+.75*(1-v+r)**2
            ids = (r+~first)*(int(np.ceil(self.old.shape[1]/pitch))+3)+np.where(first,ca,cb)
            if np.unique(ids,return_counts=True)[1].max(initial=0)>=minimum:
                return True
        return False


def variant(base,mode,detector,stats):
    if mode=='A':
        return base
    class FlyPicture(base):
        def __init__(self,screen,rect,spot=None):
            super().__init__(screen,rect,spot)
            self.fly = detector(self.full)
            self.start = time.monotonic()
            self.hit = False
            stats['pictures'] += 1
        def changed(self):
            now = self.screen.crop(self.rect)[0]
            stats['checks'] += 1
            if now.shape!=self.full.shape:
                stats['resizes'] += 1
                return True
            if self.fly.scan(now,time.monotonic()-self.start):
                stats['nominations'] += 1
                self.hit = True
            if mode=='C' and self.near:
                # Separate action-directed patch. Preserve three-pixel events.
                local = self.screen.crop(self.near)[0].astype(np.int16)
                stats['directed'] += 1
                if local.shape==self.close.shape and ((abs(local-self.close).max(axis=2)>20).sum()>=3):
                    stats['local_hits'] += 1
                    self.hit = True
            return self.hit
    return FlyPicture


def counts():
    return dict.fromkeys(('pictures','checks','resizes','nominations','directed','local_hits'),0)


def replay(detector):
    ns = replay_symbols()
    class Screen:
        thumb = ns['Screen'].thumb
        def crop(self,rect):
            x,y,r,b = rect
            return self.frame[y:b,x:r],rect
    screen = Screen()
    cases = [
        ('idle',0,0,0,0,0,False),('one pixel noise',483,303,1,1,255,False),
        ('panel',50,80,210,110,200,True),('distant badge',850,520,12,12,255,True),
        ('near stroke',481,301,3,1,255,True),('far stroke',811,501,3,1,255,True),
        ('near subtle',475,295,15,10,21,True),('far faint',810,510,18,10,12,True),
        ('local icon',480,300,10,9,180,True),('irrelevant animation',30,30,180,90,220,False)]
    for name,x,y,w,h,value,wanted in cases:
        row = dict(case=name,wanted=wanted)
        for mode in 'ABC':
            screen.frame = np.zeros((600,960,3),np.uint8)
            pic = variant(ns['Picture'],mode,detector,counts())(screen,(0,0,960,600),(480,300))
            screen.frame[y:y+h,x:x+w] = value
            row[mode] = bool(pic.changed())
        print(json.dumps(row))


def live(mode,detector):
    from zerodive.system import desktop
    if desktop.missing_permissions():
        raise SystemExit("Missing desktop permissions")
    from zerodive import runner
    sys.path.insert(0,str(ROOT/'bench'))
    import mac_test
    stats = counts()
    runner.Picture = variant(runner.Picture,mode,detector,stats)
    mac_test.photo = lambda name: None
    records = []
    original = mac_test.check
    def record(name,good,extra=''):
        label = re.sub(r'open ".*zerodive note.txt"', 'open fixture', name)
        label = re.sub(r'127[.]0[.]0[.]1:[0-9]+', 'localhost', label)
        records.append(dict(name=label,passed=bool(good)))
        return original(name,good,extra)
    mac_test.check = record
    start = time.monotonic()
    try:
        mac_test.control()
    finally:
        print(json.dumps(dict(mode=mode,seconds=time.monotonic()-start,checks=records,stats=stats)))
    if not records or not all(r["passed"] for r in records) or (mode!='A' and not stats['checks']) or (mode=='C' and not stats['directed']):
        raise SystemExit(1)


if __name__=='__main__':
    p = argparse.ArgumentParser()
    p.add_argument('--openfly',type=Path)
    p.add_argument('--live',choices=list('ABC'))
    args = p.parse_args()
    if args.live and (platform.system()!='Darwin' or not args.openfly):
        p.error('Live control requires macOS and --openfly PATH')
    with tempfile.TemporaryDirectory() as d:
        detector = native(args.openfly,Path(d)) if args.openfly else Reference
        if args.live:
            live(args.live,detector)
        else:
            print(detector.__name__,file=sys.stderr)
            replay(detector)
