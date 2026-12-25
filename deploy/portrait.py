"""Read-only portrait analysis on the Immich host. Coordinates come from the the web host detector."""
import os
os.environ.update(OMP_NUM_THREADS='2',OPENBLAS_NUM_THREADS='1')
import json, time, math, hmac, resource, statistics, urllib.request, io, collections, sys
from pathlib import Path
import numpy as np
from PIL import Image, ImageOps, ImageFilter
import rawpy, pillow_heif
from common import resolve,sql,ctx
pillow_heif.register_heif_opener()
token=hmac.digest(Path('write').read_bytes(),b'pc-eyes-v1','sha256').hex()
def detect(data):
    req=urllib.request.Request('https://192.0.2.10:5446/detect',data=data,headers={'Authorization':'Bearer '+token})
    with urllib.request.urlopen(req,context=ctx,timeout=25) as res:
        return json.load(res)
def original(path):
    if path.suffix.lower() in {'.arw','.raf','.dng','.cr2','.cr3','.nef','.orf','.rw2'}:
        with rawpy.imread(str(path)) as raw:
            return Image.fromarray(raw.postprocess(use_camera_wb=True,output_bps=8))
    with Image.open(path) as im:
        ImageOps.exif_transpose(im,in_place=True)
        return im.convert('RGB') if im.mode!='RGB' else im.copy()

def sharpness(im):
    # Estimate edge acuity on native pixels; require real contrast in each crop.
    a=np.asarray(im.convert('L').filter(ImageFilter.GaussianBlur(.7)),dtype=np.float32)
    if min(a.shape)<14:return None
    def delta(k):
        return np.hypot(a[5:-5,5+k:a.shape[1]-5+k]-a[5:-5,5-k:a.shape[1]-5-k],
                        a[5+k:a.shape[0]-5+k,5:-5]-a[5-k:a.shape[0]-5-k,5:-5])
    narrow,wide=delta(1),delta(5)
    peak=np.maximum(wide,delta(3))
    edges=peak>=max(20,np.percentile(peak,91))
    if edges.sum()<24:return None
    return int(np.clip(round((np.percentile(narrow[edges]/peak[edges],90)-.19)*145),0,100))

def measure(im,face):
    w,h=im.size
    x,y,r,b=face['box']
    width=(r-x)*w
    if width<85:return None
    def crop(bounds):
        u,v,a,b=bounds
        return im.crop((max(0,int(u*w)),max(0,int(v*h)),min(w,int(a*w)),min(h,int(b*h))))
    def eye(u,v):
        radius=min(135,width*.155)
        return sharpness(crop((u-radius/w,v-.72*radius/h,u+radius/w,v+.72*radius/h)))
    eyes=[eye(*p) for p in face['eyes']]
    face_score=sharpness(crop((x+.12*(r-x),y+.16*(b-y),r-.12*(r-x),b-.13*(b-y))))
    if face_score is None or None in eyes:return None
    return dict(eyes=eyes,face=face_score,score=round(.55*max(eyes)+.2*min(eyes)+.25*face_score),
                box=[round(z,5) for z in face['box']],points=[[round(z,5) for z in p] for p in face['eyes']])
def aligned(preview,full):
    if abs(preview.width*full.height/(full.width*preview.height)-1)>.025:return False
    def thumb(im):
        return np.array(im.resize((32,32),Image.Resampling.BILINEAR,reducing_gap=2).convert('L'),dtype=float).ravel()
    a,b=thumb(preview),thumb(full)
    return min(a.std(),b.std())>3 and np.corrcoef(a,b)[0,1]>.80
def evaluate(data,faces,path=None):
    with Image.open(io.BytesIO(data)) as p:
        p=ImageOps.exif_transpose(p)
        im=original(path) if path else p
        if path and not aligned(p,im):return None
        metrics=[m for face in faces[:3] if (m:=measure(im,face))]
        if metrics:return dict(metrics[0],count=len(metrics),source='original' if path else 'preview')
def rows():
    return {r[0]:r for r in sql(Path('catalog.sql').read_text()) if r[8] and r[11]=='IMAGE' and r[2].startswith('/external/Camera/')}
