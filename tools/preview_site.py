"""Serve only the static Pelagos reader on loopback under its public subpath."""
from http.server import ThreadingHTTPServer,SimpleHTTPRequestHandler
from urllib.parse import urlsplit,unquote
from pathlib import Path
import mimetypes
ROOT=Path(__file__).resolve().parents[1]
class Handler(SimpleHTTPRequestHandler):
    def list_directory(self,path):self.send_error(404)
    def log_message(self,*a):pass
    def translate_path(self,path):
        u=unquote(urlsplit(path).path)
        if u.startswith('/pelagos/'):
            file=(ROOT/(u[len('/pelagos/'):] or 'index.html')).resolve()
            if file==ROOT/'index.html' or any(ROOT/sub in file.parents for sub in ('public','catalog')):
                return str(file)
        return str(ROOT/'.missing')
mimetypes.add_type('text/javascript','.js')
ThreadingHTTPServer.request_queue_size=128
ThreadingHTTPServer(('127.0.0.1',8775),Handler).serve_forever()
