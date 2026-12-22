import unittest, threading, urllib.request, json
from http.server import ThreadingHTTPServer
from app import Handler, health
class AppTests(unittest.TestCase):
    def test_health(self): self.assertEqual(health()["status"],"ok")
    def test_http(self):
        server=ThreadingHTTPServer(("127.0.0.1",0),Handler)
        thread=threading.Thread(target=server.serve_forever,daemon=True);thread.start()
        try:
            with urllib.request.urlopen(f"http://127.0.0.1:{server.server_port}/health") as r:
                self.assertEqual(json.load(r)["status"],"ok")
            with urllib.request.urlopen(f"http://127.0.0.1:{server.server_port}/") as r:
                self.assertIn(b"Application deployed successfully",r.read())
        finally: server.shutdown();server.server_close();thread.join()
