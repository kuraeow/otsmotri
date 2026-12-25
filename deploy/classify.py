from common import *
import re,math
def clip(mode,value):
 fields=['-F','entries='+json.dumps({'clip':{mode:{'modelName':'ViT-B-32__openai'}}})]
 if mode=='textual':fields+=['--form-string','text='+value];buf=None
 else:fields+=['-F','image=@-;filename=thumb.jpg'];buf=value
 resp=subprocess.check_output(['curl','-fsS','--max-time','30',*fields,'http://192.0.2.10:3003/predict'],input=buf)
 vec=json.loads(json.loads(resp)['clip']);norm=math.sqrt(sum(v*v for v in vec))
 return [v/norm for v in vec]
def predict(rows):
 cache=Path('categories.json')
 state=json.loads(cache.read_text()) if cache.exists() else {}
 prompts={'screen':['a smartphone screenshot of a mobile app user interface','a screenshot of a website or chat messages on a phone','a computer screen capture with menus and text'],
 'meme':['a funny internet meme with a caption in bold text','a humorous reaction image with a joke written on it','a funny cartoon meme with subtitles'],
 'other':['a blurry accidental out of focus photo','a black blank image','a promotional advertisement banner with text and prices','a QR code or barcode on a white background','a social media sticker emoji or clipart on a plain background'],
 'keep':['a personal photograph taken with a camera','a family snapshot of people','a photograph of a landscape or a building','a photo of food or a pet','a photo of a document or a receipt','a photograph of a computer monitor','a drawing or beautiful artwork','a picture of a book page']}
 vectors=[]
 result={}
 failures=0
 for i,r in rows.items():
  if r[11]!='IMAGE' or resolve(r[12])[2] or resolve(r[2])[2]:continue
  if i in state and state[i][0]==r[13]:
   result[i]=state[i];continue
  if re.search('screenshot|screen.?shot|снимок экрана|скриншот',r[3],re.I):result[i]=[r[13],'screen','Имя файла'];continue
  if failures>=3:continue
  try:
   if not vectors:vectors=[(k,clip('textual',t)) for k,ps in prompts.items() for t in ps]
   v=clip('visual',resolve(r[12])[0].read_bytes())
   scores={k:max(sum(a*b for a,b in zip(v,w)) for key,w in vectors if key==k) for k in prompts}
   top=max(scores,key=scores.get)
   if scores[top]<.205 or scores[top]-scores['keep']<.012:top='keep'
   result[i]=[r[13],top,'По содержимому миниатюры']
   if len(result)%100==0:print('classified',len(result),flush=True)
  except (ValueError,OSError,subprocess.SubprocessError):failures+=1
 Path('categories.tmp').write_text(json.dumps(result));Path('categories.tmp').replace(cache)
 print('category counts',collections.Counter(x[1] for x in result.values()),'errors',failures,flush=True)
 return {i:x[1:] for i,x in result.items() if x[1]!='keep'}
if __name__=='__main__':predict({r[0]:r for r in sql(Path('catalog.sql').read_text()) if r[8] and r[12]})
