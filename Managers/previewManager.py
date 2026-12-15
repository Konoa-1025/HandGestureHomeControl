
#? Managers/previewManager.py
#? Norifumi Konndo
#? 役割：スマホに送る映像(JPEG)を作ってmainに返す。PCの窓(cv2.imshow)に映像と状態パネルを出す
#?       指差しの線は Feedback/pointingPreview.py が描く(必要なものはmainから引数で受け取る)

import time
import cv2
import Utils.logger as p
import Feedback.pointingPreview as pointing_preview

stream_width = 960     #?送る映像の横幅
stream_fps = 10        #?1秒に何枚送るか
jpeg_quality = 70      #?JPEGの画質(0〜100)
draw_pointing = True   #?スマホの映像に指差しの線を描くか
last_encoded_at = 0.0  #?最後にJPEGを作った時刻

window_enabled = False #?PCの窓を出すか
window_fps = 15        #?窓を1秒に何回描き直すか
window_name = "HGHC Preview"
window_created = False
window_frame = None    #?窓に出す映像(mainがset_frameで入れる)
last_shown_at = 0.0    #?最後に窓を描き直した時刻


def Initialization(settings):
    global stream_width, stream_fps, jpeg_quality, draw_pointing
    global window_enabled, window_fps, window_created

    p.info("previewManagerを初期化中")

    try:
        preview_settings = settings["preview"]
        stream_width = preview_settings["width"]
        stream_fps = preview_settings["stream_fps"]
        jpeg_quality = preview_settings["jpeg_quality"]
        draw_pointing = preview_settings["draw_pointing"]
        window_enabled = preview_settings["window"]["enabled"]
        window_fps = preview_settings["window"]["fps"]

    except KeyError as error:
        p.error(f"previewの設定が見つかりません: {error}")
        return False

    if stream_fps <= 0:
        p.error("stream_fpsは1以上にしてください")
        return False

    if window_fps <= 0:
        p.error("preview.window.fpsは1以上にしてください")
        return False

    window_created = False
    if window_enabled:
        set_window_enabled(True) #!作れなくても止めない(webの「表示」で、窓はオフに戻る)

    p.success("previewManagerの初期化完了")
    return True


def make_jpeg(frame, pointing_view=None, crop_box=None):
    #?送る間隔に達していなければNoneを返す(毎フレーム作ると認識が遅くなるため)
    #?pointing_view：pointingManager.get_preview() の返り値(角度方式を使わないときはNone)
    #?crop_box：cropManager.get_box() の返り値(切っていないときはNone)
    global last_encoded_at

    if frame is None:
        return None

    now = time.monotonic()
    if now - last_encoded_at < 1 / stream_fps:
        return None
    last_encoded_at = now

    source_shape = frame.shape

    #?縮小(横幅をstream_widthに合わせ、縦は比率を保つ)
    height, width = frame.shape[:2]
    if width > stream_width:
        frame = cv2.resize(frame, (stream_width, int(height * stream_width / width)))
    else:
        #!縮めないときは、元の映像(録画にも使う)に線を描かないようにコピーする
        frame = frame.copy()

    #?指差しの線と、手の切り出しの四角を描く(縮めたあとの小さい映像に描く方が軽い)
    if draw_pointing:
        pointing_preview.draw_crop_box(frame, crop_box)
    if draw_pointing and pointing_view is not None:
        pointing_preview.draw_stream(frame, pointing_view, source_shape)

    #!Cascadeの出力はRGB。JPEGにするときはBGRに戻す
    frame = cv2.cvtColor(frame, cv2.COLOR_RGB2BGR)

    success, encoded = cv2.imencode(".jpg", frame, [cv2.IMWRITE_JPEG_QUALITY, jpeg_quality])
    if not success:
        p.warning("映像をJPEGに変換できませんでした")
        return None

    return encoded.tobytes()


#?---------- webの「表示」から変える ----------

def set_draw_pointing(value):
    #?スマホの映像に指差しの線を描くか
    global draw_pointing
    draw_pointing = value


def set_window_enabled(value):
    #?PCの窓を出す / 閉じる。返り値：今、窓が出ているか
    global window_enabled, window_created

    if not value:
        close_window()
        window_enabled = False
        return False

    if window_created:
        return True

    try:
        #?WINDOW_NORMAL：窓の大きさをマウスで変えられる
        cv2.namedWindow(window_name, cv2.WINDOW_NORMAL)
        window_created = True
        window_enabled = True
        p.success("PCの窓を出しました")
    except cv2.error as error:
        #!画面がないとき(JetsonをSSHで動かしているときなど)は窓が作れない
        p.warning(f"PCの窓を作れませんでした(画面がないときは使えません): {error}")
        window_created = False
        window_enabled = False

    return window_created


def get_view_info():
    #?webに見せるもの(今の値)
    return {"draw_pointing": draw_pointing, "window": window_created}


#?---------- PCの窓 ----------

def set_frame(frame):
    #?mainから呼ばれる。窓に出す映像を入れておく(描くのは次のループの最初のshow_window)
    global window_frame
    window_frame = frame


def show_window(status, pointing_view=None):
    #?mainからループの最初に呼ばれる。返り値："stop"(q / Escが押された) / None
    global last_shown_at, window_created

    if not window_created:
        return None

    if window_frame is None:
        return None

    #!Jetsonは CPU が足りないので、毎フレームは描かない
    now = time.monotonic()
    if now - last_shown_at < 1 / window_fps:
        return None
    last_shown_at = now

    try:
        image = pointing_preview.make_window_image(window_frame, pointing_view, status)
        image = cv2.cvtColor(image, cv2.COLOR_RGB2BGR) #!映像はRGB、cv2.imshowはBGR
        cv2.imshow(window_name, image)

        #?waitKey を呼ばないと窓が描き直されない。1ミリ秒だけキーを待つ
        key = cv2.waitKey(1) & 0xFF
        if key == ord("q") or key == 27: #?27はEsc
            p.info("PCの窓でq / Escが押されました")
            return "stop"

        #?×で窓を閉じたときは、窓だけ閉じてプログラムは動き続ける
        if cv2.getWindowProperty(window_name, cv2.WND_PROP_VISIBLE) < 1:
            p.info("PCの窓が閉じられました(プログラムは動き続けます)")
            close_window()

    except cv2.error as error:
        p.warning(f"PCの窓に出せませんでした: {error}")

    return None


def close_window():
    #?終わるときに呼ぶ
    global window_created

    if not window_created:
        return

    try:
        cv2.destroyWindow(window_name)
        cv2.waitKey(1) #!Macでは、これがないと窓が残ることがある
    except cv2.error:
        pass

    window_created = False
