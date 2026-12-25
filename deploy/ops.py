import json, re, os, sys, time, collections
from pathlib import Path
from __main__ import sql,api,retention
sys.path.insert(0,'/opt/photo-cleaner')
def check(value,msg='Список дубликатов изменился. Обновите страницу.'):
 if not value:raise ValueError(msg)
def assets(ids):
 if not ids:return {}
 check(all(re.fullmatch('[0-9a-f-]{36}',i) for i in ids))
 values=','.join("'"+i+"'" for i in ids)
 return {a[0]:a for a in sql(f"""select json_build_array(id,"ownerId","originalPath",status,"isExternal","libraryId","isOffline",visibility,"deletedAt","livePhotoVideoId","isFavorite") from asset where id in ({values})""")}
def dispatch(d):
 from common import resolve,digest
 from matches import check_content
 import camera
 history=Path('history/records.json')
 records=json.loads(history.read_text()) if history.exists() else {}
 def save():
  tmp=history.with_suffix('.tmp');tmp.write_text(json.dumps(records));tmp.replace(history)
 action=d['action']
 if action=='status':
  current=assets([i for i,r in records.items() if not r.get('nas')])
  trash=[dict(f,bin=True,deleted=current[i][8]) for i,f in records.items() if i in current and current[i][3]=='trashed' and f['owner']==current[i][1]]
  trash.extend(dict(f,bin=True) for f in records.values() if f.get('nas') and camera.available(f))
  return dict(trash=trash,days=retention())
 check(action in ['restore','quick','review'])
 ids=d['ids'];check(0<len(ids)<=1000,'За один раз выберите от 1 до 1000 файлов.')
 restore=action=='restore'
 if restore:
  targets={i:records[i] for i in ids}
  groups=[]
 else:
  doc=json.loads(Path('../manifest.json').read_text())
  check(doc['updated']==d.get('version'))
  index={str(g['id'])+'/'+f['id']:(g,f) for g in doc['groups'] for f in g['files']}
  selected=[index[x] for x in ids]
  targets={f['id']:f for g,f in selected}
  # In series review, a visual match is advisory. The server still validates
  # the surviving Camera file in every series and any exact or mixed matches.
  reviewed={f['id'] for g,f in selected if action=='review' and g.get('quality')=='series'
            and g.get('cameraOnly') and len(g['files'])>1 and not g.get('category')}
  if action=='quick':
   check(all((g['exact'] or g.get('exactSets')) and not any(x.get('livePhoto') or x.get('favorite') for x in g['files']) for g,f in selected))
  groups=[g for g in doc['groups'] if not g.get('category') and any(f['id'] in targets for f in g['files'])]
 check(len(targets)==len(ids))
 lookup=assets(set(targets)|{f['id'] for g in groups for f in g['files']})
 def path(f,trash=False):
  r=lookup.get(f['id']);check(r and r[1]==f['owner'] and not r[6] and r[3]==('trashed' if trash else 'active'))
  host,nas,lock=resolve(r[2]);check(nas==f['path'] and host.stat().st_size==f['size'] and lock==f['locked'])
  return host
 batches=collections.defaultdict(list)
 nas={}
 for i,f in targets.items():
  if restore and f.get('nas'):
   nas[i]=camera.prepare(f,True,digest)
   continue
  src=path(f,restore)
  r=lookup[i]
  if f['locked']:
   check(action=='review' and f.get('cameraOnly') and r[4] and r[5] and r[7]=='timeline')
   check(r[2].startswith('/external/Camera/') and src==camera.original(f))
   check(all(g.get('cameraOnly') and all(x['locked'] for x in g['files']) for g in groups if any(x['id']==i for x in g['files'])))
   nas[i]=camera.prepare(f,False,digest)
   continue
  check(not f['locked'] and not r[4] and not r[5] and r[7]=='timeline','Внешние и скрытые файлы защищены')
  if action=='quick':check(not r[9] and not r[10],'Live Photo и избранное требуют ручного выбора.')
  batches[f['owner']].append(i)
 for group in groups:
  if (group.get('cameraOnly') and not group.get('quality') and not group.get('exact')
      and not group.get('exactSets') and all(f['locked'] for f in group['files'])
      and all(f['id'] in reviewed for f in group['files'] if f['id'] in targets)):
   continue
  remain=[f for f in group['files'] if f['id'] not in targets and f['id'] in lookup and lookup[f['id']][3]=='active' and not lookup[f['id']][6]]
  if group.get('cameraOnly'):
   remain=[f for f in remain if camera.original(f).is_file()]
  check_content(group,targets,remain,action,path,digest)
 for uid in batches:
  key=d['keys'].get(uid);check(key,'Сначала подключите аккаунт владельца.')
  meta=api('GET','api-keys/me',key=key)
  check(meta['permissions']==['asset.delete'] and re.fullmatch('[0-9a-f-]{36}',meta['id']))
  check(sql('select to_json("userId") from api_key where id=\''+meta['id']+"'")==[uid],'Неверный владелец ключа')
 if not restore:
  check(retention()>=30,'Срок хранения уменьшен. Операция отменена.')
  records.update(targets);records.update(nas);save()
 for f in nas.values():
  camera.move(f,restore)
 for uid,batch in batches.items():
  if restore:api('POST','trash/restore/assets',{'ids':batch},key=d['keys'][uid])
  else:api('DELETE','assets',{'ids':batch,'force':False},key=d['keys'][uid])
  after=assets(batch)
  check(all(i in after and after[i][3]==('active' if restore else 'trashed') for i in batch),'Обновите страницу и проверьте корзину.')
 return {'ok':True,'count':len(ids)}
