#? Managers/cropManager.py
#? Norifumi Konndo
#? 役割：手の切り出し。手のありそうな所だけを切ってモデルに渡し、手の点を元の画面の割合に戻す
#?       (手のモデルは画面全体を小さく縮めてから手のひらを探すので、遠くの小さい手は見つからない。切ると大きく写る)

import Utils.logger as p

enabled = True          #? True：切り出す / False：今までどおり画面全体を渡す(webの「表示」で変えられる)
margin = 1.2            #? 動いたところの四角を何倍に広げるか
min_size_ratio = 0.25   #? 四角の一番小さい大きさ(画面の高さの割合)
hand_box_scale = 3.0    #? 手が見つかっているとき、手の大きさの何倍で切るか
EDGE_RATIO = 0.0        #? 手が四角の端からこれ(四角の一辺の割合)より内側にいる間は、四角を動かさない(0：四角の中にいればよい。0.05 にすると動かしすぎて少し悪くなった)

current_box = None      #? 今の切る四角(ピクセル)(左, 上, 右, 下)。Noneなら画面全体
current_shape = None    #? 四角を決めたときの画面の大きさ (高さ, 幅)
last_hand_box = None    #? 前の絵で見つかった手の四角(ピクセル)。なければNone


def Initialization(settings):
    global enabled
    global margin
    global min_size_ratio
    global hand_box_scale

    p.info("cropManagerを初期化中")

    #!古い setup_config(Jetson)には "crop" のしきい値がない(configLoaderが enabled だけ入れる)。そのときは初めの値で動かす
    if "crop" not in settings or "margin" not in settings["crop"]:
        p.warning("setup_configにcropがないので、初めの値を使います(見本はex_setup_config)")
        if "crop" in settings and "enabled" in settings["crop"]:
            enabled = settings["crop"]["enabled"]
        reset()
        p.success(f"cropManagerの初期化完了（切り出し: {enabled}）")
        return True

    try:
        crop_settings = settings["crop"]

        margin = crop_settings["margin"]
        min_size_ratio = crop_settings["min_size_ratio"]
        hand_box_scale = crop_settings["hand_box_scale"]

        if "enabled" in crop_settings:
            enabled = crop_settings["enabled"]

    except KeyError as error:
        p.error(f"cropManagerの設定が不足しています: {error}")
        return False

    if margin < 1:
        p.error("crop.marginは1以上にしてください")
        return False

    if min_size_ratio <= 0 or min_size_ratio > 1:
        p.error("crop.min_size_ratioは0より大きく1以下にしてください")
        return False

    if hand_box_scale < 1:
        p.error("crop.hand_box_scaleは1以上にしてください")
        return False

    reset()
    p.success(f"cropManagerの初期化完了（切り出し: {enabled}）")
    return True


def reset():
    #?前の四角と手を忘れる(切り替えたとき・映像を変えたとき)
    global current_box
    global current_shape
    global last_hand_box

    current_box = None
    current_shape = None
    last_hand_box = None


def set_enabled(value):
    #?webの「表示」から
    global enabled
    enabled = value
    reset()


def is_enabled():
    return enabled


