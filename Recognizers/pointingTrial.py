#? Recognizers/pointingTrial.py
#? Norifumi Konndo
#? 役割：devicePointing.compare_direction() の結果を見て、同じ家電を hold_seconds 秒指し続けたら確定する
#?       （gestureStabilizer と同じ「〇秒続いたら確定」の仕組み）

import time
import Utils.logger as p


hold_seconds = 0.5           #? この秒数、同じ家電を指し続けたら確定
gap_tolerance_seconds = 0.15 #? この秒数までの途切れは許す（モデルが一瞬手を見失うことがあるため）

#? 確定したあと、この形をしたら次の指差しを受け付ける
RELEASE_GESTURES = ["OPEN_HAND", "FIST", "PEACE"]


pending_device = None     #? 今指している（まだ確定していない）家電
pending_started_at = None #? その家電を指し始めた時刻
lost_started_at = None    #? 指差しが途切れ始めた時刻（途切れていなければ None）

latched = False           #? True：確定したあと、まだ次を受け付けていない
selected_device = None    #? 最後に確定した家電
state = "NO_HAND"         #? 今の状態（線のプレビューや web で表示する）


def Initialization(settings):
    global hold_seconds
    global gap_tolerance_seconds

    p.info("pointingTrialを初期化中")

    try:
        pointing_settings = settings["pointing"]

        hold_seconds = pointing_settings["hold_seconds"]
        gap_tolerance_seconds = pointing_settings["gap_tolerance_seconds"]

        if hold_seconds <= 0:
            p.error("hold_secondsが正しくありません。")
            return False

        if gap_tolerance_seconds < 0:
            p.error("gap_tolerance_secondsが正しくありません。")
            return False

        reset()

        p.success("pointingTrialの初期化完了")
        return True

    except KeyError as error:
        p.error(f"pointingTrialの設定が不足しています: {error}")
        return False


#? 指している途中の家電だけ忘れる（latched はそのまま）
def reset_pending():
    global pending_device
    global pending_started_at
    global lost_started_at

    pending_device = None
    pending_started_at = None
    lost_started_at = None


#? 全部最初に戻す（コンボが始まったときなど）
def reset():
    global latched
    global selected_device
    global state

    reset_pending()

    latched = False
    selected_device = None
    state = "NO_HAND"


#? 指している家電を何秒指し続けているか（線のプレビューの「たまり具合」で使う）
def get_hold_elapsed():
    if pending_started_at is None:
        return 0

    elapsed = time.monotonic() - pending_started_at
    if elapsed > hold_seconds:
        return hold_seconds
    return elapsed


#? 毎フレーム呼ぶ。確定したフレームだけ家電の名前（"LIGHT" など）を返し、それ以外は None
#? pointing_result：devicePointing.compare_direction() の返り値
def update(pointing_result):
    global pending_device
    global pending_started_at
    global lost_started_at
    global latched
    global selected_device
    global state

    now = time.monotonic()

    gesture_name = pointing_result["gesture"]
    candidate = pointing_result["candidate"]
    reason = pointing_result["reason"]

    #? ① パー・グー・ピース → 確定のロックを外して、最初から
    if gesture_name in RELEASE_GESTURES:
        latched = False
        reset_pending()
        state = reason
        return None

    #? ② 確定したあと → パー・グー・ピースをするまで待つ（指し続けても何回も確定しないように）
    if latched:
        state = "WAIT_RELEASE"
        return None

    #? ③ どの家電も指していない
    if candidate is None:
        state = reason

        if pending_device is None:
            return None

        #? 指している途中だったら、少しの途切れは許す
        if lost_started_at is None:
            lost_started_at = now

        lost_elapsed = now - lost_started_at
        if lost_elapsed <= gap_tolerance_seconds:
            state = "TRACKING_GAP"
            return None

        #? 途切れが長すぎたら、指している途中の家電を忘れる
        reset_pending()
        return None

    #? ここから下は「どれかの家電を指している」
    lost_started_at = None

    #? ④ 違う家電を指し始めた → 時間を数え直す
    if candidate != pending_device:
        pending_device = candidate
        pending_started_at = now
        state = "SELECTING"
        return None

    #? ⑤ 同じ家電を指し続けている → hold_seconds 秒たったら確定
    elapsed = now - pending_started_at
    if elapsed < hold_seconds:
        state = "SELECTING"
        return None

    latched = True
    selected_device = pending_device
    state = "WAIT_RELEASE"
    reset_pending()

    p.info(f"指差しで確定：{selected_device}")
    return selected_device
