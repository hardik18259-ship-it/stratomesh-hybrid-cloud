import json, os, socket
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

def health():
    return {"status":"ok","application":"CloudBridge sample","version":os.getenv("APP_VERSION","dev"),"host":socket.gethostname()}

class Handler(BaseHTTPRequestHandler):
    def do_GET(self):
        if self.path=="/health":
            data=json.dumps(health()).encode()
            self.send_response(200); self.send_header("Content-Type","application/json"); self.send_header("Content-Length",str(len(data))); self.end_headers(); self.wfile.write(data)
        elif self.path=="/":
            h=health()
            from html import escape
            html=f"""<!doctype html><html><meta name=viewport content="width=device-width,initial-scale=1"><title>CloudBridge sample</title><body style="background:#eef3fa;font-family:system-ui;color:#142c4c;padding:4vw"><main style="background:white;max-width:680px;margin:auto;border-radius:18px;padding:32px"><small>CloudBridge / Sample application</small><h1>Application deployed successfully</h1><p style="color:#047857">● Healthy</p><p>Container host: <b>{escape(h['host'])}</b></p><p>Build version: <b>{escape(h['version'])}</b></p><p>This application runs on the selected hybrid cloud target.</p><a href="/health">Health endpoint</a></main></body></html>""".encode()
            self.send_response(200);self.send_header("Content-Type","text/html; charset=utf-8");self.send_header("Content-Length",str(len(html)));self.end_headers();self.wfile.write(html)
        else: self.send_error(404)
if __name__=="__main__":
    ThreadingHTTPServer(("0.0.0.0",8081),Handler).serve_forever()
