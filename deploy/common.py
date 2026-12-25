import json,subprocess,hashlib,ssl,urllib.request,collections,os,datetime
from pathlib import Path
def run(*args):return subprocess.check_output(args,text=True)
def sql(q):
 cmd=['docker','exec','-i','immich_postgres','sh','-c','psql -X -qAt -v ON_ERROR_STOP=1 -U "$POSTGRES_USER" -d "$POSTGRES_DB"']
 return list(map(json.loads,subprocess.check_output(cmd,input='BEGIN READ ONLY;\n'+q+'\nROLLBACK;',text=True).splitlines()))
mounts=sorted(json.loads(run('docker','inspect','immich_server','--format','{{json .Mounts}}')),key=lambda m:-len(m['Destination']))
nfs=sorted(json.loads(run('findmnt','-J','-t','nfs,nfs4','-o','TARGET,SOURCE'))['filesystems'],key=lambda m:-len(m['target']))
def resolve(path):
 p=Path(path)
 assert p.is_absolute() and '..' not in p.parts
 m=next(m for m in mounts if p.is_relative_to(m['Destination']))
 host=Path(m['Source'])/p.relative_to(m['Destination'])
 n=next(n for n in nfs if host.is_relative_to(n['target']))
 if host.resolve(strict=True)!=host:raise ValueError('Unexpected symlink')
 return host,str(Path('/'+n['source'].split(':/',1)[1])/host.relative_to(n['target'])),not m['RW']
def digest(p):
 with p.open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()
ctx=ssl.create_default_context(cafile='/opt/photo-cleaner/cert')
def send(path,body):
 req=urllib.request.Request('https://192.0.2.10:5443/sync/'+path,method='PUT',data=body,headers={'Authorization':'Bearer '+Path('write').read_text().strip()})
 with urllib.request.urlopen(req,context=ctx,timeout=30) as r:assert r.status==204