#? どこを切るか決める(モデルの前に毎回呼ぶ)
#? frame_shape：cased_frame.shape / motion_box：cascadeManagerの返り値の "motion_box"(画面の割合かNone)
#? 決め方：①前の絵で手があった → その手の周り ②動いたところがある → そこ ③どちらもない → 切らない
def decide_box(frame_shape, motion_box):
    global current_box
    global current_shape

    if not enabled:
        current_box = None
        return

    height = frame_shape[0]
    width = frame_shape[1]

    if current_shape != (height, width):
        #!画面の大きさが変わったら(Cascadeのlow/highの切り替えなど)、前の四角は使えない
        current_box = None
        current_shape = (height, width)

    #!手が今の四角の中にいる間は、四角を動かさない
    #!(モデルは前の絵の手の場所を「渡した画像の中の位置」で覚えて追いかけるので、四角を動かすと次の絵で必ず見失う)
    if last_hand_box is not None and current_box is not None:
        if is_inside(last_hand_box, current_box):
            return

    #?① 前の絵で手があった(四角の端から出そうなときと、画面全体で見つけたとき)
    if last_hand_box is not None:
        x1, y1, x2, y2 = last_hand_box
        center_x = (x1 + x2) / 2
        center_y = (y1 + y2) / 2
        side = max(x2 - x1, y2 - y1) * hand_box_scale

    #?② 動いたところがある
    elif motion_box is not None:
        x1 = motion_box[0] * width
        y1 = motion_box[1] * height
        x2 = motion_box[2] * width
        y2 = motion_box[3] * height
        center_x = (x1 + x2) / 2
        center_y = (y1 + y2) / 2
        side = max(x2 - x1, y2 - y1) * margin

    #?③ どちらもない
    else:
        current_box = None
        return

    #?正方形にする(小さすぎず、画面の高さより大きくしない)
    if side < height * min_size_ratio:
        side = height * min_size_ratio
    if side > height:
        side = height

    #?画面からはみ出たら、大きさはそのままで内側にずらす
    x1 = center_x - side / 2
    y1 = center_y - side / 2
    if x1 < 0:
        x1 = 0
    if y1 < 0:
        y1 = 0
    if x1 + side > width:
        x1 = width - side
    if y1 + side > height:
        y1 = height - side

    current_box = (int(x1), int(y1), int(x1 + side), int(y1 + side))


def is_inside(hand_box, box):
    #?手の四角が、box の端から EDGE_RATIO より内側にあるか
    hand_x1, hand_y1, hand_x2, hand_y2 = hand_box
    x1, y1, x2, y2 = box
    edge = (x2 - x1) * EDGE_RATIO

    if hand_x1 < x1 + edge:
        return False
    if hand_y1 < y1 + edge:
        return False
    if hand_x2 > x2 - edge:
        return False
    if hand_y2 > y2 - edge:
        return False
    return True


#? 決めた四角で切る(四角がなければ、そのまま返す)
def cut(frame):
    if current_box is None:
        return frame

    x1, y1, x2, y2 = current_box
    #!切ったままだとメモリが飛び飛びで、mediapipe が受け取れないことがあるので copy() する
    return frame[y1:y2, x1:x2].copy()


#? モデルの返り値の手の点を、切った絵の割合 → 元の画面の割合 に戻す
#? (これで、指差し・ジェスチャー・録画は、今までどおりに使える)
def restore(hand_landmarks):
    if current_box is not None and hand_landmarks["is_hand"]:
        x1, y1, x2, y2 = current_box
        height = current_shape[0]
        width = current_shape[1]
        box_width = x2 - x1
        box_height = y2 - y1

        for hand in hand_landmarks["hands"]:
            for landmark in hand["landmarks"]:
                landmark["x"] = (x1 + landmark["x"] * box_width) / width
                landmark["y"] = (y1 + landmark["y"] * box_height) / height

    remember_hand(hand_landmarks)
    return hand_landmarks


def remember_hand(hand_landmarks):
    #?次の絵で「手の周り」を切るために、手の四角を覚えておく(ピクセル)
    global last_hand_box

    if not enabled or current_shape is None or not hand_landmarks["is_hand"]:
        last_hand_box = None
        return

    height = current_shape[0]
    width = current_shape[1]
    landmarks = hand_landmarks["hands"][0]["landmarks"]

    xs = []
    ys = []
    for landmark in landmarks:
        xs.append(landmark["x"] * width)
        ys.append(landmark["y"] * height)

    last_hand_box = (min(xs), min(ys), max(xs), max(ys))


#? 今の切る四角(画面の割合)。線を描くのに使う。切っていなければNone
def get_box():
    if current_box is None or current_shape is None:
        return None

    height = current_shape[0]
    width = current_shape[1]
    x1, y1, x2, y2 = current_box
    return (x1 / width, y1 / height, x2 / width, y2 / height)
