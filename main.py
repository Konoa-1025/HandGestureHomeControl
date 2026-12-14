
#? main.py
#? Norifumi Konndo
#! Python 3.11以上指定
#? 役割：親,司令塔

import os
import sys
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
import Managers.echonetManager as echonet
import Managers.previewManager as preview
import Managers.feedbackManager as feedback
import Managers.webManager as web
import Managers.experimentManager as experiment
import Managers.recordManager as record



def apply_user_config(old_config, new_config, status):
    #?新しいユーザー設定を保存して、すぐ反映できるもの(反転)を反映する
    figload.save_user_config(new_config)
    camera.set_flip(new_config["camera"]["flip"]) #?反転はすぐ反映
    status["flip"] = new_config["camera"]["flip"]

    #?接続先・家・効果音が変わったら、再起動するまで反映されない
    for keys in (("camera", "sources"), ("echonet", "device_map_csv"), ("sound", "type")):
        if old_config[keys[0]][keys[1]] != new_config[keys[0]][keys[1]]:
            status["restart_needed"] = True

    web.publish_settings(figload.make_settings_view(new_config))
    p.success("設定を保存しました")


def make_experiment_combo_list():
    #?コンボの実験のお題にするもの：指差しで選べる家電(方向がある家電)のコンボだけ
    #!TESTのように方向がない家電は選べないので、お題にするとクリアできない
    pointable = []
    for appliance in appliances.get_appliances():
        if appliance["abstract"]:
            pointable.append(appliance["device"])

    combo_list = []
    for target in combo.get_combo_list():
        if target["appliance"] in pointable:
            combo_list.append(target)
    return combo_list


def handle_change(change, status):
    #?スマホからの変更を1つ処理する。返り値："restart" / "stop" / None
    if change["type"] == "settings":
        old_config = figload.load_user_config()
        new_config, reason = figload.merge_user_config(old_config, change["data"])
        if new_config is None:
            p.error(f"設定を変更できませんでした: {reason}")
            return None
        apply_user_config(old_config, new_config, status)

    elif change["type"] == "delete_log":
        p.delete_log_file(change["name"])

    elif change["type"] == "experiment_start":
        #?実験中にコンボが残っていると邪魔になるので、いったん消してから始める
        combo.reset_combo()
        experiment.start(change["experiment"], change["count"], make_experiment_combo_list())

    elif change["type"] == "experiment_stop":
        experiment.stop()

    elif change["type"] == "record_start":
        record.start(change["name"])

    elif change["type"] == "record_stop":
        record.stop()

    elif change["type"] == "status_log_start":
        experiment.start_status_log()

    elif change["type"] == "status_log_stop":
        experiment.stop_status_log()

    elif change["type"] == "check":
        experiment.set_check(change["id"], change["done"])

    elif change["type"] in ("restart", "stop"):
        p.info("再起動します" if change["type"] == "restart" else "停止します")
        return change["type"]

    return None


def handle_web_changes(status):
    #?スマホから届いた変更をすべて処理する。返り値："restart" / "stop" / None
    for change in web.get_changes():
        result = handle_change(change, status)
        if result is not None:
            return result #!再起動・停止のときは、残りの変更は処理しない
    return None


ACTION_LOG_MAX = 5 #?webに見せる操作の記録の件数

def add_action_log(status, appliance, action_name, success):
    #?家電を操作した記録を1件足す。新しいものを一番上(0番目)に入れる
    record = {
        "time": time.strftime("%H:%M:%S"),
        "appliance": appliance,
        "action": action_name,
        "success": bool(success),
    }
    status["actions"].insert(0, record)

    #!増えすぎないように、一番古いもの(一番下)を消す
    if len(status["actions"]) > ACTION_LOG_MAX:
        status["actions"].pop()


def make_home_view():
    #?webの「家電」タブに見せるもの。3つのManagerから集める
    return {
        "devices": echonet.get_device_states(),  #?家電の状態(ECHONETの機器ごと)
        "appliances": appliances.get_appliances(), #?家電の名前と指差しの方向
        "combos": combo.get_combo_list(),         #?コンボの一覧
    }


