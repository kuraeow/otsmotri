from common import *
import base64,math,re
rows={r[0]:r for r in sql(Path('catalog.sql').read_text()) if r[8] and r[12]}
def save(name,d):
 p=Path(name+'.tmp');p.write_text(json.dumps(d));p.replace(name)
def load(name):return json.loads(Path(name).read_text()) if Path(name).exists() else {}
db=load('features.json')
db={i:v for i,v in db.items() if i in rows and v[0]==rows[i][13]}
todo=[[i,r[12]] for i,r in rows.items() if i not in db and r[11]=='IMAGE']
for offset in range(0,len(todo),400):
 cmd=['docker','exec','-i','-w','/usr/src/app/server','immich_server','nice','-n','15','node','-e',Path('features.js').read_text()]
 for line in subprocess.check_output(cmd,input=json.dumps(todo[offset:offset+400]),text=True).splitlines():
  i,b=json.loads(line)
  if b:db[i]=[rows[i][13],b]
 print('features',len(db),flush=True)
if todo or not Path('features.json').exists():save('features.json',db)
if todo or not Path('similar.json').exists() or set(load('scanids.json'))!=set(db):
 cmd=['docker','exec','-i','immich_server','nice','-n','15','node','-e',Path('similar.js').read_text()]
 similar=json.loads(subprocess.check_output(cmd,input=json.dumps(db),text=True))
 print('visual pairs',len(similar),flush=True)
 save('similar.json',similar);save('scanids.json',list(db))
