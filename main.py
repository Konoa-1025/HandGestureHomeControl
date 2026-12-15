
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
import Managers.cropManager as crop
import Managers.idleManager as idle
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
import Managers.pointingManager as pointing


movie_send = False #?録画映像を流しているときに、本物の家電に送るか(webの「家電に送る」。初めは送らない)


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

    #!角度方式では、LIGHTはコンボに行かずに all_lights_power_off を出すので、お題にするとクリアできない
    if pointing.is_angle_method() and "LIGHT" in pointable:
        pointable.remove("LIGHT")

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
        experiment.start(change["experiment"], change["count"], make_experiment_combo_list(), change["item"])

    elif change["type"] == "experiment_stop":
        experiment.stop()

    elif change["type"] == "record_start":
        record.start(change["name"])

    elif change["type"] == "record_stop":
        record.stop()

    elif change["type"] == "status_log_start":
        experiment.start_status_log(change["item"])

    elif change["type"] == "status_log_stop":
        experiment.stop_status_log()

    elif change["type"] == "check":
        experiment.set_check(change["id"], change["done"])

    elif change["type"] == "movie":
        handle_movie_change(change, status)

    elif change["type"] == "view":
        handle_view_change(change, status)

    elif change["type"] in ("restart", "stop"):
        p.info("再起動します" if change["type"] == "restart" else "停止します")
        return change["type"]

    return None


def handle_movie_change(change, status):
    #?録画映像のボタン(webの「カメラ」タブ)。cameraManagerに指示する
    global movie_send

    movie_action = change["action"]

    if movie_action == "start":
        path = figload.get_movie_path(change["name"]) #!一覧にある名前だけ(好きな場所のファイルを開けないように)
        if path is None:
            p.error(f"録画映像が見つかりません: {change['name']}")
            return
        if camera.open_movie(path, change["name"]):
            combo.reset_combo() #?カメラの途中のコンボが残らないように
            crop.reset() #?カメラのときの四角を使わないように

    elif movie_action == "stop":
        camera.close_movie()
        combo.reset_combo()
        crop.reset()

    elif movie_action == "pause":
        camera.set_movie_paused(True)

    elif movie_action == "resume":
        camera.set_movie_paused(False)

    elif movie_action == "restart":
        camera.restart_movie()

    elif movie_action == "loop":
        camera.set_movie_loop(change["value"])

    elif movie_action == "send":
        movie_send = change["value"]
        if movie_send:
            p.warning("録画映像でも、本物の家電に送ります")
        else:
            p.info("録画映像のときは、家電に送りません")

    elif movie_action == "refresh":
        #?動画の一覧を読み直す(フォルダに動画を足したとき)
        web.publish_settings(figload.make_settings_view(figload.load_user_config()))

    status["movie"] = make_movie_info()


def handle_view_change(change, status):
    #?表示(webの「カメラ」タブ)：すぐ反映して、user_config に保存する
    if not pointing.set_mode(change["pointing"]):
        p.error("指差しのモードを変えられませんでした(前のままにします)")

    preview.set_draw_pointing(change["draw_pointing"])
    preview.set_window_enabled(change["window"]) #!画面がないと窓は作れない(そのときはオフのまま)
    crop.set_enabled(change["crop"])

    #?保存するのは「本当に今そうなっている値」(変えられなかったものは前のまま)
    view = make_view_info()
    figload.save_view(view)
    status["view"] = view
    p.success(f"表示を変えました: 指差し {view['pointing']} / 線 {view['draw_pointing']} / PCの窓 {view['window']} / 手の切り出し {view['crop']}")


def make_view_info():
    #?webに見せる表示の今の値(pointingManagerとpreviewManagerから集める)
    preview_info = preview.get_view_info()
    return {
        "pointing": pointing.get_mode(),
        "draw_pointing": preview_info["draw_pointing"],
        "window": preview_info["window"],
        "crop": crop.is_enabled(),
    }