#! ===== 時間の計測(一時的。原因が分かったら消す) =====
#?ループの中に lap("名前") を置くと、前の lap からそこまでの時間が「名前」の区間に足される
#?5秒ごとに、1ループあたりの平均(ms)をログに出す。continueで飛ばされた区間は0として平均に入る
timing_total = {}                         #?区間ごとの合計時間(秒)
timing_count = 0                          #?何ループ分たまったか
timing_last = time.perf_counter()         #?前の区切りの時刻
timing_report_at = time.monotonic() + 5   #?次にログに出す時刻

def lap(name):
    global timing_last
    now = time.perf_counter()
    timing_total[name] = timing_total.get(name, 0.0) + (now - timing_last)
    timing_last = now

def report_timing():
    global timing_total, timing_count, timing_report_at
    timing_count += 1
    if time.monotonic() < timing_report_at:
        return
    loop_ms = sum(timing_total.values()) / timing_count * 1000
    text = " / ".join(
        f"{name}:{total / timing_count * 1000:.1f}"
        for name, total in timing_total.items()
    )
    p.info(f"[計測] 1ループ平均 {loop_ms:.1f}ms ({timing_count}回) 内訳(ms) {text}")
    timing_total = {}
    timing_count = 0
    timing_report_at = time.monotonic() + 5
#! ===== 時間の計測ここまで =====

