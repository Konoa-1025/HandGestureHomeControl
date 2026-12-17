
#? Cascades/motionCascade.py
#? Norifumi Konndo

import Utils.logger as p
import cv2
import time

before_gray = None
threshold = 25  #!差分の感度(大きいほど鈍感)
minimum_changed_pixels = 1000   #!動きと判断するピクセル数

width = 640
height = 360

#?動いたところの四角(手の切り出しに使う)。画面の割合(0〜1)で (左, 上, 右, 下)
motion_box = None
motion_box_time = 0.0       #?最後に四角が出た時刻
hold_seconds = 1.0          #!止まってもこの秒数は前の四角を使う(cropManagerのInitializationで変わる)
DILATE_SIZE = 15            #?ばらばらの白い点をつなげる大きさ(640x360のときのピクセル)
MINIMUM_AREA = 300          #?これより小さい動きは四角にしない(ノイズ)

def Initialization(settings):
    global threshold,minimum_changed_pixels
    global hold_seconds

    p.info("motionCascadeを初期化中")

    threshold = settings["cascade"]["resolution"]["motion"]["threshold"]
    minimum_changed_pixels = settings["cascade"]["resolution"]["motion"]["minimum_changed_pixels"]

    #?動いたところの四角を何秒残すか(手の切り出しの設定。古い setup_config にはないので、そのときは1秒)
    if "crop" in settings and "hold_seconds" in settings["crop"]:
        hold_seconds = settings["crop"]["hold_seconds"]

    p.success("motionCascadeの初期化完了")

    return True

def is_human(frame):
    global before_gray

    # リサイズ
    frame = cv2.resize(frame, (width, height))

    # グレースケール
    gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)

    # 初回だけ保存
    if before_gray is None:
        before_gray = gray
        return False

    # 前回との差分
    diff = cv2.absdiff(before_gray, gray)

    # 白黒画像にする
    _, diff = cv2.threshold(diff, threshold, 255, cv2.THRESH_BINARY)

    # 白い画素数を数える
    changed_pixels = cv2.countNonZero(diff)

    # 今回の画像を保存
    before_gray = gray

    # 人がいるか判定
    if changed_pixels >= minimum_changed_pixels:
        update_motion_box(diff)
        return True
    return False


def update_motion_box(diff):
    #?差分の白いところのうち、一番大きく動いた場所を四角で囲む
    global motion_box, motion_box_time

    #?白い点をふくらませて、つながった1つのかたまりにする
    kernel = cv2.getStructuringElement(cv2.MORPH_RECT, (DILATE_SIZE, DILATE_SIZE))
    diff = cv2.dilate(diff, kernel)

    #?かたまりの輪郭を探す(OpenCV 3 は返り値が3つ、4以降は2つなので、最後の2つを使う)
    found = cv2.findContours(diff, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
    contours = found[-2]

    biggest = None
    biggest_area = MINIMUM_AREA
    for contour in contours:
        area = cv2.contourArea(contour)
        if area > biggest_area:
            biggest = contour
            biggest_area = area

    if biggest is None:
        return

    x, y, w, h = cv2.boundingRect(biggest)

    #?画面の割合にする(どの解像度の映像でも使えるように)
    motion_box = (x / width, y / height, (x + w) / width, (y + h) / height)
    motion_box_time = time.monotonic()


def get_motion_box():
    #?動いたところの四角。hold_seconds より前のものは古いので None
    if motion_box is None:
        return None
    if time.monotonic() - motion_box_time > hold_seconds:
        return None
    return motion_box