def usage():
    return round(resource.getrusage(resource.RUSAGE_SELF).ru_maxrss/1024)
def bench():
    import random
    pool=collections.defaultdict(list)
    for r in rows().values():pool[Path(r[2]).suffix.lower()].append(r)
    rng=random.Random(110)
    for ext in ['.jpg','.arw','.raf','.dng','.heic']:
        items=pool[ext]
        rng.shuffle(items)
        sample=[]
        found=0
        for r in items[:120]:
            try:
                data=resolve(r[8])[0].read_bytes()
                result=detect(data)
                if result['faces'] and evaluate(data,result['faces']):
                    sample.append((r,data))
                    found+=1
                    if found==10:break
            except Exception as e:
                print('error',type(e).__name__,flush=True)
                if not sample:raise
        if not sample:print(ext,'no eligible portraits',flush=True);continue
        for full in [False,True]:
            u=detect(sample[0][1])['usage']
            start=time.perf_counter();cpu=time.process_time();length=0
            scores=[];durations=[];reads=0
            before=Path('/proc/self/io').read_text()
            for r,_ in sample:
                t=time.perf_counter()
                data=resolve(r[8])[0].read_bytes()
                result=detect(data)
                length+=len(data)
                try:
                    path=resolve(r[2])[0] if full else None
                    if full:length+=r[4]
                    m=evaluate(data,result['faces'],path)
                    if m:scores.append(m['score'])
                except Exception as e:print('decode',type(e).__name__)
                durations.append(time.perf_counter()-t)
            elapsed=time.perf_counter()-start
            z=result['usage']
            stats=[len(sample),len(scores),round(1000*elapsed/len(sample)),round(1000*max(durations)),round(100*(time.process_time()-cpu)/elapsed),usage(),round(100*(z[0]-u[0])/elapsed),round(z[1]/1024),round(100*(z[2]-u[2])/1e9/elapsed,2) if z[2]!=None else None,round(length/1048576,1),scores]
            print(ext,'original' if full else 'preview',stats,flush=True)
if __name__=='__main__' and 'bench' in sys.argv:bench()

def scan():
    path=Path('portraits.json')
    previous=json.loads(path.read_text()) if path.exists() else {}
    state={}
    def save():
        tmp=path.with_suffix('.tmp')
        tmp.write_text(json.dumps(state,separators=(',',':')))
        tmp.replace(path)
    catalog=rows()
    for i,r in catalog.items():
        key=[r[8],r[13],r[4],1]
        state[i]=previous[i] if previous.get(i,{}).get('key')==key else {'key':key}
    def summary():
        print('portrait',len(state),'checked',sum('faces' in v for v in state.values()),
              'found',sum(bool(v.get('faces')) for v in state.values()),
              'original',sum(bool(v.get('full')) for v in state.values()),
              'fallback',sum('full' in v and not v['full'] for v in state.values()),flush=True)
    failure=0
    for i,v in state.items():
        if 'faces' in v:continue
        try:
            data=resolve(catalog[i][8])[0].read_bytes()
            faces=detect(data)['faces']
            if faces:v['preview']=evaluate(data,faces)
            v['faces']=faces[:3]
            failure=0
        except Exception as ex:
            failure+=1
            print('detector',type(ex).__name__)
            if failure>=4:break
        if time.monotonic()-scan.last>10:
            save();summary();scan.last=time.monotonic()
    save();summary()
    # Publish in capture order, recent shoots first. Never persist crops or originals.
    for i in sorted(state,key=lambda i:catalog[i][16] or '',reverse=True):
        v=state[i]
        if not v.get('faces') or 'full' in v:continue
        try:
            p=resolve(catalog[i][2])[0]
            if p.stat().st_size!=catalog[i][4]:continue
            v['full']=evaluate(resolve(catalog[i][8])[0].read_bytes(),v['faces'],p)
        except (OSError,ValueError,rawpy.LibRawError) as ex:
            print('decode',type(ex).__name__)
            continue
        if time.monotonic()-scan.last>20:
            save();summary();scan.last=time.monotonic()
    save();summary()
if __name__=='__main__' and 'scan' in sys.argv:
    scan.last=time.monotonic()
    scan()
