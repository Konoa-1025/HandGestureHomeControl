
#? pointing_preview.py
#? Norifumi Konndo
#? 役割：家電の中心の点(Data/homeAppliances/pointCenters.csv)を、カメラ映像をクリックして登録するツール
#?       指差しは本番と同じ devicePointing / pointingTrial で判定する。家電には送らない(画面とターミナルに出すだけ)
#! main.py とカメラを取り合うので、main.py を止めてから使う
#? 使い方：.venv/bin/python pointing_preview.py
#?   クリック：選んでいる家電の中心をそこにする    [ ]：家電を変える    x：消す
#?   s：保存    スペース：映像を止める/動かす    q / Esc：終わる

import os
import csv
import cv2

import Utils.logger as p
import Utils.configLoader as figload
import Managers.cameraManager as camera
import Managers.cascadeManager as cascade
import Managers.modelManager as model
import Managers.appliancesManager as appliances
import Recognizers.devicePointing as device_pointing
import Recognizers.pointingTrial as trial
import Feedback.pointingPreview as pointing_preview

WINDOW_NAME = "HGHC Pointing Centers"

centers = {}           #?家電の中心の点 {"AIRCON": (x, y), ...}
devices = []           #?登録できる家電の名前のリスト
selected_index = 0     #?devices の何番目を選んでいるか
unsaved = False        #?True：変えたけど、まだ保存していない
frame_shape = None     #?映像の大きさ(クリックした場所を割合にするのに使う)


def save_centers(path):
    #?中心の点をCSVに保存する
    #!いったん .tmp に書き終えてから入れ替える(書いている途中で落ちても、元のファイルが壊れない)
    tmp_path = path + ".tmp"
    with open(tmp_path, "w", encoding="utf-8", newline="") as file:
        writer = csv.writer(file)
        writer.writerow(["device", "x_normalized", "y_normalized"])
        for device in centers:
            x = centers[device][0]
            y = centers[device][1]
            writer.writerow([device, f"{x:.6f}", f"{y:.6f}"])
    os.replace(tmp_path, path)


def on_mouse(event, x, y, flags, param):
    #?窓をクリックしたときに cv2 が呼ぶ関数
    global unsaved

    if event != cv2.EVENT_LBUTTONDOWN:
        return
    if frame_shape is None:
        return

    center = pointing_preview.tool_click_to_center(x, y, frame_shape)

    #!devicePointing.load_centers は -1〜2 までしか読めないので、その外は登録しない
    if center[0] < -1 or center[0] > 2 or center[1] < -1 or center[1] > 2:
        p.warning("そこは遠すぎて登録できません")
        return

    device = devices[selected_index]
    centers[device] = center
    unsaved = True
    trial.reset() #?中心が変わったので、指している途中の家電は忘れる
    p.info(f"{device} の中心を ({center[0]:.3f}, {center[1]:.3f}) にしました(まだ保存していません)")


def main():
    global centers, devices, selected_index, unsaved, frame_shape

    settings = figload.load_setting_config()
    pointing_settings = settings["pointing"]
    centers_csv = pointing_settings["centers_csv"]

    #?本番と同じ Manager を使う(反転・Cascade・モデルの設定がそのまま効く)
    if not camera.Initialization(settings):
        return
    if not cascade.Initialization(settings):
        return
    if not model.Initialization(settings):
        return
    if not appliances.Initialization(settings):
        return
    if not trial.Initialization(settings):
        return

    #?今の中心の点を読む(ファイルがなければ空から始める)
    if os.path.exists(centers_csv):
        centers = device_pointing.load_centers(centers_csv)
        if centers is None:
            return
    else:
        centers = {}

    devices = []
    for appliance in appliances.get_appliances():
        devices.append(appliance["device"])
    if len(devices) == 0:
        p.error("appliancesMapに家電がありません")
        return

    if not camera.start_camera():
        p.error("カメラを開けませんでした(main.py が動いていたら止めてください)")
        return

    cv2.namedWindow(WINDOW_NAME, cv2.WINDOW_NORMAL)
    cv2.setMouseCallback(WINDOW_NAME, on_mouse)

    paused = False
    cased_frame = None
    hand_landmarks = {"is_hand": False, "hands": []}

    try:
        while True:
            #?映像を読む(止めているときは、最後の映像のまま)
            if not paused or cased_frame is None:
                front_frame = camera.read_frame("front")
                if front_frame is None:
                    p.warning("カメラの映像を取得できませんでした")
                    if cv2.waitKey(100) & 0xFF in (ord("q"), 27):
                        break
                    continue

                cascade_result = cascade.cascade_process(front_frame, 0)
                if cascade_result is None:
                    continue
                cased_frame = cascade_result["cased_frame"]
                frame_shape = cased_frame.shape
                hand_landmarks = model.model_process(cased_frame, 0, 0)

            #?本番と同じ判定
            result = device_pointing.compare_direction(
                hand_landmarks,
                cased_frame.shape,
                centers,
                pointing_settings["max_angle_degrees"],
                pointing_settings["min_finger_length_ratio"]
            )
            selected = trial.update(result)
            if selected is not None:
                #!家電には送らない
                p.success(f"指差しで確定(送信はしない): {selected}")

            state = {
                "state": trial.state,
                "hold_elapsed": trial.get_hold_elapsed(),
                "hold_seconds": trial.hold_seconds
            }
            image = pointing_preview.make_tool_image(cased_frame, centers, result, state, devices[selected_index], unsaved)
            cv2.imshow(WINDOW_NAME, cv2.cvtColor(image, cv2.COLOR_RGB2BGR)) #!映像はRGB、cv2.imshowはBGR

            key = cv2.waitKey(20) & 0xFF

            if key == ord("q") or key == 27: #?27はEsc
                break
            if cv2.getWindowProperty(WINDOW_NAME, cv2.WND_PROP_VISIBLE) < 1:
                break #?×で閉じた

            if key == ord(" "):
                paused = not paused

            elif key == ord("]"):
                selected_index = selected_index + 1
                if selected_index >= len(devices):
                    selected_index = 0

            elif key == ord("["):
                selected_index = selected_index - 1
                if selected_index < 0:
                    selected_index = len(devices) - 1

            elif key == ord("x"):
                device = devices[selected_index]
                if device in centers:
                    del centers[device]
                    unsaved = True
                    trial.reset()
                    p.info(f"{device} の中心を消しました(まだ保存していません)")

            elif key == ord("s"):
                save_centers(centers_csv)
                unsaved = False
                p.success(f"保存しました: {centers_csv}")

    except KeyboardInterrupt:
        print()

    finally:
        if unsaved:
            p.warning("保存していない変更は捨てました(保存するときは s を押してください)")
        camera.stop_camera()
        model.close()
        cv2.destroyAllWindows()
        cv2.waitKey(1) #!Macでは、これがないと窓が残ることがある


if __name__ == "__main__":
    main()
