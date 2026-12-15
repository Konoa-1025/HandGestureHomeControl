#? Managers/idleManager.py
#? Norifumi Konndo
#? 役割：省エネ。人が動いていない・手もない時間が続いたら、ループをゆっくりにして CPU を下げる
#?       (人が動いたら、すぐ全力に戻す)

import time
import Utils.logger as p

enabled = True          #? True：省エネを使う
after_seconds = 3.0     #? 動きも手もない時間が、この秒数続いたら省エネにする
idle_fps = 10           #? 省エネ中のループの速さ(1秒に何回)

idle = False            #? True：省エネ中
last_active_time = 0.0  #? 最後に「動きか手があった」時刻


def Initialization(settings):
    global enabled
    global after_seconds
    global idle_fps
    global idle
    global last_active_time

    p.info("idleManagerを初期化中")

    #!古い setup_config(Jetson)には "idle" がないので、そのときは初めの値で動かす
    if "idle" in settings:
        try:
            enabled = settings["idle"]["enabled"]
            after_seconds = settings["idle"]["after_seconds"]
            idle_fps = settings["idle"]["fps"]

        except KeyError as error:
            p.error(f"idleManagerの設定が不足しています: {error}")
            return False
    else:
        p.warning("setup_configにidleがないので、初めの値を使います(見本はex_setup_config)")

    if after_seconds < 0:
        p.error("idle.after_secondsは0以上にしてください")
        return False

    if idle_fps <= 0:
        p.error("idle.fpsは0より大きくしてください")
        return False

    idle = False
    last_active_time = time.monotonic()

    p.success(f"idleManagerの初期化完了（省エネ: {enabled}、{after_seconds}秒で{idle_fps}fpsに）")
    return True


#? 毎ループ呼ぶ。is_active：動きか手があった(コンボ中・実験中も True にする)
def update(is_active):
    global idle
    global last_active_time

    now = time.monotonic()

    if is_active:
        last_active_time = now
        if idle:
            idle = False
            p.info("動きがあったので、全力に戻します")
        return

    if not enabled:
        return

    if not idle and now - last_active_time >= after_seconds:
        idle = True
        p.info(f"動きがないので、省エネにします（約{idle_fps}fps）")


#? 省エネ中なら、ループの始まりから 1/idle_fps 秒たつまで待つ
#? loop_started_at：そのループの最初の time.monotonic()
def wait(loop_started_at):
    if not idle:
        return

    remaining = 1 / idle_fps - (time.monotonic() - loop_started_at)
    if remaining > 0:
        time.sleep(remaining)


def is_idle():
    return idle
