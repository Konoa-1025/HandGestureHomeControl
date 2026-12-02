
#? Managers/webManager.py
#? Norifumi Konndo
#? 役割：mainとwebServer(別スレッド)の間の窓口
#! mainとwebServerがぶつかるのはここだけ。ロックはこのファイルの中だけに置く

import threading
import Utils.logger as p
import Network.webServer as webServer

lock = threading.Lock()
latest_status = {}
server = None


def Initialization(settings):
    global server

    p.info("webManagerを初期化中")

    try:
        host = settings["web"]["host"]
        port = settings["web"]["port"]
        server = webServer.create_server(host, port, get_status)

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


def publish_status(status):
    #?mainから呼ばれる。状態を置いておくだけ
    global latest_status

    new_status = dict(status) #!コピーしてから渡す(mainが後で書き換えても影響しないように)

    with lock:
        latest_status = new_status


def get_status():
    #?webServer(別スレッド)から呼ばれる
    with lock:
        return latest_status


def close():
    global server

    if server is None:
        return

    server.shutdown()     #?serve_foreverを止める
    server.server_close() #?ポートを解放する
    server = None