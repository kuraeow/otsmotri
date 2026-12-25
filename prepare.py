from pathlib import Path
import json,subprocess,shutil,hashlib
root=Path('sandbox')
groups=[]
for number,(key,owners,date) in enumerate([('147077','CDW','18 августа 2025'),('151784','DW','12 июля 2025'),('147651','CDW','7 июля 2025'),('150752','CW','20 июня 2025'),('149324','DW','3 июня 2025'),('151960','CD','14 мая 2025'),('150178','CDW','8 мая 2025'),('150053085','CW','15 апреля 2025'),('147007','DW','8 апреля 2025'),('150053462','CD','2 марта 2025'),('150053431','CD','25 января 2025')],1):
 files=[]
 for j,owner in enumerate(owners):
  imgs=sorted(Path('static/demo').glob(key+'*.jpg'),key=lambda p:len(p.name))
  img=imgs[-1] if j==len(owners)-1 else imgs[0]
  name={'C':'DSC_'+str(4012+number),'D':'IMG_'+str(7024+number),'W':'IMG_'+str(1580+number)}[owner]+'.JPG'
  path={'C':'Camera/2025/Originals','D':'Alex/iPhone/DCIM','W':'Sam/iPhone/DCIM'}[owner]+'/'+name
  file=root/'active'/path
  file.parent.mkdir(exist_ok=True,parents=True)
  if not file.exists() and not (root/'trash'/path).exists():shutil.copyfile(img,file)
  dim=subprocess.check_output(['magick','identify','-format','%w × %h',img],text=True)
  files.append(dict(id=str(number)+owner,owner=owner,name=name,path=path,src='/demo/'+img.name,size=img.stat().st_size,dim=dim,hash=hashlib.sha256(img.read_bytes()).hexdigest()))
 groups.append(dict(id=number,date=date,files=files,exact=len(set(f['hash'] for f in files))==1))
Path('src/lib/server/demo.json').write_text(json.dumps(groups,ensure_ascii=False,indent=2))
# Проверяем группировку независимо от имён и сценариев демонстрации.
def thumb(f):
    return subprocess.check_output(['magick', 'static'+f['src'], '-resize', '32x32!', '-colorspace', 'Gray','-depth','8','gray:-'])
rows=[f for g in groups for f in g['files']]
vectors=[thumb(f) for f in rows]
for i,left in enumerate(rows):
    for j,right in enumerate(rows[:i]):
        if left['owner']==right['owner']:continue
        delta=sum(abs(a-b) for a,b in zip(vectors[i],vectors[j]))/1024
        if (delta<5)!=(left['id'][:-1]==right['id'][:-1]):
            raise ValueError('Проверьте визуальную пару',left['name'],right['name'],delta)
print('Проверены все тестовые пары между владельцами')
