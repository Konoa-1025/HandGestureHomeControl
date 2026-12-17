#? Managers/pointingManager.py
#? Norifumi Konndo
#? 役割：角度方式の指差しの窓口。devicePointing（角度を出す）と pointingTrial（0.5秒で確定）をまとめる

import Utils.logger as p
import Recognizers.devicePointing as device_pointing
import Recognizers.pointingTrial as trial
import Managers.appliancesManager as appliances

#? モード(webの「表示」の「指差し」と同じ3択)
#?   "off"             ：角度の計算をしない(8方向で選ぶ。線もない)
#?   "eight_directions"：8方向で選ぶ。角度も計算して線を出す(見比べ用)
#?   "angle"           ：角度で選ぶ
MODES = ["off", "eight_directions", "angle"]

#? LIGHT を指差しで確定したら、コンボに行かずにこれを出す
LIGHT_ACTION = "all_lights_power_off"

enabled = False             #? True：角度の計算を動かす
method = "eight_directions" #? "angle"：角度で家電を選ぶ / "eight_directions"：今までの8方向で選ぶ
centers = {}                #? 家電の中心の点 {"AIRCON": (x, y), ...}
centers_csv = None          #? 中心の点のCSVの場所
loaded = False              #? True：中心の点のCSVを読んで、pointingTrialも初期化した
saved_settings = None       #? Initializationで受け取った設定(あとでwebからオンにしたときに使う)
max_angle_degrees = 20
min_finger_length_ratio = 0.005

last_result = None          #? 最後の compare_direction() の結果（線のプレビュー・webで使う）


def Initialization(settings):
    global centers_csv
    global max_angle_degrees
    global min_finger_length_ratio
    global saved_settings
    global loaded

    p.info("pointingManagerを初期化中")

    try:
        pointing_settings = settings["pointing"]

        start_enabled = pointing_settings["enabled"]
        start_method = pointing_settings["method"]
        max_angle_degrees = pointing_settings["max_angle_degrees"]
        min_finger_length_ratio = pointing_settings["min_finger_length_ratio"]
        centers_csv = pointing_settings["centers_csv"]

    except KeyError as error:
        p.error(f"pointingManagerの設定が不足しています: {error}")
        return False

    if max_angle_degrees <= 0 or max_angle_degrees >= 180:
        p.error("max_angle_degreesが正しくありません。")
        return False

    if min_finger_length_ratio < 0:
        p.error("min_finger_length_ratioが正しくありません。")
        return False

    saved_settings = settings
    loaded = False

    #?最初のモード(webの「表示」の3択と同じ形にして set_mode に渡す)
    if not start_enabled:
        mode = "off"
    else:
        mode = start_method

    if not set_mode(mode):
        return False

    p.success(f"pointingManagerの初期化完了（{get_mode()}）")
    return True


#? 中心の点のCSVを読んで、pointingTrialを初期化する(初めてオンにしたときだけ)
def load_pointing():
    global centers
    global loaded

    if loaded:
        return True

    new_centers = device_pointing.load_centers(centers_csv)
    if new_centers is None:
        return False

    #!書き間違いに気づけるように、appliancesMapにない家電がないか調べる
    #!（appliancesManagerの初期化の後に呼ぶこと）
    for device in new_centers:
        if appliances.get_appliance(device) is None:
            p.error(f"中心の点のCSVに、appliancesMapにない家電があります: {device}")
            return False

    if not trial.Initialization(saved_settings):
        return False

    centers = new_centers
    loaded = True
    return True


#? モードを変える(起動したときと、webの「表示」から)。返り値：変えられたらTrue
#? mode："off"(8方向・線なし) / "eight_directions"(8方向＋線を見る) / "angle"(角度で選ぶ)
def set_mode(mode):
    global enabled
    global method
    global last_result

    if mode not in MODES:
        p.error(f"指差しのモードが正しくありません: {mode}（{' / '.join(MODES)}）")
        return False

    if mode == "off":
        enabled = False
        method = "eight_directions"
    else:
        #?オンにするときは、中心の点のCSVを読む(読めなければ変えない)
        if not load_pointing():
            p.error("中心の点が読めないので、指差しのモードを変えられませんでした")
            return False
        enabled = True
        method = mode
        trial.reset() #?前のモードの途中の状態を残さない

    last_result = None
    return True


#? 今のモード("off" / "eight_directions" / "angle")
def get_mode():
    if not enabled:
        return "off"
    return method


#? 家電を角度で選ぶか（mainがどちらの方式で選ぶかを決めるのに使う）
def is_angle_method():
    if not enabled:
        return False
    return method == "angle"


#? 毎フレーム呼ぶ
#? allow_selection：False のとき（コンボ中など）は、角度の計算だけして確定はしない
#? 返り値：{"action": ..., "appliance": ...}
#?   LIGHT で確定     → {"action": "all_lights_power_off", "appliance": None}
#?   ほかの家電で確定 → {"action": None, "appliance": 家電の辞書}
#?   確定していない   → {"action": None, "appliance": None}
def update(hand_landmarks, frame_shape, allow_selection=True):
    global last_result

    if not enabled:
        return {"action": None, "appliance": None}

    result = device_pointing.compare_direction(
        hand_landmarks,
        frame_shape,
        centers,
        max_angle_degrees,
        min_finger_length_ratio
    )
    last_result = result

    if not allow_selection:
        #?角度の結果は残したまま、確定だけさせない（線のプレビューは出したいので）
        trial.reset()
        return {"action": None, "appliance": None}

    #!8方向で選ぶときは、ここで確定させない（線のプレビュー用に計算だけする）
    if not is_angle_method():
        return {"action": None, "appliance": None}

    device = trial.update(result)

    if device is None:
        return {"action": None, "appliance": None}

    if device == "LIGHT":
        return {"action": LIGHT_ACTION, "appliance": None}

    return {"action": None, "appliance": appliances.get_appliance(device)}


#? 最後の計算結果（compare_direction() の返り値。まだなければ None）
def get_result():
    return last_result


#? 今の状態（"SELECTING" など）と、たまり具合
def get_state():
    if not enabled:
        return {
            "state": "DISABLED",
            "hold_elapsed": 0,
            "hold_seconds": 0
        }

    return {
        "state": trial.state,
        "hold_elapsed": trial.get_hold_elapsed(),
        "hold_seconds": trial.hold_seconds
    }


#? 線のプレビューに渡すもの（previewManagerはpointingManagerを直接呼ばないので、mainがこれを渡す）
#? 角度の計算を使わないときは None
def get_preview():
    if not enabled:
        return None

    return {
        "method": method,
        "centers": centers,
        "result": last_result,
        "state": get_state()
    }
