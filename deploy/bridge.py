import ssl, http.server, json, urllib.request,urllib.error, secrets, os, sys, time, re, base64, hashlib, subprocess
from pathlib import Path
setup='--setup' in sys.argv
def api(method,path,body=None,key=None,session=None,mime='application/json'):
 headers={'Content-Type':mime}
 if key:headers['x-api-key']=key
 if session:headers['Authorization']='Bearer '+session
 if body is not None and not isinstance(body,bytes):body=json.dumps(body).encode()
 req=urllib.request.Request('http://127.0.0.1:2283/api/'+path,data=body,method=method,headers=headers)
 with urllib.request.urlopen(req,timeout=35) as r:return json.loads(r.read() or b'{}')
def retention():
 days=api('GET','server/config')['trashDays']
 if api('GET','server/features')['trash']!=True or days<1:raise ValueError('Корзина отключена')
 return days
def sql(query):
 return list(map(json.loads,subprocess.check_output(['docker','exec','-i','immich_postgres','sh','-c','psql -X -qAt -v ON_ERROR_STOP=1 -U "$POSTGRES_USER" -d "$POSTGRES_DB"'],input='BEGIN READ ONLY;\n'+query+';\nROLLBACK;',text=True).splitlines()))
def enroll(d):
 users=dict(sql("""select json_build_array(u.id,u.email) from "user" u where u."deletedAt" is null and exists(select 1 from asset a where a."ownerId"=u.id and not a."isExternal" and a."libraryId" is null)"""))
 uid=d['uid']
 auth=api('POST','auth/login',{'email':users[uid],'password':d['password']})
 token=auth['accessToken']
 try:
  assert auth['userId']==uid
  result={}
  if d.get('sample'):
   png=base64.b64decode(d['sample'],validate=True)
   assert png.startswith(b'\x89PNG') and len(png)<100000
   name='PhotoCleaner-test-'+hashlib.sha256(png).hexdigest()[:12]+'.png'
   b=secrets.token_hex(16)
   body=b''
   for k,v in dict(deviceAssetId=name,deviceId='PhotoCleanerTest',fileCreatedAt='2026-01-01T00:00:00.000Z',fileModifiedAt='2026-01-01T00:00:00.000Z').items():
    body+=f'--{b}\r\nContent-Disposition: form-data; name="{k}"\r\n\r\n{v}\r\n'.encode()
   body+=f'--{b}\r\nContent-Disposition: form-data; name="assetData"; filename="{name}"\r\nContent-Type: image/png\r\n\r\n'.encode()+png+f'\r\n--{b}--\r\n'.encode()
   try:
    upload=api('POST','assets',body,session=token,mime='multipart/form-data; boundary='+b)
    if upload.get('status')=='created':result['test']=upload['id']
   except urllib.error.HTTPError as e:result['upload_error']=e.code
  k=api('POST','api-keys',{'name':'Photo Cleaner · корзина','permissions':['asset.delete']},session=token)
  result.update(secret=k['secret'],id=k['id'])
  return result
 finally:
  try:api('POST','auth/logout',{},session=token)
  except Exception:pass
class Handler(http.server.BaseHTTPRequestHandler):
 def log_message(self,*args):pass
 def do_POST(self):
  try:
   if self.path!='/' or not secrets.compare_digest(self.headers.get('Authorization',''),'Bearer '+secret):return self.send_error(403)
   n=int(self.headers['Content-Length'])
   if not 0<n<200000:return self.send_error(400)
   data=json.loads(self.rfile.read(n))
   res=enroll(data) if setup else dispatch(data)
  except urllib.error.HTTPError as e:res={'error':'Immich HTTP '+str(e.code)}
  except Exception as e:res={'error':str(e) if type(e)==ValueError else type(e).__name__}
  body=json.dumps(res).encode();self.send_response(200);self.send_header('Content-Type','application/json');self.send_header('Content-Length',str(len(body)));self.end_headers();self.wfile.write(body)
def main():
 global secret
 secret=Path('setup' if setup else 'token').read_text().strip()
 srv=http.server.HTTPServer(('192.0.2.20',5445 if setup else 5444),Handler)
 ctx=ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER);ctx.load_cert_chain('cert','key')
 srv.socket=ctx.wrap_socket(srv.socket,server_side=True);srv.serve_forever()
if not setup:from ops import dispatch
if __name__=='__main__':main()
