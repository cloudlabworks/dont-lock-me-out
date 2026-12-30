"""One browser session on a random IPv4 loopback port. No provider connections."""
import hmac
import json
import secrets
import threading
import webbrowser
from http.server import BaseHTTPRequestHandler,ThreadingHTTPServer
from importlib.resources import files
from .model import Conflict

ASSETS={"/":("index.html","text/html"),"/app.js":("app.js","text/javascript"),
        "/app.css":("app.css","text/css"),"/key.svg":("key.svg","image/svg+xml")}

class LocalServer(ThreadingHTTPServer):
    daemon_threads=True
    def __init__(self,store):
        super().__init__(("127.0.0.1",0),Handler)
        self.store=store
        self.key=secrets.token_urlsafe(32)
        self.host="127.0.0.1:"+str(self.server_port)
        self.origin="http://"+self.host

    def handle_error(self,request,client_address):
        pass

class Handler(BaseHTTPRequestHandler):
    def setup(self):
        super().setup()
        self.connection.settimeout(6)

    def log_message(self,*args):
        pass

    def reply(self,status,data,mime="application/json"):
        raw=data if isinstance(data,bytes) else json.dumps(data).encode()
        self.send_response(status)
        for h,v in {"Cache-Control":"no-store","Referrer-Policy":"no-referrer","X-Content-Type-Options":"nosniff",
                    "Cross-Origin-Resource-Policy":"same-origin","X-Frame-Options":"DENY",
                    "Content-Security-Policy":"default-src 'none'; style-src 'self'; script-src 'self'; connect-src 'self'; img-src 'self'; frame-ancestors 'none'; base-uri 'none'; form-action 'none'",
                    "Content-Type":mime+"; charset=utf-8","Content-Length":str(len(raw))}.items():
            self.send_header(h,v)
        self.end_headers()
        self.wfile.write(raw)

    def local(self):
        return (self.headers.get_all("Host")==[self.server.host]
            and self.headers.get_all("Origin") in (None,[self.server.origin])
            and self.headers.get("Sec-Fetch-Site") in (None,"none","same-origin"))

    def allowed(self):
        key=self.headers.get("X-Session","")
        return self.local() and key.isascii() and hmac.compare_digest(key,self.server.key)

    def do_GET(self):
        if not self.local():return self.reply(403,{})
        if self.path in ASSETS:
            name,mime=ASSETS[self.path]
            return self.reply(200,files(__package__).joinpath('static',name).read_bytes(),mime)
        if not self.allowed():return self.reply(403,{"error":"Open the current link printed by the app."})
        if self.path=="/api/state":return self.reply(200,self.server.store.snapshot())
        if self.path=="/api/export":
            if self.server.store.demo:return self.reply(409,{"error":"Sample data stays in the demo."})
            return self.reply(200,{"format":"dlmo-1","items":self.server.store.read()[1]})
        return self.reply(404,{})

    def do_POST(self):
        if not self.allowed() or self.headers.get('Origin')!=self.server.origin:return self.reply(403,{})
        if self.path!='/api/state':return self.reply(404,{})
        if self.headers.get("Content-Type")!="application/json" or self.headers.get("Transfer-Encoding"):
            return self.reply(415,{})
        try:
            n=int(self.headers.get("Content-Length","0"))
            if n<1 or n>524288:return self.reply(413,{})
            value=json.loads(self.rfile.read(n).decode('utf-8'))
        except (ValueError,RecursionError):return self.reply(400,{"error":"Invalid document."})
        try:
            self.server.store.change(value)
        except Conflict as exc:return self.reply(409,{"error":str(exc)})
        except (TypeError,ValueError) as exc:
            # Do not reflect database content, dates or server exceptions.
            msg=str(exc) if type(exc) is ValueError and str(exc).endswith('.') and len(str(exc))<120 else 'Check the dates and format.'
            return self.reply(400,{"error":msg})
        return self.reply(200,self.server.store.snapshot())

def serve(store,browser=True):
    with LocalServer(store) as app:
        url=app.origin+"/#"+app.key
        print("Private session link (keep it local). Press Ctrl+C to stop.",flush=True)
        print(url,flush=True)
        if browser:
            threading.Timer(0.25,webbrowser.open,args=(url,)).start()
        try:app.serve_forever()
        except KeyboardInterrupt:pass
