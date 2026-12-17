
#? Managers/recognitionManager.py
#? Norifumi Kondo

import Utils.logger as p
import Recognizers.gestureRecognizer as recognizer
import Recognizers.gestureStabilizer as stabilizer
import Recognizers.pointingEstimator as pointing


def Initialization(settings):
    p.info("recognitionManagerを初期化中")

    if not recognizer.Initialization(settings):
        p.error("recognizerの初期化に失敗しました")
        return False

    if not stabilizer.Initialization(settings):
        p.error("stabilizerの初期化に失敗しました")
        return False

    if not pointing.Initialization(settings):
        p.error("pointingの初期化に失敗しました")
        return False

    p.success("recognitionManagerの初期化完了")
    return True


def get_gesture_data(hand_landmarks):
    recognized_gesture = recognizer.run(hand_landmarks["hands"])
    return recognized_gesture


def gesture_process(hand_landmarks):
    raw_gesture = get_gesture_data(hand_landmarks)#?返り値 現在のジェスチャ,各指の状態

    point_data = None

    if raw_gesture["name"] == "POINT":
        point_data = pointing.get_direction(hand_landmarks)#?返り値 角度,方向

    recognized_gesture = stabilizer.stabilizer_process(raw_gesture,point_data)#?返り値 確定したジェスチャ,確定した方向

    #?webに見せるため、確定前のジェスチャーも入れる
    recognized_gesture["raw_gesture"] = raw_gesture["name"]

    #?webに見せるため、指差しの角度も入れる(指差しでないとき・角度が取れないときはNone)
    if point_data is None:
        recognized_gesture["angle"] = None
    elif point_data["angle"] == "UNKNOWN":
        recognized_gesture["angle"] = None
    else:
        recognized_gesture["angle"] = round(point_data["angle"], 1)

    return recognized_gesture