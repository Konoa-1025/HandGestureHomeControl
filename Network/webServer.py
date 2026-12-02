

#? Network/webServer.py
#? Norifumi Konndo
#? 役割：URLごとの処理(http.server / ThreadingHTTPServer)
#! webManagerとしか話さない。ほかのManagerは呼ばない

import json
from pathlib import Path
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

WEB_DIR = Path(__file__).resolve().parent / "web"

#?URL → (返すファイル, 種類)
FILES = {
    "/": ("index.html", "text/html; charset=utf-8"),
    "/style.css": ("style.css", "text/css; charset=utf-8"),
    "/app.js": ("app.js", "text/javascript; charset=utf-8"),
}


class Handler(BaseHTTPRequestHandler):
    get_status = None #?webManagerから渡される「状態を返す関数」

    def do_GET(self):
        #?/api/status：状態をJSONで返す
        if self.path == "/api/status":
            status = Handler.get_status()
            body = json.dumps(status, ensure_ascii=False).encode("utf-8")
            self.send_body(200, "application/json; charset=utf-8", body)

        #?画面のファイルを返す
        elif self.path in FILES:
            file_name, content_type = FILES[self.path]
            body = (WEB_DIR / file_name).read_bytes()
            self.send_body(200, content_type, body)

        else:
            self.send_body(404, "text/plain; charset=utf-8", "Not Found".encode("utf-8"))

    def send_body(self, code, content_type, body):
        self.send_response(code)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store") #?古い画面が残らないようにする
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, format, *args):
        #!アクセスのたびにターミナルにログが出るのを止める(0.5秒ごとに出てしまうため)
        pass


def create_server(host, port, get_status):
    Handler.get_status = get_status
    return ThreadingHTTPServer((host, port), Handler)
