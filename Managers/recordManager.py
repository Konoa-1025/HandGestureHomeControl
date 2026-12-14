#? Managers/recordManager.py
#? Norifumi Konndo
#? 役割：課題研究の録画。モデルが見ている映像に、手の点と線・小さい文字を薄く重ねて mp4 に保存する
#! ほかのManagerは呼ばない(映像・手・状態は main から受け取る)

import re
import time
from pathlib import Path

import cv2

import Utils.logger as p

#?録画の置き場所
RECORD_DIR = Path(__file__).resolve().parent.parent / "Data" / "recordings"

RECORD_FPS = 10      #?動画の1秒の枚数(スマホに送る映像と同じくらい)
RECORD_WIDTH = 960   #?動画の横幅(大きいと重くなる)
OVERLAY_ALPHA = 0.5  #?重ねる線・文字の濃さ(0：見えない 〜 1：はっきり)。映像が隠れないように薄くする

#?手の21個の点のうち、線でつなぐ組み合わせ(MediaPipeの手の点の番号と同じ。PipeTRTも同じ番号)
HAND_LINES = [
    (0, 1), (1, 2), (2, 3), (3, 4),         #?親指
    (0, 5), (5, 6), (6, 7), (7, 8),         #?人差し指
    (5, 9), (9, 10), (10, 11), (11, 12),    #?中指
    (9, 13), (13, 14), (14, 15), (15, 16),  #?薬指
    (13, 17), (0, 17), (17, 18), (18, 19), (19, 20), #?小指と手のひら
]

writer = None          #?cv2.VideoWriter(録画中だけある)
file_path = None       #?録画中(または最後に録画した)ファイル
started_at = None      #?録画を始めた時刻
written_count = 0      #?書いた枚数
latest_frame = None    #?このループの映像(set_frameで受け取る)
latest_hands = []      #?このループの手(set_handsで受け取る)


def Initialization(settings):

    p.info("recordManagerを初期化中")

    try:
        RECORD_DIR.mkdir(parents=True, exist_ok=True)
    except OSError as error:
        p.error(f"録画のフォルダを作れませんでした: {error}")
        return False

    p.success("recordManagerの初期化完了")

    return True


def is_recording():
    return writer is not None


def make_writer(path_without_suffix, width, height):
    #?mp4で作れなければ、avi(MJPG)で作り直す
    #!Jetson の OpenCV は mp4 が書けないことがあるため
    for suffix, codec in ((".mp4", "mp4v"), (".avi", "MJPG")):
        #!with_suffixは使わない(「4.9.4」の「.4」を拡張子だと思って消してしまうため)。後ろに足すだけにする
        path = path_without_suffix.with_name(path_without_suffix.name + suffix)
        new_writer = cv2.VideoWriter(str(path), cv2.VideoWriter_fourcc(*codec), RECORD_FPS, (width, height))
        if new_writer.isOpened():
            return new_writer, path
        new_writer.release()
    return None, None


def start(name):
    #?mainから呼ばれる。nameは指示書の項目(例：4.9.4)。ファイル名の後ろにつける
    #!ファイルは、最初の映像が届いたときに作る(映像の大きさが分からないと作れないため)
    global file_path, started_at, written_count

    if is_recording() or started_at is not None:
        p.warning("すでに録画中です")
        return False

    #!ファイル名に使えない文字は「_」にする(「../」などでほかの場所に書かれないように)
    safe_name = re.sub(r"[^0-9A-Za-z._-]", "_", str(name))[:40]
    file_path = RECORD_DIR / (time.strftime("%Y%m%d_%H%M%S") + "_" + safe_name)
    started_at = time.monotonic()
    written_count = 0

    p.info(f"録画を開始します: {file_path.name}")
    return True


def stop():
    #?mainから呼ばれる。止めたときにファイルが完成する
    #!止めずにプログラムが落ちると、mp4が壊れて再生できないことがある
    global writer, started_at

    if started_at is None:
        return

    if writer is not None:
        writer.release()
        writer = None
        p.success(f"録画を保存しました: {file_path.name} ({written_count}枚, {round(written_count / RECORD_FPS, 1)}秒)")
    else:
        p.warning("映像が届かなかったので、録画は保存されませんでした")

    started_at = None


