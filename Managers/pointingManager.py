#? Managers/pointingManager.py
#? Norifumi Konndo
#? 役割：角度方式の指差しの窓口。devicePointing（角度を出す）と pointingTrial（0.5秒で確定）をまとめる

import Utils.logger as p
import Recognizers.devicePointing as device_pointing
import Recognizers.pointingTrial as trial
import Managers.appliancesManager as appliances

#? method：家電をどちらで選ぶか
METHODS = ["angle", "eight_directions"]

#? LIGHT を指差しで確定したら、コンボに行かずにこれを出す
LIGHT_ACTION = "all_lights_power_off"

enabled = False             #? True：角度の計算を動かす
method = "eight_directions" #? "angle"：角度で家電を選ぶ / "eight_directions"：今までの8方向で選ぶ
centers = {}                #? 家電の中心の点 {"AIRCON": (x, y), ...}
max_angle_degrees = 20
min_finger_length_ratio = 0.005

last_result = None          #? 最後の compare_direction() の結果（線のプレビュー・webで使う）


def Initialization(settings):
    global enabled
    global method
    global centers
    global max_angle_degrees
    global min_finger_length_ratio
    global last_result

    p.info("pointingManagerを初期化中")

    try:
        pointing_settings = settings["pointing"]

        enabled = pointing_settings["enabled"]
        method = pointing_settings["method"]
        max_angle_degrees = pointing_settings["max_angle_degrees"]
        min_finger_length_ratio = pointing_settings["min_finger_length_ratio"]
        centers_csv = pointing_settings["centers_csv"]

    except KeyError as error:
        p.error(f"pointingManagerの設定が不足しています: {error}")
        return False

    last_result = None

    if method not in METHODS:
        p.error(f"pointing.methodが正しくありません: {method}（angle か eight_directions）")
        return False

    if not enabled:
        if method == "angle":
            #!角度で選ぶのに角度の計算を止めていると、家電が選べなくなる
            p.error("pointing.methodがangleのときは、pointing.enabledをtrueにしてください")
            return False

        p.success("pointingManagerの初期化完了（角度の計算は使わない）")
        return True

    if max_angle_degrees <= 0 or max_angle_degrees >= 180:
        p.error("max_angle_degreesが正しくありません。")
        return False

    if min_finger_length_ratio < 0:
        p.error("min_finger_length_ratioが正しくありません。")
        return False

    centers = device_pointing.load_centers(centers_csv)
    if centers is None:
        return False

    #!書き間違いに起動時に気づけるように、appliancesMapにない家電がないか調べる
    #!（appliancesManagerの初期化の後に呼ぶこと）
    for device in centers:
        if appliances.get_appliance(device) is None:
            p.error(f"中心の点のCSVに、appliancesMapにない家電があります: {device}")
            return False

    if not trial.Initialization(settings):
        return False

    p.success(f"pointingManagerの初期化完了（method: {method}、家電 {len(centers)}台）")
    return True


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
