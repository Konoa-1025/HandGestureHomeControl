
#? Managers/cameraManager.py
#? Norifumi Konndo

import cv2
import time
import platform
import subprocess
from pathlib import Path
import Utils.logger as p

settings = {}
captures = {}
current_resolution = "1920x1080"
url = None
flip = "none" #?none:変更なし horizontal:左右反転 vertical:上下反転 Both:左右上下反転
FLIP_CODE = {"horizontal":1,"vertical":0,"both":-1}

#?---------- 録画映像(webから選んで流す) ----------
#?流している間は、frontのカメラの代わりに動画のフレームを返す(カメラは開いたまま、読まないだけ)
movie_capture = None     #?動画(cv2.VideoCapture)。流していないときはNone
movie_name = None        #?動画のファイル名(webに見せる)
movie_fps = 30.0         #?動画の1秒あたりの枚数
movie_frame_count = 0    #?動画の全部の枚数
movie_next_index = 0     #?次に読むのは何枚目か(0から)
movie_started_at = 0.0   #?0枚目を出した(ことにする)時刻。ここからの経過時間で「今は何枚目か」を決める
movie_paused = False     #?一時停止中か
movie_ended = False      #?最後まで来て止まっているか(くり返さないとき)
movie_loop = True        #?最後まで来たら最初に戻るか
movie_last_frame = None  #?最後に読んだフレーム(一時停止中・進みすぎのときに、もう一度返す)
MOVIE_MAX_SKIP = 10      #?1回で飛ばす枚数の上限(4Kの動画だと飛ばすのも重いので)

#?webcamの開き方(OpenCVのバックエンド)はOSごとに違う
#?Windows:MSMF  Darwin(Mac):AVFoundation  Linux(Jetson):V4L2
WEBCAM_BACKEND = {
    "Windows": cv2.CAP_MSMF,
    "Darwin": cv2.CAP_AVFOUNDATION,
    "Linux": cv2.CAP_V4L2,
}

def Initialization(config):
    p.info("cameraManagerを初期化中")

    global settings
    settings = config.get("camera")

    if not settings:
        p.error("cameraManagerの設定が見つかりません")
        return False

    if not set_flip(settings.get("flip","none")):
        return False

    p.success("cameraManagerの初期化完了")
    return True

def set_flip(new_flip):
    global flip

    if new_flip != "none" and new_flip not in FLIP_CODE:
        p.error(f"反転の設定が正しくありません:{new_flip}")
        return False

    flip = new_flip
    p.info(f"カメラの反転:{flip}")
    return True


def make_url(camera, resolution=None):
    camera_type = str(camera.get("type", "")).lower()
    connection = camera.get("connection", {})

    if camera_type == "axis":
        host = connection.get("host")
        username = connection.get("username")
        password = connection.get("password")

        if not host or not username or not password:
            return None

        if resolution is None:
            resolution = current_resolution

        url = (
            f"http://{username}:{password}@{host}"
            f"/axis-cgi/mjpg/video.cgi"
            f"?resolution={resolution}"
        )
        #!パスワードはログに出さない(ログはファイルとwebにも残るため)
        p.info(f"Camera URL:http://{username}:****@{host}/axis-cgi/mjpg/video.cgi?resolution={resolution}")

        return url
    if camera_type in ("url", "iphone"):
        return connection.get("url")
    
    if camera_type == "movie":
        if camera.get("movie") is not True:
            #p.warning("録画映像を使用するにはmovieをtrueにしてください")
            return None

        movie_path = connection.get("path")

        if not isinstance(movie_path, str) or not movie_path.strip():
            p.warning("connection.pathに動画パスが設定されていません")
            return None

        path = Path(movie_path).expanduser()

        # 相対パスはプロジェクト直下を基準にする
        if not path.is_absolute():
            path = Path(__file__).resolve().parent.parent / path

        if not path.is_file():
            p.warning(f"動画ファイルが見つかりません: {path}")
            return None

        return str(path)
    return None

def get_webcam_backend():
    #?いま動いているOSの名前を取る(Windows / Darwin / Linux)
    os_name = platform.system()

    if os_name in WEBCAM_BACKEND:
        p.info(f"webcamを{os_name}用の開き方で開きます")
        return WEBCAM_BACKEND[os_name]

    #!知らないOSのときは、OpenCVに選んでもらう
    p.warning(f"このOS用の開き方がないため、OpenCVに任せます:{os_name}")
    return cv2.CAP_ANY

def set_webcam(capture, connection):
    #?映像の形式・解像度・FPSを指定する
    #!開いた後にかける。この後に開き直すと、ここで指定したものが消える
    capture.set(cv2.CAP_PROP_FOURCC,cv2.VideoWriter_fourcc(*"MJPG"))
    capture.set(cv2.CAP_PROP_FRAME_WIDTH,connection.get("width", 1280))
    capture.set(cv2.CAP_PROP_FRAME_HEIGHT,connection.get("height", 720))
    capture.set(cv2.CAP_PROP_FPS,connection.get("fps", 60))
    capture.set(cv2.CAP_PROP_BUFFERSIZE,1)

    #?本当にその設定になったか(カメラが対応していないと別の値になる)
    width = int(capture.get(cv2.CAP_PROP_FRAME_WIDTH))
    height = int(capture.get(cv2.CAP_PROP_FRAME_HEIGHT))
    fps = capture.get(cv2.CAP_PROP_FPS)
    p.info(f"webcamの設定:{width}x{height} {fps}fps")

