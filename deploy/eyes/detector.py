"""Stateless face and eye localization. No recognition, logging or file uploads to disk."""
import cv2, numpy as np, openvino as ov
from pathlib import Path
import hmac,ssl,json,time,resource,math
from http.server import BaseHTTPRequestHandler,HTTPServer
cv2.setNumThreads(1)
core=ov.Core()
def model(name):
    net=core.compile_model('/models/'+name+'.xml','GPU')
    devices=net.get_property('EXECUTION_DEVICES')
    assert devices and all(d.startswith('GPU') for d in devices)
    print(name,devices,core.get_property('GPU','FULL_DEVICE_NAME'))
    return net
face=model('face-detection-retail-0004')
points=model('landmarks-regression-retail-0009')
def run(net,img):
    h,w=net.input().shape[-2:]
    x=cv2.resize(img,(w,h)).transpose(2,0,1)[None].astype(np.float32)
    return net([x])[net.output()].copy()

def detect(img):
    h,w=img.shape[:2]
    k=300/max(w,h)
    tw,th=round(w*k),round(h*k)
    left,top=(300-tw)//2,(300-th)//2
    canvas=np.full((300,300,3),114,np.uint8)
    canvas[top:top+th,left:left+tw]=cv2.resize(img,(tw,th),interpolation=cv2.INTER_AREA)
    candidates=[]
    for _,_,score,x,y,r,b in run(face,canvas).reshape(-1,7):
        if score<.82: continue
        x,r=[max(0,min(w,round((float(v)*300-left)/k))) for v in (x,r)]
        y,b=[max(0,min(h,round((float(v)*300-top)/k))) for v in (y,b)]
        if min(r-x,b-y)<45:continue
        candidates.append(((r-x)*(b-y),x,y,r,b))
    result=[]
    for _,x,y,r,b in sorted(candidates,reverse=True)[:6]:
        lm=run(points,img[y:b,x:r]).reshape(5,2).astype(float)
        if not np.isfinite(lm).all() or np.min(lm)<0 or np.max(lm)>1:continue
        if not .18<math.dist(*lm[:2])<.72 or lm[:2,1].mean()>=lm[3:,1].mean():continue
        eyes=[[(x+u*(r-x))/w,(y+v*(b-y))/h] for u,v in lm[:2]]
        result.append(dict(box=[x/w,y/h,r/w,b/h],eyes=eyes))
    return result

def usage():
    # i915 accounts engine time per DRM client, shared by duplicated file descriptors.
    clients={}
    for f in Path('/proc/self/fdinfo').glob('*'):
        try:d=dict(l.split(':',1) for l in f.read_text().splitlines() if ':' in l)
        except OSError:continue
        if 'drm-client-id' in d:
            clients[d['drm-client-id']]=sum(int(v.split()[0]) for k,v in d.items() if k.startswith(('drm-engine-render','drm-engine-compute')))
    return [time.process_time(),resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,sum(clients.values()) if clients else None]

secret=Path('/run/token').read_text().strip()
ctx=ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
ctx.load_cert_chain('/run/cert','/run/key')
class Server(HTTPServer):
    def get_request(self):
        s,addr=self.socket.accept()
        if addr[0]!='192.0.2.20':
            s.close()
            raise OSError()
        s.settimeout(12)
        return ctx.wrap_socket(s,server_side=True),addr
class Handler(BaseHTTPRequestHandler):
    def log_message(self,*args):pass
    def do_POST(self):
        if self.path!='/detect' or not hmac.compare_digest(self.headers.get('Authorization',''),'Bearer '+secret):
            return self.send_error(403)
        try:
            n=int(self.headers['Content-Length'])
            if not 0<n<16000000:raise ValueError()
            data=self.rfile.read(n)
            if not data.startswith(b'\xff\xd8'):raise ValueError()
            img=cv2.imdecode(np.frombuffer(data,np.uint8),cv2.IMREAD_COLOR)
            out=json.dumps(dict(faces=detect(img),usage=usage())).encode()
        except Exception:return self.send_error(422)
        self.send_response(200)
        self.send_header('Content-Type','application/json')
        self.send_header('Content-Length',str(len(out)))
        self.end_headers()
        self.wfile.write(out)
Server(('192.0.2.10',5446),Handler).serve_forever()
