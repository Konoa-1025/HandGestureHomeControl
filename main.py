
#? main.py
#? Norifumi Konndo
#! Python 3.11以上指定
#? 役割：親,司令塔

import time
import art
art.tprint("HandGestureHC")

import Utils.logger as p
import Utils.configLoader as figload
import Core.initializer as initializer

import Managers.cameraManager as camera
import Managers.systemManager as system
import Managers.cascadeManager as cascade
import Managers.modelManager as model
import Managers.recognitionManager as recognize
import Managers.appliancesManager as appliances
import Managers.comboManager as combo
import Managers.actionManager as action
import Managers.previewManager as preview
import Managers.feedbackManager as feedback
import Managers.webManager as web



def main():
    wait_point_release = False
    last_is_hand = False
    setting_config = figload.load_setting_config() #?設定の読み込み
    if not initializer.Managers_initialize(setting_config): #?初期化
        p.error("初期化に失敗しました")
        return False

    #?カメラの起動
    if not camera.start_camera():
            p.error("カメラを1台も開くことができませんでした")
            return False

    #?webに渡す状態。ループの中で書き換えていく
    status = {"fps": 0.0, "cpu": None, "memory": None, "hand": False, "gesture": None, "direction": None}
    last_loop_time = time.monotonic()

    try:
        while True:
            #!前のループで集めた状態をwebに渡す。

            web.publish_status(status)
            now = time.monotonic()
            status["fps"] = round(1 / (now - last_loop_time), 1) if now >last_loop_time else 0.0
            last_loop_time = now
            status["cpu"] = system.get_cpu()
            status["memory"] = system.get_mem()

            front_frame = camera.read_frame("front")

            #!メインカメラ
            if front_frame is None: #?フレーム取得失敗
                p.warning("フロントカメラの映像を取得できませんでした")
                continue

            cascade_result = cascade.cascade_process(front_frame,system.get_mem()) #?返り値：軽量化フレーム
            if cascade_result is None:
                continue

            is_motion = cascade_result["is_motion"]
            cased_frame = cascade_result["cased_frame"]

            jpeg = preview.make_jpeg(cased_frame) #?スマホに送る映像
            if jpeg is not None:
                web.publish_frame(jpeg)
            if not is_motion and not last_is_hand: #!人がいないかつ手が映っていないならモデルに投げない
                continue

            hand_landmarks = model.model_process(cased_frame,system.get_cpu(),0) #?返り値：手の認識,ランドマーク位置
            last_is_hand = hand_landmarks["is_hand"]
            status["hand"] = last_is_hand
            if not last_is_hand: #!
                status["gesture"] = None
                status["direction"] = None
                wait_point_release = False
            if not last_is_hand: #!
                wait_point_release = False
                if combo.is_combo():
                    combo_result = combo.combo_process({"confirmed_gesture": None,"confirmed_direction": None})
                continue
            #?家電選択とコンボ
            
            gesture = recognize.gesture_process(hand_landmarks)#?返り値：確定ジェスチャ,方向
            status["gesture"] = gesture["confirmed_gesture"]
            status["direction"] = gesture["confirmed_direction"]

            if wait_point_release:
                if gesture["confirmed_gesture"] == "POINT":
                    continue
                wait_point_release = False
            
            #?コンボ中ではない場合は家電を選択
            if not combo.is_combo():
                if (
                    gesture["confirmed_gesture"] == "POINT"
                    and gesture["confirmed_direction"] is not None
                ):
                    selected_appliance = appliances.select_appliance_abstract(gesture["confirmed_direction"]) #?家電の選択
                    if selected_appliance is None:
                        p.warning("指差し方向に家電がありません")
                        continue

                    combo.start_combo(selected_appliance)
                    p.success(f"家電を選択しました: "f"{selected_appliance['display_name']}")
                    continue #!家電選択に使ったPOINTはコンボへ送らない
            #?コンボ中の場合
            else:
                combo_result = combo.combo_process(gesture)
                combo_status = combo_result["status"]

                if combo_status == "COMPLETED":
                    p.success(f"コンボ成功: {combo_result['action']}")
                    feedback.feedback("go",combo_status)
                    if gesture["confirmed_gesture"] == "POINT":
                        feedback.feedback("start","start")
                        wait_point_release = True
                    #!ここでActionManagerへ送る
                    action.action_process(combo_result["action"])
                elif combo_status == "FAILED":
                    feedback.feedback("cancel",combo_status)
                    p.error("登録されたコンボと一致しませんでした")

                elif combo_status == "CANCELED":
                    feedback.feedback("cancel",combo_status)
                    p.warning("コンボをキャンセルしました")
                    

                elif combo_status == "WAITING":
                    feedback.feedback("beep",combo_status)
                    pass


            side_frame = camera.read_frame("side")
            if side_frame is None:
                continue

    finally:
        web.close()
        p.debug("終わり")

if __name__ == "__main__":
    main()