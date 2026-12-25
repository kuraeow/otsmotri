import json,ssl,urllib.request,re
from pathlib import Path
store=Path('action')
context=ssl.create_default_context(cafile=str(store/'cert'))
def call(action,ids=None,version=None):
 d=dict(action=action,ids=ids,version=version)
 if action!='status':
  d['keys']={p.name:json.loads(p.read_text())['secret'] for p in store.iterdir() if re.fullmatch('[0-9a-f-]{36}',p.name)}
 req=urllib.request.Request('https://192.0.2.20:5444/',data=json.dumps(d).encode(),headers={'Authorization':'Bearer '+(store/'token').read_text().strip()})
 with urllib.request.urlopen(req,context=context,timeout=150) as r:return json.load(r)
