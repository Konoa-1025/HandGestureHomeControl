
#? Managers/webManager.py
#? Norifumi Konndo
#? 役割：mainとwebServer(別スレッド)の間の窓口
#! mainとwebServerがぶつかるのはここだけ。ロックはこのファイルの中だけに置く

import copy
import socket
import threading
import Utils.logger as p
import Network.webServer as webServer

lock = threading.Lock()
latest_status = {}
latest_frame = None #?最新のJPEG
frame_number = 0   #?何枚目か(新しいフレームかどうかを見分けるため)
latest_settings = {} #?設定画面に見せるもの(パスワードなし)
latest_home = {} #?「家電」タブに見せるもの(家電の状態・コンボ一覧)
pending_changes = [] #?スマホから届いて、まだmainが受け取っていない変更
server = None
web_host = None #?URLを表示するときに使う
web_port = None


def Initialization(settings):
    global server
    global web_host
    global web_port

    p.info("webManagerを初期化中")

    try:
        host = settings["web"]["host"]
        port = settings["web"]["port"]
        web_host = host
        web_port = port
        server = webServer.create_server(host, port, {
            "get_status": get_status,
            "get_frame": get_frame,
            "get_settings": get_settings,
            "get_home": get_home,
            "get_logs": get_logs,
            "read_log_file": p.read_log_file,
            "put_change": put_change,
        })

    except KeyError as error:
        p.error(f"webの設定が見つかりません: {error}")
        return False

    except OSError as error:
        #!ポートがほかのプログラムに使われているときなど
        p.error(f"webサーバーを起動できませんでした: {error}")
        return False

    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()

    p.success(f"webManagerの初期化完了 (ポート{port})")
    return True


def get_local_ip():
    #?このパソコンの、同じWi-Fiの中での住所(IP)を調べる
    #?UDPで外に「つなぐふり」をすると、OSがどの住所から出るかを選んでくれるので、それを読む
    #!UDPはconnectしてもデータを送らないので、インターネットがないWi-Fi(KST_HEMS)でも使える
    sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)

    try:
        sock.connect(("10.255.255.255", 1))
        ip = sock.getsockname()[0]
    except OSError:
        ip = None
    finally:
        sock.close()

    return ip


def show_urls():
    #?mainから呼ばれる。画面を開くURLをコンソール(ログ)に表示する
    if web_port is None:
        return

    #?0.0.0.0以外(例：127.0.0.1)にしているときは、その住所でしか開けない
    if web_host != "0.0.0.0":
        p.success(f"画面のURL: http://{web_host}:{web_port}")
        return

    p.success(f"このパソコンで見る: http://localhost:{web_port}")

    ip = get_local_ip()

    if ip is None or ip.startswith("127."):
        p.warning("Wi-Fiの住所が分からないため、スマホ用のURLを表示できません")
        return

    p.success(f"スマホで見る(同じWi-Fi): http://{ip}:{web_port}")


def publish_status(status):
    #?mainから呼ばれる。状態を置いておくだけ
    global latest_status

    #!中身(操作の記録などのリスト)までコピーしてから渡す(mainが後で書き換えても影響しないように)
    #!dict(status)だと外側だけのコピーになり、中のリストはmainと同じものを指してしまう
    new_status = copy.deepcopy(status)

    with lock:
        latest_status = new_status


def get_status():
    #?webServer(別スレッド)から呼ばれる
    with lock:
        return latest_status

def publish_frame(jpeg):
    #?mainから呼ばれる。映像を置いておくだけ
    global latest_frame, frame_number

    with lock:
        latest_frame = jpeg
        frame_number += 1


def get_frame():
    #?webServer(別スレッド)から呼ばれる
    with lock:
        return frame_number, latest_frame


def publish_settings(settings_view):
    #?mainから呼ばれる。設定画面に見せるものを置いておく
    global latest_settings

    with lock:
        latest_settings = settings_view


def get_settings():
    #?webServer(別スレッド)から呼ばれる
    with lock:
        return latest_settings


def publish_home(home_view):
    #?mainから呼ばれる。「家電」タブに見せるものを置いておく
    global latest_home

    new_home = copy.deepcopy(home_view) #!中のリストまでコピーしてから置く

    with lock:
        latest_home = new_home


def get_home():
    #?webServer(別スレッド)から呼ばれる
    with lock:
        return latest_home


def get_logs():
    #?webServer(別スレッド)から呼ばれる。ロックはlogger.pyの中にある
    return {"lines": p.get_recent_logs(), "files": p.list_log_files()}


def put_change(change):
    #?webServer(別スレッド)から呼ばれる。変更を置いておくだけ。実際に変えるのはmain
    with lock:
        pending_changes.append(change)


def get_changes():
    #?mainから呼ばれる。届いている変更をすべて受け取って、空にする
    global pending_changes

    with lock:
        changes = pending_changes
        pending_changes = []
    return changes


def close():
    global server

    if server is None:
        return

    server.shutdown()     #?serve_foreverを止める
    server.server_close() #?ポートを解放する
    server = None