def set_frame(frame):
    #?mainから呼ばれる。このループの映像(cased_frame)を受け取る。手は空にしておく
    global latest_frame, latest_hands
    latest_frame = frame
    latest_hands = []


def set_hands(hands):
    #?mainから呼ばれる。このループの手(model_processの"hands")を受け取る
    global latest_hands
    latest_hands = hands


def make_text(status):
    #?左下に出す1行。cv2.putTextは日本語が書けないので英語だけ
    parts = [time.strftime("%H:%M:%S")]

    if status.get("gesture"):
        parts.append(status["gesture"])
    elif status.get("raw_gesture"):
        parts.append("(" + status["raw_gesture"] + ")") #?かっこ付き：まだ確定していない

    if status.get("direction"):
        parts.append(status["direction"])

    combo = status.get("combo")
    if combo and combo.get("active"):
        parts.append("combo:" + str(combo["appliance"]) + " " + ">".join(combo["history"]))

    return "  ".join(parts)


def draw_overlay(image, hands, text):
    #?線と文字を別の画像(overlay)に描いて、元の画像と半分ずつ混ぜる → 薄く見える
    overlay = image.copy()
    height, width = image.shape[:2]

    for hand in hands:
        landmarks = hand["landmarks"]
        #?座標は 0〜1(画像の幅・高さに対する割合)なので、ピクセルに直す
        points = [(int(point["x"] * width), int(point["y"] * height)) for point in landmarks]
        for start_index, end_index in HAND_LINES:
            if start_index < len(points) and end_index < len(points):
                cv2.line(overlay, points[start_index], points[end_index], (255, 255, 255), 1, cv2.LINE_AA)
        for point in points:
            cv2.circle(overlay, point, 2, (0, 200, 255), -1, cv2.LINE_AA)

    #?文字：黒い影(1ピクセルずらす)→白い文字の順に重ねて、明るい背景でも暗い背景でも読めるようにする
    #!影を太字にしない(cv2は太くすると文字の幅も広がって、白い文字とずれる)
    cv2.putText(overlay, text, (9, height - 9), cv2.FONT_HERSHEY_SIMPLEX, 0.5, (0, 0, 0), 1, cv2.LINE_AA)
    cv2.putText(overlay, text, (8, height - 10), cv2.FONT_HERSHEY_SIMPLEX, 0.5, (255, 255, 255), 1, cv2.LINE_AA)

    return cv2.addWeighted(overlay, OVERLAY_ALPHA, image, 1 - OVERLAY_ALPHA, 0)


def write_frame(status):
    #?mainから呼ばれる(ループの最初)。前のループの映像・手・状態を1枚書く
    global writer, file_path, written_count

    if started_at is None or latest_frame is None:
        return

    #?何枚書いたはずか = 録画を始めてからの秒数 × 1秒の枚数
    #?ループが速いときは書かずに飛ばし、遅いときは同じ映像を何枚か書く → 再生したときの速さが実際と同じになる
    should_be_written = int((time.monotonic() - started_at) * RECORD_FPS) + 1
    if written_count >= should_be_written:
        return

    #?縮小(横幅をRECORD_WIDTHに合わせ、縦は比率を保つ)
    image = latest_frame
    height, width = image.shape[:2]
    if width > RECORD_WIDTH:
        image = cv2.resize(image, (RECORD_WIDTH, int(height * RECORD_WIDTH / width)))

    #!Cascadeの出力はRGB。動画にするときはBGRに戻す(previewManagerと同じ)
    image = cv2.cvtColor(image, cv2.COLOR_RGB2BGR)
    image = draw_overlay(image, latest_hands, make_text(status))

    #?最初の1枚のときにファイルを作る
    if writer is None:
        height, width = image.shape[:2]
        writer, path = make_writer(file_path, width, height)
        if writer is None:
            p.error("録画のファイルを作れませんでした")
            stop()
            return
        file_path = path

    while written_count < should_be_written:
        writer.write(image)
        written_count += 1


def get_info():
    #?webに見せるもの
    recording = started_at is not None
    return {
        "recording": recording,
        "seconds": round(time.monotonic() - started_at) if recording else None,
        "file": file_path.name if file_path is not None else None,
    }