def set_fps_priority(device_id):
    #?Linuxだけ：暗いときにカメラがfpsを下げないようにする(露光よりfpsを優先)
    #!OpenCVにはこの設定がないので、v4l2-ctl(v4l-utils)を呼ぶ。抜き差し・再起動で元に戻るので、開くたびにかける
    if platform.system() != "Linux":
        return
    try:
        subprocess.run(
            ["v4l2-ctl", "-d", f"/dev/video{device_id}", "-c", "exposure_auto_priority=0"],
            check=True, capture_output=True, timeout=3
        )
        p.info("webcamをfps優先にしました(exposure_auto_priority=0)")
    except (FileNotFoundError, subprocess.SubprocessError) as error:
        p.warning(f"webcamをfps優先にできませんでした(v4l-utilsが必要): {error}")

def try_open(camera):
    camera_id = camera.get("id", "unknown_camera")
    display_name = camera.get("display_name", camera_id)
    camera_type = str(camera.get("type", "")).lower()
    connection = camera.get("connection", {})

    try:
        if camera_type in ("axis", "url", "iphone","movie"):
            source = make_url(camera)
            if not source:
                p.warning(
                    f"{display_name}の接続URLが設定されていません"
                )
                return None

            p.info(f"{display_name}に接続中")
            capture = cv2.VideoCapture(source)

        elif camera_type == "webcam":
            source = int(connection.get("device_id", 0))

            p.info(f"{display_name}に接続中")
            #!Windows専用のMSMFで固定するとMac・Jetsonで開けないので、OSに合わせて選ぶ
            capture = cv2.VideoCapture(source,get_webcam_backend())

        else:
            p.warning(
                f"{display_name}のカメラ形式が不明です: "
                f"{camera_type}"
            )
            return None

        if not capture.isOpened():
            p.error(f"{display_name}を開くことができませんでした")
            capture.release()
            return None

        #?webcamだけ、開けた後に解像度などを指定する
        if camera_type == "webcam":
            set_webcam(capture, connection)
            set_fps_priority(source) #!C922は暗いと24fpsまで落ちるため

        p.success(f"{display_name}への接続に成功しました")
        if display_name == "iPhoneカメラ":
            p.debug("Macbookで起動してる場合は上部のカメラとして動く可能性があります。")
        return capture
    
    except (TypeError, ValueError) as error:
        p.error(
            f"{display_name}の設定値が不正です: {error}"
        )
        return None
    
    except Exception as error:
        p.error(
            f"{display_name}への接続中にエラーが発生しました: "
            f"{error}"
        )
        return None

def start_camera():
    global captures

    stop_camera()
    captures = {}

    camera_sources = settings.get("sources")

    if camera_sources is None:
        p.error(
            "camera.sourcesが設定されていません。"
            "user_config.jsonのcamera階層を確認してください"
        )
        return False

    if not isinstance(camera_sources, list):
        p.error("camera.sourcesは配列で指定してください")
        return False

    if not camera_sources:
        p.error("camera.sourcesにカメラが登録されていません")
        return False

    for camera in camera_sources:
        if not camera.get("enabled", True):
            continue

        camera_id = camera.get("id")

        if not camera_id:
            p.warning("IDが設定されていないカメラをスキップしました")
            continue

        if camera_id in captures:
            p.warning(f"カメラIDが重複しています: {camera_id}")
            continue

        capture = try_open(camera)

        if capture is None:
            continue

        captures[camera_id] = capture

    if not captures:
        p.error("有効なカメラを開くことができませんでした")
        return False

    p.success(f"{len(captures)}台のカメラを開始しました")
    return True

def get_capture(camera_id):
    return captures.get(camera_id)

def read_frame(camera_id):
    #?録画映像を流しているときは、frontの代わりに動画のフレームを返す
    if camera_id == "front" and movie_capture is not None:
        frame = read_movie_frame()
        if frame is None:
            return None
        #!反転処理(カメラと同じようにかける)
        if flip in FLIP_CODE:
            frame = cv2.flip(frame,FLIP_CODE[flip])
        return frame

    capture = captures.get(camera_id)

    if capture is None:
        return None

    success, frame = capture.read()

    if not success:
        p.warning(
            f"{camera_id}からフレームを取得できませんでした"
        )
        return None

    #!反転処理
    if flip in FLIP_CODE:
        frame = cv2.flip(frame,FLIP_CODE[flip])

    return frame

def stop_camera(camera_id=None):
    global captures

    if camera_id is None:
        close_movie() #?全部止めるときは、録画映像も止める

    if camera_id is not None:
        capture = captures.pop(camera_id, None)
        if capture is None:
            return False
        capture.release()
        p.info(f"{camera_id}を停止しました")
        return True

    for current_id, capture in list(captures.items()):
        try:
            capture.release()
            p.info(f"{current_id}を停止しました")
        except Exception as error:
            p.warning(
                f"{current_id}の停止中にエラーが発生しました: "
                f"{error}"
            )

    captures = {}
    return True


