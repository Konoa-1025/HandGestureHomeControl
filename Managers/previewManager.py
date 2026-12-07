
#? Managers/previewManager.py
#? Norifumi Konndo
#? 役割：スマホに送る映像(JPEG)を作ってmainに返す

import time
import cv2
import Utils.logger as p

stream_width = 960     #?送る映像の横幅
stream_fps = 10        #?1秒に何枚送るか
jpeg_quality = 70      #?JPEGの画質(0〜100)
last_encoded_at = 0.0  #?最後にJPEGを作った時刻


def Initialization(settings):
    global stream_width, stream_fps, jpeg_quality

    p.info("previewManagerを初期化中")

    try:
        preview_settings = settings["preview"]
        stream_width = preview_settings["width"]
        stream_fps = preview_settings["stream_fps"]
        jpeg_quality = preview_settings["jpeg_quality"]

    except KeyError as error:
        p.error(f"previewの設定が見つかりません: {error}")
        return False

    if stream_fps <= 0:
        p.error("stream_fpsは1以上にしてください")
        return False

    p.success("previewManagerの初期化完了")
    return True


def make_jpeg(frame):
    #?送る間隔に達していなければNoneを返す(毎フレーム作ると認識が遅くなるため)
    global last_encoded_at

    if frame is None:
        return None

    now = time.monotonic()
    if now - last_encoded_at < 1 / stream_fps:
        return None
    last_encoded_at = now

    #?縮小(横幅をstream_widthに合わせ、縦は比率を保つ)
    height, width = frame.shape[:2]
    if width > stream_width:
        frame = cv2.resize(frame, (stream_width, int(height * stream_width / width)))

    #!Cascadeの出力はRGB。JPEGにするときはBGRに戻す
    frame = cv2.cvtColor(frame, cv2.COLOR_RGB2BGR)

    success, encoded = cv2.imencode(".jpg", frame, [cv2.IMWRITE_JPEG_QUALITY, jpeg_quality])
    if not success:
        p.warning("映像をJPEGに変換できませんでした")
        return None

    return encoded.tobytes()