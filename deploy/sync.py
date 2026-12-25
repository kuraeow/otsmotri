from common import *
from classify import predict
import itertools
subprocess.run(['python3','-B','scan.py'],check=True)
owners=dict(sql('select json_build_array(id,name) from "user" where "deletedAt" is null;'))
rows={r[0]:r for r in sql(Path('catalog.sql').read_text()) if r[1] in owners and r[8]}
# Ignore items already moved out of the external library, even before a rescan.
for i,r in list(rows.items()):
 if r[2].startswith('/external/Camera/') and not Path('/mnt/example-media/Camera',r[2][len('/external/Camera/'):]).is_file():
  del rows[i]
cache=Path('state.json')
old=json.loads(cache.read_text()) if cache.exists() else {}
new={}
files={};hashes={};protected=set()
def sha(i):
 if i not in hashes:
  host=resolve(rows[i][2])[0];st=host.stat()
  assert st.st_size==rows[i][4]
  sig=[str(host),st.st_size,st.st_mtime_ns]
  prev=old.get(i,{})
  hashes[i]=prev['sha'] if sig==prev.get('original') else digest(host)
  new.setdefault(i,{}).update(original=sig,sha=hashes[i])
 return hashes[i]
categories=predict({i:r for i,r in rows.items() if r[12]})
pairs={(a,b):same for a,b,same in json.load(open('pairs.json')) if a in rows and b in rows and rows[a][1]!=rows[b][1]}
for a,b,score in json.load(open('similar.json')):
 if a in rows and b in rows:pairs[a,b]=False
by_size=collections.defaultdict(list)
for i,r in rows.items():
 if r[4]:by_size[r[4]].append(i)
def sample(i):
 if "sample" in new.get(i,{}):return new[i]["sample"]
 host=resolve(rows[i][2])[0];st=host.stat()
 sig=[str(host),st.st_mtime_ns,st.st_size]
 prev=old.get(i,{})
 if prev.get('sample_sig')==sig:value=prev['sample']
 else:
  with host.open('rb') as f:value=hashlib.sha256(f.read(16384)).hexdigest()
 new.setdefault(i,{}).update(sample_sig=sig,sample=value)
 return value
for same in by_size.values():
 if len(same)<2:continue
 by_prefix=collections.defaultdict(list)
 for i in same:by_prefix[sample(i)].append(i)
 for bucket in by_prefix.values():
  if len(bucket)<2:continue
  by_digest=collections.defaultdict(list)
  for i in bucket:by_digest[sha(i)].append(i)
  for copies in by_digest.values():
   for other in copies[1:]:pairs[copies[0],other]=True
import quality
metrics=quality.analyze(rows)
portraits=quality.read_portraits(rows)
previous=json.loads(Path('manifest.json').read_text())['groups'] if Path('manifest.json').exists() else []
history=Path('actions/history/records.json')
removed={i for i,v in json.loads(history.read_text()).items() if v.get('nas') and i not in rows} if history.exists() else set()
resume=list(quality.unfinished(previous,metrics,removed))
reserved={i for ids in resume for i in ids}
ratings,sets=quality.catalog(rows,metrics,json.loads(Path('features.json').read_text()),portraits,resume)
quality_ids={i for ids,kind in sets for i in ids}
summary=dict(scanned=len(metrics),total=sum(quality.eligible(r) for r in rows.values()),modeled=len(ratings),
             detected=len(portraits),faces=sum(bool(v.get('faces')) for v in portraits.values()),
             full=sum(bool(v.get('full')) for v in portraits.values()))
print('quality',summary,collections.Counter(kind for _,kind in sets),flush=True)
for i in sorted(set(itertools.chain.from_iterable(pairs)) | set(categories) | quality_ids):
 _,uid,path,name,size,w,h,date,preview,_,_,kind,*_=rows[i]
 host,nas,locked=resolve(path)
 if locked:protected.add(uid)
 p=resolve(preview)[0]
 assert 'thumbs' in p.parts and p.suffix in ('.jpeg','.jpg')
 stat=p.stat(); sig=[str(p),stat.st_mtime_ns,stat.st_size]
 prev=old.get(i,{})
 if sig!=prev.get('sig'):send('previews/'+i+'.jpg',p.read_bytes())
 new.setdefault(i,{})['sig']=sig
 files[i]=dict(id=i,owner=uid,path=nas,name=host.name,src='/previews/'+i+'.jpg',dim=f'{w} × {h}'+(' · Видео' if kind=='VIDEO' else ''),size=size,locked=locked,livePhoto=bool(rows[i][14]),favorite=rows[i][15])
graphs=[collections.defaultdict(set),collections.defaultdict(set)]
for (a,b),same in pairs.items():
 exact=rows[a][4]==rows[b][4] and sample(a)==sample(b) and sha(a)==sha(b)
 if same and not exact:continue
 g=graphs[int(exact)];g[a].add(b);g[b].add(a)
groups=[]
for exact,g in enumerate(graphs):
 seen=set()
 for i in g:
  if i in seen:continue
  todo=[i];cluster=[]
  while todo:
   j=todo.pop()
   if j in seen:continue
   seen.add(j);cluster.append(j);todo.extend(g[j]-seen)
  cluster.sort(key=lambda j:(not files[j]['locked'],files[j]['owner'],j))
  groups.append(dict(exact=bool(exact),date=min(rows[j][7] for j in cluster),files=[files[j] for j in cluster]))
from matches import combine
groups=combine(groups)
for group in groups:
 if len(group['files'])>1 and all(f['locked'] and rows[f['id']][2].startswith('/external/Camera/') for f in group['files']):
  group['cameraOnly']=True
  group['files']=[dict(f,cameraOnly=True) for f in group['files']]
for i,(category,reason) in categories.items():
 groups.append(dict(exact=False,category=category,reason=reason,date=rows[i][7],files=[files[i]]))
quality.attach(groups,sets,ratings,files,rows)
for group in groups:
 if group.get('quality')=='series' and group['files'][0]['id'] in reserved:
  group['inProgress']=True
groups.sort(key=lambda g:(g['date'],g['exact']),reverse=True)
for k,g in enumerate(groups,1):g['id']=k
manifest=json.dumps(dict(readonly=True,quality=summary,owners=owners,protected=list(protected),groups=groups,updated=datetime.datetime.now(datetime.timezone.utc).isoformat())).encode()
Path('manifest.tmp').write_bytes(manifest);Path('manifest.tmp').replace('manifest.json')
send('api',manifest)
Path('state.tmp').write_text(json.dumps(new));Path('state.tmp').replace(cache)
print('users',len(owners),'groups',len(groups),'exact',sum(g['exact'] for g in groups),'assets',len(files))