def main():
    #?返り値：再起動するならTrue
    restart = False
    wait_point_release = False
    last_is_hand = False
    setting_config = figload.load_setting_config() #?設定の読み込み
    if not initializer.Managers_initialize(setting_config): #?初期化
        p.error("初期化に失敗しました")
        web.close() #!webManagerまで初期化できていた場合、ポートを解放する
        return False

    #?設定画面に見せるもの(パスワードなし)
    web.publish_settings(figload.make_settings_view(figload.load_user_config()))

    #?「家電」タブに見せるもの(このあとは、家電を操作したときだけ送り直す)
    web.publish_home(make_home_view())

    #?初期化が終わったので、画面を開くURLを表示する
    web.show_urls()

    #?カメラの起動
    if not camera.start_camera():
            p.error("カメラを1台も開くことができませんでした")
            web.close()
            return False

    #?webに渡す状態。ループの中で書き換えていく
    status = {"fps": 0.0, "cpu": None, "memory": None, "hand": False, "gesture": None, "direction": None,
                "flip": setting_config["camera"]["flip"], "restart_needed": False,
                "uptime": 0,           #?起動してからの秒数
                "cascade_mode": None,  #?high / low
                "raw_gesture": None,   #?確定前のジェスチャー
                "angle": None,         #?指差しの角度(右が0度、反時計回りが+)
                "combo": combo.get_combo_info(),
                "actions": [],         #?操作の記録(add_action_logで足す)
                "experiment": experiment.get_info(), #?課題研究の実験
                "record": record.get_info()}         #?録画
    start_time = time.monotonic()
    last_loop_time = time.monotonic()

    try:
        while True:
            lap("判定・家電など") #!計測：前のループのモデルの後〜ここまで(continueした区間もここに入る)
            report_timing()       #!計測

            #!前のループで集めた状態をwebに渡す。

            web.publish_status(status)
            record.write_frame(status) #?録画：前のループの映像・手・状態を書く(publish_statusと同じ理由でループの最初)
            lap("録画書き込み") #!計測
            web_result = handle_web_changes(status) #?スマホからの変更(設定・ログ削除・実験・再起動・停止)
            if web_result is not None:
                restart = (web_result == "restart")
                break
            now = time.monotonic()
            status["fps"] = round(1 / (now - last_loop_time), 1) if now >last_loop_time else 0.0
            last_loop_time = now
            status["cpu"] = system.get_cpu()
            status["memory"] = system.get_mem()
            status["uptime"] = round(now - start_time)
            #!この下はcontinueで飛ばされることがあるので、毎回見せたいものはここで入れる
            status["cascade_mode"] = cascade.get_mode()
            status["combo"] = combo.get_combo_info()
            status["experiment"] = experiment.get_info()
            status["record"] = record.get_info()
            experiment.status_log_process(status, record.is_recording()) #?状態の記録(1秒ごとにCSVへ)

            lap("web・状態") #!計測
            front_frame = camera.read_frame("front")
            lap("カメラ") #!計測

            #!メインカメラ
            if front_frame is None: #?フレーム取得失敗
                p.warning("フロントカメラの映像を取得できませんでした")
                continue

            cascade_result = cascade.cascade_process(front_frame,system.get_mem()) #?返り値：軽量化フレーム
            lap("Cascade") #!計測
            if cascade_result is None:
                continue

            is_motion = cascade_result["is_motion"]
            cased_frame = cascade_result["cased_frame"]
            record.set_frame(cased_frame) #?録画する映像(手はまだ空)

            jpeg = preview.make_jpeg(cased_frame) #?スマホに送る映像
            if jpeg is not None:
                web.publish_frame(jpeg)
            lap("JPEG") #!計測
            if not is_motion and not last_is_hand: #!人がいないかつ手が映っていないならモデルに投げない
                continue

            hand_landmarks = model.model_process(cased_frame,system.get_cpu(),0) #?返り値：手の認識,ランドマーク位置
            lap("モデル") #!計測
            last_is_hand = hand_landmarks["is_hand"]
            record.set_hands(hand_landmarks["hands"]) #?録画に描く手の点
            status["hand"] = last_is_hand
            if not last_is_hand: #!
                status["gesture"] = None
                status["direction"] = None
                status["raw_gesture"] = None
                status["angle"] = None
                wait_point_release = False
            if not last_is_hand: #!
                wait_point_release = False
                experiment.no_hand() #?実験：手を下ろした
                if combo.is_combo():
                    combo_result = combo.combo_process({"confirmed_gesture": None,"confirmed_direction": None})
                    if combo_result["status"] == "CANCELED":
                        experiment.combo_finished("CANCELED") #?実験：手が消えてコンボが終わった
                continue
            #?家電選択とコンボ

            gesture = recognize.gesture_process(hand_landmarks)#?返り値：確定ジェスチャ,方向
            status["gesture"] = gesture["confirmed_gesture"]
            status["direction"] = gesture["confirmed_direction"]
            status["raw_gesture"] = gesture["raw_gesture"]
            status["angle"] = gesture["angle"]

            #?実験(ジェスチャー・指差し)の間は、家電を操作しない(お題の手で家電が動かないように)
            if experiment.is_running() and experiment.get_type() != "combo":
                trial_result = experiment.hand_process(gesture)
                if trial_result is not None:
                    #?正解なら go、まちがいなら cancel の音
                    feedback.feedback("go" if trial_result["correct"] else "cancel")
                continue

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
                    experiment.combo_started(selected_appliance) #?実験：コンボが始まった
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
                    send_started_at = time.monotonic()
                    action_success = action.action_process(combo_result["action"]) #?返り値：成功したらTrue
                    send_seconds = round(time.monotonic() - send_started_at, 3) #?家電に命令を送るのにかかった時間
                    add_action_log(status, combo_result["appliance"], combo_result["action"], action_success)
                    experiment.combo_finished("COMPLETED", combo_result["action"], combo_result["appliance"], action_success, send_seconds)
                    web.publish_home(make_home_view()) #?家電の状態が変わったので送り直す
                elif combo_status == "FAILED":
                    feedback.feedback("cancel",combo_status)
                    p.error("登録されたコンボと一致しませんでした")
                    experiment.combo_finished("FAILED")

                elif combo_status == "CANCELED":
                    feedback.feedback("cancel",combo_status)
                    p.warning("コンボをキャンセルしました")
                    experiment.combo_finished("CANCELED")
                    

                elif combo_status == "WAITING":
                    feedback.feedback("beep",combo_status)
                    pass


            side_frame = camera.read_frame("side")
            if side_frame is None:
                continue

    finally:
        record.stop() #!止めないと動画ファイルが完成しない
        experiment.stop_status_log()
        web.close()
        camera.stop_camera()
        p.debug("終わり")

    return restart

if __name__ == "__main__":
    p.start_log_file() #?起動から停止までのログを Data/logs/ に保存する
    try:
        restart = main()
    finally:
        p.close_log_file()

    if restart:
        #?自分自身を同じ引数で起動し直す(プロセスごと入れ替わる)
        print("再起動します")
        os.execv(sys.executable, [sys.executable] + sys.argv)