def make_movie_info():
    #?webに見せる録画映像の状態(cameraManagerの状態 ＋ 家電に送るか)
    info = camera.get_movie_info()
    info["send"] = movie_send
    return info


def send_action(action_name):
    #?家電に命令を送る。返り値：成功したらTrue、失敗したらFalse、送らなかったらNone
    #!録画映像を流しているときは、webで「家電に送る」にしたときだけ送る(昔の映像で、今の部屋の家電が動かないように)
    if camera.is_movie() and not movie_send:
        p.info(f"録画映像なので家電には送りません: {action_name}")
        return None

    return action.action_process(action_name)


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
    #?success：True(成功) / False(失敗) / None(録画映像なので送らなかった)
    record = {
        "time": time.strftime("%H:%M:%S"),
        "appliance": appliance,
        "action": action_name,
        "success": success,
    }
    status["actions"].insert(0, record)

    #!増えすぎないように、一番古いもの(一番下)を消す
    if len(status["actions"]) > ACTION_LOG_MAX:
        status["actions"].pop()


def run_pointing_action(status, action_name):
    #?角度方式でLIGHTを指差したとき：コンボに行かずに、すぐ家電を動かす
    #?コンボが成功したとき(COMPLETED)と同じように、操作の記録・実験・web に残す
    light = appliances.get_appliance("LIGHT")
    experiment.combo_started(light) #?実験：コンボの実験中なら、ここから時間を測ったことにする

    send_started_at = time.monotonic()
    action_success = send_action(action_name) #?返り値：成功True / 失敗False / 送らなかったNone
    send_seconds = round(time.monotonic() - send_started_at, 3) #?家電に命令を送るのにかかった時間
    if action_success is None:
        send_seconds = None #?送っていないので、かかった時間もない

    if action_success is None:
        feedback.feedback("go") #?指差しは成功したので go の音
    elif action_success:
        p.success(f"指差しで照明を操作しました: {action_name}")
        feedback.feedback("go")
    else:
        p.error(f"照明の操作に失敗しました: {action_name}")
        feedback.feedback("cancel")

    add_action_log(status, "LIGHT", action_name, action_success)
    experiment.combo_finished("COMPLETED", action_name, "LIGHT", action_success, send_seconds)
    web.publish_home(make_home_view()) #?家電の状態が変わったので送り直す


def close_managers():
    #?終わるときに呼ぶ。止めないと困るものを順番に止める
    #!1つ失敗しても残りは止めたいので、1つずつ try で囲む
    for name, close_function in (
        ("録画", record.stop),                      #!止めないと動画ファイルが完成しない
        ("PCの窓", preview.close_window),
        ("状態の記録", experiment.stop_status_log),
        ("web", web.close),                        #?ポートを解放する
        ("カメラ", camera.stop_camera),
        ("モデル", model.close),
        ("ECHONET", echonet.close),                 #!受信スレッドを止めないと、プログラムが終われない
        ("効果音", feedback.close),
    ):
        try:
            close_function()
        except Exception as error:
            p.warning(f"{name}の終了処理中にエラー: {error}")


def make_home_view():
    #?webの「家電」タブに見せるもの。3つのManagerから集める
    return {
        "devices": echonet.get_device_states(),  #?家電の状態(ECHONETの機器ごと)
        "appliances": appliances.get_appliances(), #?家電の名前と指差しの方向
        "combos": combo.get_combo_list(),         #?コンボの一覧
    }