#?---------- 録画映像 ----------

def open_movie(path, name):
    #?mainから呼ばれる。動画を開いて、frontの代わりに流し始める。返り値：開けたらTrue
    global movie_capture, movie_name, movie_fps, movie_frame_count
    global movie_paused, movie_ended, movie_last_frame

    close_movie() #?前の動画が開いていたら閉じる

    capture = cv2.VideoCapture(path)
    if not capture.isOpened():
        p.error(f"動画を開けませんでした: {name}")
        capture.release()
        return False

    movie_fps = capture.get(cv2.CAP_PROP_FPS)
    if movie_fps <= 0:
        movie_fps = 30.0 #!fpsが読めない動画もあるので、そのときは30にする
    movie_frame_count = int(capture.get(cv2.CAP_PROP_FRAME_COUNT))

    movie_capture = capture
    movie_name = name
    movie_paused = False
    movie_ended = False
    movie_last_frame = None
    restart_movie()

    p.success(f"録画映像を流します: {name}（{movie_fps:.1f}fps・{movie_frame_count}枚）")
    return True


def close_movie():
    #?動画を閉じて、カメラに戻す
    global movie_capture, movie_name, movie_last_frame

    if movie_capture is None:
        return

    movie_capture.release()
    p.info(f"録画映像を止めて、カメラに戻しました: {movie_name}")
    movie_capture = None
    movie_name = None
    movie_last_frame = None


def is_movie():
    #?録画映像を流しているか
    return movie_capture is not None


def restart_movie():
    #?動画を最初から流す
    global movie_next_index, movie_started_at, movie_ended

    if movie_capture is None:
        return

    movie_capture.set(cv2.CAP_PROP_POS_FRAMES, 0)
    movie_next_index = 0
    movie_started_at = time.monotonic()
    movie_ended = False


def set_movie_paused(paused):
    #?一時停止 / 再開
    global movie_paused, movie_started_at

    if movie_capture is None:
        return

    if not paused and movie_paused:
        #?再開：止めていた間の時間を、なかったことにする(続きから流れるように)
        movie_started_at = time.monotonic() - movie_next_index / movie_fps

    movie_paused = paused


def set_movie_loop(loop):
    #?最後まで来たら最初に戻るか
    global movie_loop
    movie_loop = loop


def read_movie_frame():
    #?動画のフレームを、本物の時間に合わせて返す
    #?「動き始めてから何秒たったか × fps」で、今は何枚目のはずかを決める
    #?  進みすぎているとき(処理が速い) → 次のフレームの時間まで待つ(本物のカメラも、次の絵が来るまで待つのと同じ)
    #?  遅れているとき(処理が重い) → その分を飛ばす(早送りにも、スローにもならないように)
    global movie_next_index, movie_started_at, movie_ended, movie_last_frame

    if movie_paused or movie_ended:
        time.sleep(1 / movie_fps) #!待たないと、同じ絵でループが空回りしてCPUを使い切る
        return movie_last_frame

    #?進みすぎ：次のフレームの時間まで待つ
    next_frame_at = movie_started_at + movie_next_index / movie_fps
    wait_seconds = next_frame_at - time.monotonic()
    if wait_seconds > 0:
        time.sleep(wait_seconds)

    now = time.monotonic()
    target_index = int((now - movie_started_at) * movie_fps)

    #?遅れ：飛ばす(grabは画像にしないで進むだけなので、readより軽い)
    skip = target_index - movie_next_index
    if skip > MOVIE_MAX_SKIP:
        #!遅れすぎ：全部は飛ばさずに、時間の方をずらす(少しスローになる)
        movie_started_at = movie_started_at + (skip - MOVIE_MAX_SKIP) / movie_fps
        skip = MOVIE_MAX_SKIP
    for _ in range(skip):
        movie_capture.grab()
        movie_next_index = movie_next_index + 1

    success, frame = movie_capture.read()

    if not success:
        #?最後まで来た
        if movie_loop:
            restart_movie()
            success, frame = movie_capture.read()
            if not success:
                p.warning("動画を最初に戻せませんでした")
                return movie_last_frame
        else:
            movie_ended = True
            p.info(f"録画映像が最後まで来ました: {movie_name}")
            return movie_last_frame

    movie_next_index = movie_next_index + 1
    movie_last_frame = frame
    return frame


def get_movie_info():
    #?webに見せるもの
    if movie_capture is None:
        return {"active": False, "name": None, "seconds": None, "length": None,
                "paused": False, "ended": False, "loop": movie_loop}

    return {
        "active": True,
        "name": movie_name,
        "seconds": round(movie_next_index / movie_fps, 1),   #?今何秒目か
        "length": round(movie_frame_count / movie_fps, 1),   #?動画の長さ(秒)
        "paused": movie_paused,
        "ended": movie_ended,
        "loop": movie_loop,
    }
