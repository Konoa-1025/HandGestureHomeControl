
#? Managers/webManager.py
#? Norifumi Konndo
#? 役割：mainとwebServer(別スレッド)の間の窓口
#! mainとwebServerがぶつかるのはここだけ。ロックはこのファイルの中だけに置く

import threading
import Utils.logger as p
import Network.webServer as webServer

lock = threading.Lock()
latest_status = {}
latest_frame = None #?最新のJPEG
frame_number = 0   #?何枚目か(新しいフレームかどうかを見分けるため)
server = None


def Initialization(settings):
    global server

    p.info("webManagerを初期化中")

    try:
        host = settings["web"]["host"]
        port = settings["web"]["port"]
        server = webServer.create_server(host, port, get_status, get_frame)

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


def close():
    global server

    if server is None:
        return

    server.shutdown()     #?serve_foreverを止める
    server.server_close() #?ポートを解放する
    server = None