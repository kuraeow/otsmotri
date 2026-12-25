"""Photo Cleaner for the web host. The browser never receives the Immich API keys."""
import hmac
import ipaddress
import json
import mimetypes
import os
import re
import ssl
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlsplit
from uuid import uuid4

from client import call

ADDRESS = ('192.0.2.10', 5443)
HOST = '%s:%s' % ADDRESS
ORIGIN = 'https://' + HOST
LAN = ipaddress.ip_network('192.0.2.0/24')
VM = '192.0.2.20'
DATA = Path('/var/lib/photo-cleaner')
SITE = Path('site').resolve()
WRITE = 'Bearer ' + Path('write').read_text().strip()


class Server(ThreadingHTTPServer):
    def verify_request(self, request, address):
        return ipaddress.ip_address(address[0]) in LAN

    def get_request(self):
        sock, address = super().get_request()
        sock.settimeout(25)
        return context.wrap_socket(sock, server_side=True, do_handshake_on_connect=False), address


class Handler(BaseHTTPRequestHandler):
    def log_message(self, *args):
        pass

    def end_headers(self):
        self.send_header('X-Content-Type-Options', 'nosniff')
        self.send_header('Cache-Control', 'private, no-store')
        self.send_header('Cross-Origin-Resource-Policy', 'same-origin')
        self.send_header('X-Frame-Options', 'DENY')
        self.send_header('Referrer-Policy', 'no-referrer')
        self.send_header('Content-Security-Policy', "default-src 'self'; script-src 'self' 'unsafe-inline'; style-src 'self' 'unsafe-inline'; img-src 'self' data: blob:; font-src 'self' data:; frame-ancestors 'none'; base-uri 'self'; form-action 'self'")
        super().end_headers()

    def reply(self, doc, code=200):
        data = json.dumps(doc).encode()
        self.send_response(code)
        self.send_header('Content-Type', 'application/json')
        self.send_header('Content-Length', str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def valid_host(self):
        return self.headers.get_all('Host') == [HOST]

    def body(self, limit):
        size = int(self.headers.get('Content-Length', '0'))
        if not 0 < size <= limit or self.headers.get('Transfer-Encoding'):
            raise ValueError()
        data = self.rfile.read(size)
        if len(data) != size:
            raise ValueError()
        return data

    def do_GET(self):
        if not self.valid_host():
            return self.send_error(403)
        path = urlsplit(self.path).path
        if path == '/api':
            doc = json.loads((DATA/'groups.json').read_bytes())
            doc['readonly'] = True
            try:
                info = call('status')
                if isinstance(info.get('trash'), list) and info.get('days', 0) >= 30:
                    doc.update(trash=info['trash'], days=info['days'], readonly=False)
            except (ValueError, OSError):
                pass
            return self.reply(doc)
        if re.fullmatch('/previews/[0-9a-f-]{36}[.]jpg', path):
            file = DATA / path[10:]
        elif path in ('/', '/icon.svg') or re.fullmatch('/_app/[a-zA-Z0-9_./-]+', path):
            file = (SITE / (path[1:] or 'index.html')).resolve()
            if not file.is_relative_to(SITE):
                return self.send_error(404)
        else:
            return self.send_error(404)
        if not file.is_file() or file.is_symlink():
            return self.send_error(404)
        with file.open('rb') as f:
            self.send_response(200)
            self.send_header('Content-Type', mimetypes.guess_type(str(file))[0] or 'application/octet-stream')
            self.send_header('Content-Length', str(os.fstat(f.fileno()).st_size))
            self.end_headers()
            while chunk := f.read(65536):
                self.wfile.write(chunk)

    def do_POST(self):
        if (not self.valid_host() or self.path != '/api'
                or self.headers.get_all('Origin') != [ORIGIN]
                or self.headers.get('Content-Type') != 'application/json'
                or self.headers.get('X-Photo-Cleaner') != 'confirm'):
            return self.send_error(403)
        try:
            doc = json.loads(self.body(64000))
            action = doc['action']
            if action not in ('review','quick','restore') or not isinstance(doc['ids'], list):
                return self.send_error(400)
            result = call(action, doc['ids'], doc['version'])
            if not result.get('ok'):
                return self.reply(result, 409)
            self.reply(call('status'))
        except (KeyError, ValueError, TypeError, OSError):
            self.reply({'error':'Обновите страницу и проверьте корзину в Immich.'}, 502)

    def do_PUT(self):
        if (not self.valid_host() or self.client_address[0] != VM
                or not hmac.compare_digest(self.headers.get('Authorization',''), WRITE)):
            return self.send_error(403)
        try:
            body = self.body(16000000)
            if self.path == '/sync/api':
                doc = json.loads(body)
                if doc['readonly'] is not True or not isinstance(doc['groups'], list):
                    raise ValueError()
                file = DATA / 'groups.json'
            elif re.fullmatch('/sync/previews/[0-9a-f-]{36}[.]jpg', self.path) and body.startswith(b'\xff\xd8'):
                file = DATA / self.path.split('/')[-1]
            else:
                return self.send_error(404)
            tmp = DATA / (str(uuid4()) + '.tmp')
            tmp.write_bytes(body)
            tmp.replace(file)
            self.send_response(204)
            self.end_headers()
        except (ValueError, TypeError, KeyError):
            self.send_error(400)


if __name__ == '__main__':
    context = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
    context.load_cert_chain('cert', 'key')
    Server(ADDRESS, Handler).serve_forever()
