

#? Network/webServer.py
#? Norifumi Konndo
#? 役割：URLごとの処理(http.server / ThreadingHTTPServer)
#! webManagerとしか話さない。ほかのManagerは呼ばない

import json
import time
from pathlib import Path
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

WEB_DIR = Path(__file__).resolve().parent / "web"
BOUNDARY = "frame" #?MJPEGの区切り線の名前

#?URL → (返すファイル, 種類)
FILES = {
    "/": ("index.html", "text/html; charset=utf-8"),
    "/style.css": ("style.css", "text/css; charset=utf-8"),
    "/app.js": ("app.js", "text/javascript; charset=utf-8"),
}


class Handler(BaseHTTPRequestHandler):
    get_status = None #?webManagerから渡される「状態を返す関数」
    get_frame = None  #?webManagerから渡される「映像を返す関数」
    def do_GET(self):
        #?/api/status：状態をJSONで返す
        if self.path == "/api/status":
            status = Handler.get_status()
            body = json.dumps(status, ensure_ascii=False).encode("utf-8")
            self.send_body(200, "application/json; charset=utf-8", body)

        #?/stream.mjpg：映像を送り続ける
        elif self.path == "/stream.mjpg":
            self.send_stream()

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

    def send_stream(self):
        self.send_response(200)
        self.send_header("Content-Type", f"multipart/x-mixed-replace; boundary={BOUNDARY}")
        self.send_header("Cache-Control", "no-store")
        self.end_headers()

        last_number = None

        try:
            while True:
                number, jpeg = Handler.get_frame()

                #?まだ新しいフレームがないときは少し待つ
                if jpeg is None or number == last_number:
                    time.sleep(0.02)
                    continue

                last_number = number
                self.wfile.write(f"--{BOUNDARY}\r\n".encode("utf-8"))
                self.wfile.write(b"Content-Type: image/jpeg\r\n")
                self.wfile.write(f"Content-Length: {len(jpeg)}\r\n\r\n".encode("utf-8"))
                self.wfile.write(jpeg)
                self.wfile.write(b"\r\n")

        except (BrokenPipeError, ConnectionResetError):
            #?スマホが画面を閉じたとき。送るのをやめるだけでよい
            pass

    def log_message(self, format, *args):
        #!アクセスのたびにターミナルにログが出るのを止める(0.5秒ごとに出てしまうため)
        pass


def create_server(host, port, get_status, get_frame):
    Handler.get_status = get_status
    Handler.get_frame = get_frame
    return ThreadingHTTPServer((host, port), Handler)
