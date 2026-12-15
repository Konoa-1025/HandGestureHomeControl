#? Managers/modelManager.py
#? Norifumi Kondo

import time
import Utils.logger as p

import Models.mediapipe.highModel as mediapipeHighModel
import Models.mediapipe.lowModel as mediapipeLowModel


low = 70
high = 90

backend = "mediapipe"

current_mode = "high"
old_mode = "high"

#?high / low の切り替えを落ち着かせる(切り替えるとモデルの「追いかけ」が途切れて、手を見失うので)
cpu_average_seconds = 2.0   #? CPU はこの秒数の平均で見る(その瞬間の値は大きくぶれる)
switch_hold_seconds = 5.0   #? 切り替えたら、この秒数は次の切り替えをしない
cpu_samples = []            #? [(時刻, CPU), ...] 平均を出すための、ここ cpu_average_seconds 秒の値
last_switch_time = None     #? 最後に切り替えた時刻(まだならNone)


def Initialization(settings):
    global low
    global high
    global backend
    global pipetrtHighModel

    p.info("modelManagerを初期化中")

    try:
        backend = settings["model"]["backend"]

    except KeyError:
        p.error("model.backendの設定がありません")
        return False

    # =====================================
    # MediaPipe
    # =====================================

    if backend == "mediapipe":

        p.info("MediaPipe backendを使用します")

        low = settings["model"]["switch_threshold"]["cpu_percent"]["low"]

        high = settings["model"]["switch_threshold"]["cpu_percent"]["high"]

        #!古い setup_config(Jetson)にはないので、そのときは初めの値(2秒・5秒)を使う
        set_switch_timing(settings["model"]["switch_threshold"])

        # lowとhighの順番チェック
        if low >= high:
            p.error("model設定エラー")
            p.error("lowはhighより小さくしてください")
            return False

        # ヒステリシス幅チェック
        if high - low < 10:
            p.error("model設定エラー")
            p.error("ヒステリシス幅は10%以上必要です")
            p.error(
                f"現在 : {high - low}%"
            )
            return False

        p.info(
            "MediaPipe highModelを初期化中"
        )

        if not mediapipeHighModel.Initialization(
            settings
        ):
            p.error(
                "MediaPipe highModelの初期化に失敗しました"
            )
            return False

        p.info(
            "MediaPipe lowModelを初期化中"
        )

        if not mediapipeLowModel.Initialization(
            settings
        ):
            p.error(
                "MediaPipe lowModelの初期化に失敗しました"
            )
            return False

    # =====================================
    # PipeTRT
    # =====================================

    elif backend == "pipetrt":
        #!PipeTRT は Jetson にしかないので、pipetrt を使うときだけ読み込む
        import Models.pipetrt.highmodel as pipetrtHighModel

        p.info("PipeTRT backendを使用します")

        p.info(
            "PipeTRT highModelを初期化中"
        )

        if not pipetrtHighModel.Initialization(
            settings
        ):
            p.error(
                "PipeTRT highModelの初期化に失敗しました"
            )
            return False

    # =====================================
    # 不明なbackend
    # =====================================

    else:
        p.error(
            f"不明なmodel backendです: {backend}"
        )
        return False

    p.success("modelManagerの初期化完了")

    return True


def set_switch_timing(switch_settings):
    global cpu_average_seconds
    global switch_hold_seconds
    global cpu_samples
    global last_switch_time

    if "cpu_average_seconds" in switch_settings:
        cpu_average_seconds = switch_settings["cpu_average_seconds"]

    if "hold_seconds" in switch_settings:
        switch_hold_seconds = switch_settings["hold_seconds"]

    cpu_samples = []
    last_switch_time = None


def get_cpu_average(cpu_usage_rate):
    #?今の CPU を足して、ここ cpu_average_seconds 秒の平均を返す
    global cpu_samples

    now = time.monotonic()
    cpu_samples.append((now, cpu_usage_rate))

    #?古いものを捨てる
    new_samples = []
    for sample_time, sample_cpu in cpu_samples:
        if now - sample_time <= cpu_average_seconds:
            new_samples.append((sample_time, sample_cpu))
    cpu_samples = new_samples

    total = 0
    for sample_time, sample_cpu in cpu_samples:
        total = total + sample_cpu

    return total / len(cpu_samples)


def model_selection(
    frame,
    select_mode="high"
):

    # =====================================
    # MediaPipe
    # =====================================

    if backend == "mediapipe":

        if select_mode == "low":
            return mediapipeLowModel.run(
                frame
            )

        return mediapipeHighModel.run(
            frame
        )

    # =====================================
    # PipeTRT
    # =====================================

    elif backend == "pipetrt":

        return pipetrtHighModel.run(
            frame
        )

    p.error(
        f"不明なmodel backendです: {backend}"
    )

    return {
        "is_hand": False,
        "hands": []
    }


def model_process(
    frame,
    cpu_usage_rate,
    gpu_usage_rate=None
):

    global current_mode
    global old_mode
    global last_switch_time

    if frame is None:
        p.error("フレームがNoneです")

        return {
            "is_hand": False,
            "hands": []
        }

    # =====================================
    # MediaPipe
    # CPU負荷によってhigh / low切替
    # =====================================

    if backend == "mediapipe":

        cpu_average = get_cpu_average(cpu_usage_rate)

        #?切り替えたばかりなら、まだ切り替えない(行ったり来たりを止める)
        can_switch = True
        if last_switch_time is not None:
            if time.monotonic() - last_switch_time < switch_hold_seconds:
                can_switch = False

        if can_switch and cpu_average >= high:

            current_mode = "low"

            if old_mode != current_mode:
                p.change(
                    f"MediaPipe lowModel（CPUの平均 {round(cpu_average)}%）"
                )

                old_mode = current_mode
                last_switch_time = time.monotonic()

        elif can_switch and cpu_average <= low:

            current_mode = "high"

            if old_mode != current_mode:
                p.change(
                    f"MediaPipe highModel（CPUの平均 {round(cpu_average)}%）"
                )

                old_mode = current_mode
                last_switch_time = time.monotonic()

        return model_selection(
            frame,
            current_mode
        )

    # =====================================
    # PipeTRT
    # 現在はhighModel固定
    # =====================================

    elif backend == "pipetrt":

        return model_selection(
            frame,
            "high"
        )

    return {
        "is_hand": False,
        "hands": []
    }

def close():
    #?終わるときに呼ぶ。使っているbackendのモデルを閉じる
    if backend == "mediapipe":
        mediapipeHighModel.close()
        mediapipeLowModel.close()

    elif backend == "pipetrt":
        #!pipetrtHighModel は Initialization() の中で import している（global）。初期化前だとないので確かめる
        if "pipetrtHighModel" in globals():
            pipetrtHighModel.close()

    p.info("modelManagerを終了しました")
