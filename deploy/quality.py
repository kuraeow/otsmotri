"""Preview-only Camera analysis, also run by the normal incremental sync."""
import json,subprocess,collections,datetime,math,os,hashlib
from pathlib import Path

def eligible(r):
 return r[11]=='IMAGE' and r[2].startswith('/external/Camera/') and bool(r[8])

def analyze(rows,limit=400):
 cache=Path('quality.json')
 state=json.loads(cache.read_text()) if cache.exists() else {}
 code=Path('quality.cjs').read_text()
 version=hashlib.sha256(code.encode()).hexdigest()[:12]
 def sig(r):return [version,r[13],r[8]]
 valid={i:v for i,v in state.items() if i in rows and eligible(rows[i]) and v[0]==sig(rows[i]) and v[1]}
 todo=[[i,r[8]] for i,r in rows.items() if eligible(r) and i not in valid]
 if limit:
  # Never overwrite an in-progress initial cache from the periodic sync.
  if subprocess.run(['systemctl','is-active','--quiet','pc-quality-init.service']).returncode==0:
   todo=[]
  else:
   todo.sort(key=lambda pair:pair[0] in state)
   todo=todo[:limit]
 for pos in range(0,len(todo),100):
  cmd=['docker','exec','-i','-e','PC_PREVIEW=1','-w','/usr/src/app/server','immich_server','nice','-n','18','node','-e',code]
  output=subprocess.check_output(cmd,input=json.dumps(todo[pos:pos+100]),text=True,timeout=120)
  for line in output.splitlines():
   i,metric=json.loads(line)
   valid[i]=[sig(rows[i]),metric]
  tmp=cache.with_suffix('.'+str(os.getpid())+'.tmp')
  tmp.write_text(json.dumps(valid));tmp.replace(cache)
  print('Camera previews',len(valid),flush=True)
 return {i:v[1] for i,v in valid.items() if v[1]}

if __name__=='__main__':
 from common import sql
 analyze({r[0]:r for r in sql(Path('catalog.sql').read_text())},0)

def rating(m):
 # Local contrast ratios, not probabilities. Ignore cells with too few edges.
 c,o=m['center'],m['outer']
 score=round(.8*c+.2*o) if m['coverage']>=3 else max(c,o)
 issues=[]
 if m['coverage']>=3:
  x,y,a,b=m['dir']
  spread=max(abs(x-y),abs(a-b))
  if min(x,y,a,b)>0 and min(x,y,a,b)<=43 and (spread>=48 or (spread>=28 and max(x,y,a,b)<84 and c<=78)):
   score=round(.7*score+.3*min(x,y,a,b))
   issues.append('motion')
  if (c<=57 and 'motion' not in issues) or (c<=65 and o>=c+17):
   issues.append('focus')
 return dict(score=score,center=c,edge=o,issues=issues)

def scenes(features):
 import base64
 def signature(i):
  if i not in features:return None
  b=base64.b64decode(features[i][1])
  if len(b)!=9216:return None
  v=[sum(sum(b[j*96+x:j*96+x+8]) for j in range(y,y+8))/64 for y in range(0,96,8) for x in range(0,96,8)]
  avg=sum(v)/len(v)
  norm=math.sqrt(sum((x-avg)**2 for x in v))
  return [(x-avg)/norm for x in v] if norm>70 else None
 return signature

def batches(rows,metrics,signature):
 buckets=collections.defaultdict(list)
 for i,m in metrics.items():
  r=rows[i]
  if not eligible(r):continue
  if not r[16] or not r[17]:
   yield [i]
   continue
  path=Path(r[2])
  buckets[(r[1],path.parent,path.suffix.lower(),r[17],r[5],r[6])].append((datetime.datetime.fromisoformat(r[16]),i))
 for items in buckets.values():
  # Keep adjacent bursts, then try to recover retakes separated by other shots.
  runs=[]
  for t,i in sorted(items):
   scene=signature(i)
   entry=(t,i,scene)
   best=None
   if scene:
    for run in reversed(runs):
     start,_,first=run[0]
     last,_,previous=run[-1]
     if (t-start).total_seconds()>60:break
     if not first:continue
     near=math.fsum(x*y for x,y in zip(scene,previous))
     anchor=math.fsum(x*y for x,y in zip(scene,first))
     burst=(t-last).total_seconds()<=2 and (t-start).total_seconds()<=15
     if near < (.78 if burst else .93) or anchor < (.68 if burst else .88):continue
     if best is None or near+anchor>best[0]:best=(near+anchor,run)
   if best:best[1].append(entry)
   else:runs.append([entry])
  for run in runs:yield [i for _,i,_ in run]

def read_portraits(rows):
 path=Path('portraits.json')
 if not path.exists():return {}
 state=json.loads(path.read_text())
 return {i:v for i,v in state.items() if i in rows and eligible(rows[i])
         and v.get('key')==[rows[i][8],rows[i][13],rows[i][4],1] and 'faces' in v}

def unfinished(previous,metrics,removed):
 # Keep the surviving membership stable even if a linking shot was removed.
 for group in previous:
  if group.get('quality')!='series':continue
  ids=[f['id'] for f in group['files']]
  if not group.get('inProgress') and not removed.intersection(ids):continue
  survivors=[i for i in ids if i in metrics]
  if len(survivors)>1:yield survivors

def catalog(rows,metrics,features,portraits=None,resume=()):
 portraits=portraits or {}
 ratings={i:rating(m) for i,m in metrics.items() if eligible(rows[i])}
 groups=[]
 import itertools
 reserved={i for ids in resume for i in ids}
 rest={i:m for i,m in metrics.items() if i not in reserved}
 for ids in itertools.chain(resume,batches(rows,rest,scenes(features))):
  if len(ids)<2:continue
  # Compare like with like. Full-size detail scores and preview scores differ.
  common=next((k for k in ('full','preview') if all(portraits.get(i,{}).get(k) for i in ids)),None)
  for i in ids:
   r=ratings[i]
   sample=portraits.get(i,{})
   portrait=sample.get('full') or sample.get('preview')
   if portrait:
    r['portrait']=portrait
    if common:
     r['overall']=r['score']
     r['score']=sample[common]['score']
     r['ranking']=sample[common]['source']
    if max(portrait['eyes'])<=24 and 'focus' not in r['issues']:
     r['issues'].append('focus')
     r['softEyes']=True
   r['time']=(rows[i][16] or '')[11:19] or 'Время неизвестно'
  ordered=sorted(ids,key=lambda i:-ratings[i]['score'])
  top=ratings[ordered[0]]['score']
  for i in ordered:
   r=ratings[i]
   if common and top-r['score']>=13 and r['score']<=36:
    r['softEyes']=True
    if 'focus' not in r['issues']:r['issues'].append('focus')
   elif not common and top-r['score']>=18 and r['center']<=65 and not r['issues']:
    r['issues'].append('focus')
  groups.append((ordered,'series'))
 return ratings,groups

def attach(groups,quality,ratings,files,rows):
 # A Camera original in a mixed match stays protected in every view.
 mixed={f['id'] for g in groups if not g.get('cameraOnly') for f in g['files'] if f['locked']}
 for ids,kind in quality:
  if len(set(ids))<2 or kind!='series':continue
  members=[dict(files[i],cameraOnly=i not in mixed,metric=ratings[i]) for i in ids]
  if not all(f['locked'] for f in members):continue
  g=dict(quality=kind,exact=False,date=rows[ids[0]][7],files=members)
  g['cameraOnly']=True
  groups.append(g)
