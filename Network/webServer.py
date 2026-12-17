

#? Network/webServer.py
#? Norifumi Konndo
#? 役割：URLごとの処理(http.server / ThreadingHTTPServer)
#! webManagerとしか話さない。ほかのManagerは呼ばない

import json
import time
from pathlib import Path
from urllib.parse import urlparse, parse_qs
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

WEB_DIR = Path(__file__).resolve().parent / "web"
BOUNDARY = "frame" #?MJPEGの区切り線の名前
MAX_BODY = 100_000 #!POSTで受け取る大きさの上限(バイト)

#?URL → (返すファイル, 種類)
FILES = {
    "/": ("index.html", "text/html; charset=utf-8"),
    "/style.css": ("style.css", "text/css; charset=utf-8"),
    "/app.js": ("app.js", "text/javascript; charset=utf-8"),
    "/research.json": ("research.json", "application/json; charset=utf-8"), #?課題研究の指示書
}


#?録画映像のボタン(/api/movie の action)
MOVIE_ACTIONS = ["start", "stop", "pause", "resume", "restart", "loop", "send", "refresh"]


def get_movie_change(data):
    #?/api/movie の中身を確かめて、mainに渡す形にする。おかしいときはNone
    #?start：name(動画の名前)が必要 / loop・send：value(True/False)が必要
    action = data.get("action")
    if action not in MOVIE_ACTIONS:
        return None

    change = {"type": "movie", "action": action}

    if action == "start":
        name = data.get("name")
        if not isinstance(name, str) or len(name) == 0 or len(name) > 200:
            return None
        change["name"] = name #!本当に一覧にある名前かは、mainがconfigLoaderで確かめる

    if action == "loop" or action == "send":
        if not isinstance(data.get("value"), bool):
            return None
        change["value"] = data["value"]

    return change


#?表示(/api/view)の「指差し」の選択肢(Utils/configLoader.py の POINTING_MODES と合わせる)
POINTING_MODES = ["off", "eight_directions", "angle"]


def get_view_change(data):
    #?/api/view の中身を確かめて、mainに渡す形にする。おかしいときはNone
    if data.get("pointing") not in POINTING_MODES:
        return None
    if not isinstance(data.get("draw_pointing"), bool):
        return None
    if not isinstance(data.get("window"), bool):
        return None
    if not isinstance(data.get("crop"), bool):
        return None

    return {"type": "view", "pointing": data["pointing"], "draw_pointing": data["draw_pointing"],
            "window": data["window"], "crop": data["crop"]}


def get_item(data):
    #?指示書の項目番号(例："4.6.2")を取り出す。ないとき・おかしいときはNone
    item = data.get("item")
    if isinstance(item, str) and 0 < len(item) <= 20:
        return item
    return None


class Handler(BaseHTTPRequestHandler):
    functions = {} #?webManagerから渡される関数(get_status, get_frame, get_settings, get_home, get_logs, read_log_file, put_change)

    def do_GET(self):
        url = urlparse(self.path) #?"/api/logs/file?name=xxx" を、パスとクエリ(?の後ろ)に分ける
        path = url.path

        #?/api/status：状態をJSONで返す
        if path == "/api/status":
            self.send_json(200, Handler.functions["get_status"]())

        #?/api/settings：今の設定(パスワードなし)と選択肢
        elif path == "/api/settings":
            self.send_json(200, Handler.functions["get_settings"]())

        #?/api/home：家電の状態とコンボの一覧(「家電」タブ)
        elif path == "/api/home":
            self.send_json(200, Handler.functions["get_home"]())

        #?/api/logs：直近のログとログファイルの一覧
        elif path == "/api/logs":
            self.send_json(200, Handler.functions["get_logs"]())

        #?/api/logs/file?name=xxx.log：ログファイルの中身
        elif path == "/api/logs/file":
            name = parse_qs(url.query).get("name", [""])[0]
            text = Handler.functions["read_log_file"](name)
            if text is None:
                self.send_body(404, "text/plain; charset=utf-8", "Not Found".encode("utf-8"))
            else:
                self.send_body(200, "text/plain; charset=utf-8", text.encode("utf-8"))

        #?/stream.mjpg：映像を送り続ける
        elif path == "/stream.mjpg":
            self.send_stream()

        #?画面のファイルを返す
        elif path in FILES:
            file_name, content_type = FILES[path]
            body = (WEB_DIR / file_name).read_bytes()
            self.send_body(200, content_type, body)

        else:
            self.send_body(404, "text/plain; charset=utf-8", "Not Found".encode("utf-8"))

    def do_POST(self):
        #?スマホからの変更。ここでは「置いておく」だけで、実際に変えるのはmain
        path = urlparse(self.path).path
        data = self.read_json()

        if data is None or not isinstance(data, dict):
            self.send_json(400, {"ok": False, "message": "JSONが正しくありません"})
            return

        if path == "/api/settings":
            change = {"type": "settings", "data": data}
        elif path == "/api/logs/delete" and isinstance(data.get("name"), str):
            change = {"type": "delete_log", "name": data["name"]}
        elif path == "/api/restart":
            change = {"type": "restart"}
        elif path == "/api/stop":
            change = {"type": "stop"}
        elif path == "/api/experiment/start" and data.get("experiment") in ("gesture", "pointing", "combo") \
                and isinstance(data.get("count"), int) and 1 <= data["count"] <= 20:
            #?itemは指示書の項目番号(なくてもよい)。ファイル名に入る
            change = {"type": "experiment_start", "experiment": data["experiment"], "count": data["count"],
                      "item": get_item(data)}
        elif path == "/api/experiment/stop":
            change = {"type": "experiment_stop"}
        elif path == "/api/record/start" and isinstance(data.get("name"), str):
            change = {"type": "record_start", "name": data["name"]}
        elif path == "/api/record/stop":
            change = {"type": "record_stop"}
        elif path == "/api/status_log/start":
            change = {"type": "status_log_start", "item": get_item(data)}
        elif path == "/api/status_log/stop":
            change = {"type": "status_log_stop"}
        elif path == "/api/view" and get_view_change(data) is not None:
            change = get_view_change(data)
        elif path == "/api/movie" and get_movie_change(data) is not None:
            change = get_movie_change(data)
        elif path == "/api/check" and isinstance(data.get("id"), str) and len(data["id"]) <= 20 \
                and isinstance(data.get("done"), bool):
            change = {"type": "check", "id": data["id"], "done": data["done"]}
        else:
            self.send_json(404, {"ok": False, "message": "Not Found"})
            return

        Handler.functions["put_change"](change)
        #?202：受け付けた(まだ反映はしていない)
        self.send_json(202, {"ok": True})

    def read_json(self):
        #?POSTの本文を読んでJSONにする。だめならNone
        try:
            length = int(self.headers.get("Content-Length", 0))
        except ValueError:
            return None
        if length <= 0 or length > MAX_BODY:
            return None
        try:
            return json.loads(self.rfile.read(length).decode("utf-8"))
        except (ValueError, UnicodeDecodeError):
            return None

    def send_json(self, code, data):
        body = json.dumps(data, ensure_ascii=False).encode("utf-8")
        self.send_body(code, "application/json; charset=utf-8", body)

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
                number, jpeg = Handler.functions["get_frame"]()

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


def create_server(host, port, functions):
    Handler.functions = functions
    return ThreadingHTTPServer((host, port), Handler)