def main():
    #?返り値：再起動するならTrue
    restart = False
    wait_point_release = False
    last_is_hand = False
    setting_config = figload.load_setting_config() #?設定の読み込み
    if not initializer.Managers_initialize(setting_config): #?初期化
        p.error("初期化に失敗しました")
        close_managers() #!途中まで初期化できていたもの(webのポート・ECHONETの受信スレッドなど)を止める
        return False

    #?設定画面に見せるもの(パスワードなし)
    web.publish_settings(figload.make_settings_view(figload.load_user_config()))

    #?「家電」タブに見せるもの(このあとは、家電を操作したときだけ送り直す)
    web.publish_home(make_home_view())

    #?初期化が終わったので、画面を開くURLを表示する
    web.show_urls()

    #?カメラの起動
    if not camera.start_camera():
        #?カメラがなくても止めない(webの「カメラ」タブから録画映像を流して使えるように)
        p.warning("カメラを1台も開くことができませんでした。webの「カメラ」タブから録画映像を流せます")

    #?webに渡す状態。ループの中で書き換えていく
    status = {"fps": 0.0, "cpu": None, "memory": None, "hand": False, "gesture": None, "direction": None,
                "flip": setting_config["camera"]["flip"], "restart_needed": False,
                "uptime": 0,           #?起動してからの秒数
                "version": system.get_version(), #?gitのタグ(webの一番下に出す)
                "cascade_mode": None,  #?high / low
                "raw_gesture": None,   #?確定前のジェスチャー
                "angle": None,         #?指差しの角度(右が0度、反時計回りが+)
                "combo": combo.get_combo_info(),
                "actions": [],         #?操作の記録(add_action_logで足す)
                "experiment": experiment.get_info(), #?課題研究の実験
                "record": record.get_info(),         #?録画
                "movie": make_movie_info(),          #?録画映像(流しているか・何秒目か・家電に送るか)
                "view": make_view_info(),            #?表示(指差しのモード・線・PCの窓・手の切り出し)
                "crop_box": None,                    #?手の切り出しの四角(画面の割合)
                "idle": False}                       #?省エネ中か
    start_time = time.monotonic()
    last_loop_time = time.monotonic()

    try:
        while True:
            #!前のループで集めた状態をwebに渡す。

            web.publish_status(status)
            record.write_frame(status) #?録画：前のループの映像・手・状態を書く(publish_statusと同じ理由でループの最初)
            web_result = handle_web_changes(status) #?スマホからの変更(設定・ログ削除・実験・再起動・停止)
            if web_result is not None:
                restart = (web_result == "restart")
                break
            #?PCの窓：前のループの映像・状態・指差しの線(publish_statusと同じ理由でループの最初)
            if preview.show_window(status, pointing.get_preview()) == "stop":
                p.info("停止します")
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
            status["movie"] = make_movie_info()
            status["view"] = make_view_info() #!窓を×で閉じたときも、webのチェックが外れるように毎回入れる
            status["crop_box"] = crop.get_box() #?手の切り出しの四角(PCの窓に描く。前のループのもの)
            status["idle"] = idle.is_idle()
            experiment.status_log_process(status, record.is_recording()) #?状態の記録(1秒ごとにCSVへ)

            front_frame = camera.read_frame("front")

            #!メインカメラ
            if front_frame is None: #?フレーム取得失敗
                if camera.get_capture("front") is None and not camera.is_movie():
                    #?カメラがなく、録画映像も流していない：少し待つ
                    #!待たないとループが空回りして、CPUを使い切り、ログも毎回出てしまう
                    time.sleep(0.1)
                    continue
                p.warning("フロントカメラの映像を取得できませんでした")
                continue

            cascade_result = cascade.cascade_process(front_frame,system.get_mem()) #?返り値：軽量化フレーム
            if cascade_result is None:
                continue

            is_motion = cascade_result["is_motion"]
            cased_frame = cascade_result["cased_frame"]

            #?省エネ：動きも手もない時間が続いたらゆっくりにする(コンボ中・実験中はゆっくりにしない)
            is_active = False
            if is_motion or last_is_hand:
                is_active = True
            if combo.is_combo() or experiment.is_running():
                is_active = True
            idle.update(is_active)
            record.set_frame(cased_frame) #?録画する映像(手はまだ空)
            preview.set_frame(cased_frame) #?PCの窓に出す映像(描くのは次のループの最初)

            #?スマホに送る映像。指差しの線は前のループの結果(この下でモデルを動かす前なので)
            jpeg = preview.make_jpeg(cased_frame, pointing.get_preview(), crop.get_box())
            if jpeg is not None:
                web.publish_frame(jpeg)
            if not is_motion and not last_is_hand: #!人がいないかつ手が映っていないならモデルに投げない
                crop.reset() #?モデルを動かさない間は、切る四角も出さない
                idle.wait(now) #?省エネ中なら、ここで少し待つ(nowはこのループの最初の時刻)
                continue

            #?手の切り出し：手のありそうな所だけを切ってモデルに渡す(遠くの小さい手も見つかるように)
            crop.decide_box(cased_frame.shape, cascade_result["motion_box"]) #?前の手 → 動いたところ → 画面全体 の順に決める
            crop_frame = crop.cut(cased_frame)
            hand_landmarks = model.model_process(crop_frame,system.get_cpu(),0) #?返り値：手の認識,ランドマーク位置
            hand_landmarks = crop.restore(hand_landmarks) #!手の点を元の画面の割合に戻す(この下は今までどおり)
            last_is_hand = hand_landmarks["is_hand"]
            record.set_hands(hand_landmarks["hands"]) #?録画に描く手の点

            #?角度方式の指差し(pointing.enabledがfalseなら何もしない)
            #!手がないときも呼ぶ(途切れの判定と、線のプレビューを消すため)
            #?コンボ中・実験中(ジェスチャー・指差し)・指を下ろすのを待っている間は、角度の計算だけして確定はしない
            allow_selection = True
            if combo.is_combo():
                allow_selection = False
            if experiment.is_running() and experiment.get_type() != "combo":
                allow_selection = False
            if wait_point_release:
                allow_selection = False
            pointing_event = pointing.update(hand_landmarks, cased_frame.shape, allow_selection) #?返り値：action, appliance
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
                selected_appliance = None

                if pointing.is_angle_method():
                    #?角度方式：pointingManagerが0.5秒指し続けたら確定したものを使う
                    if pointing_event["action"] is not None:
                        #?LIGHT：コンボに行かずに all_lights_power_off
                        run_pointing_action(status, pointing_event["action"])
                        wait_point_release = True #!指し続けても何回も動かないように
                        continue

                    selected_appliance = pointing_event["appliance"]
                    if selected_appliance is None:
                        continue #?まだ確定していない

                else:
                    #?8方向方式：確定した方向に登録された家電を選ぶ(今までどおり)
                    if (
                        gesture["confirmed_gesture"] == "POINT"
                        and gesture["confirmed_direction"] is not None
                    ):
                        selected_appliance = appliances.select_appliance_abstract(gesture["confirmed_direction"]) #?家電の選択
                        if selected_appliance is None:
                            p.warning("指差し方向に家電がありません")
                            continue

                if selected_appliance is not None:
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
                    action_success = send_action(combo_result["action"]) #?返り値：成功True / 失敗False / 送らなかったNone
                    send_seconds = round(time.monotonic() - send_started_at, 3) #?家電に命令を送るのにかかった時間
                    if action_success is None:
                        send_seconds = None #?送っていないので、かかった時間もない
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

    except KeyboardInterrupt:
        #?Ctrl+C を押したとき。エラーではないので、赤い表示(Traceback)は出さずに止める
        print() #?ターミナルに出る「^C」の後で改行する
        p.info("Ctrl+Cで停止します")
        restart = False

    finally:
        close_managers()
        p.debug("終わり")

    return restart

if __name__ == "__main__":
    p.start_log_file() #?起動から停止までのログを Data/logs/ に保存する
    try:
        restart = main()
    except KeyboardInterrupt:
        #!初期化の途中など、main() のループに入る前に Ctrl+C を押したとき
        print()
        p.info("Ctrl+Cで停止します")
        restart = False
    finally:
        p.close_log_file()

    if restart:
        #?自分自身を同じ引数で起動し直す(プロセスごと入れ替わる)
        print("再起動します")
        os.execv(sys.executable, [sys.executable] + sys.argv)