
#? Recognizers/devicePointing.py
#? Norifumi Konndo
#? 役割：人差し指の向きと、家電の中心の点への向きの「角度」を比べて、指している家電を選ぶ（角度方式）

import Utils.logger as p
import Recognizers.gestureRecognizer as gesture
import csv
import math

#? 中心の点は -1〜2 まで書ける（画面の外にある家電も指せるように）
MIN_POSITION = -1
MAX_POSITION = 2

#? 中心の点のCSVを読んで、{"AIRCON": (x, y), ...} の辞書にして返す
#? 読めなかったときは None を返す
def load_centers(path):
    centers = {}

    try:
        file = open(path, encoding="utf-8-sig", newline="") #? utf-8-sig：Excelで保存したときの先頭の印(BOM)を無視する
    except OSError:
        p.error(f"中心の点のCSVが開けません：{path}")
        return None

    with file:
        reader = csv.DictReader(file) #? 1行目を列名にして、1行ずつ辞書で読む

        columns = reader.fieldnames
        if columns is None:
            p.error("中心の点のCSVが空です")
            return None
        if "device" not in columns or "x_normalized" not in columns or "y_normalized" not in columns:
            p.error("中心の点のCSVには device, x_normalized, y_normalized の列が必要です")
            return None

        for row in reader:
            device = row["device"]
            if device is None or device.strip() == "":
                continue #? 空の行は飛ばす
            device = device.strip()

            if device in centers:
                p.error(f"中心の点のCSVで家電が2回出てきます：{device}")
                return None

            try:
                x = float(row["x_normalized"])
                y = float(row["y_normalized"])
            except (TypeError, ValueError):
                p.error(f"中心の点のCSVの{reader.line_num}行目の数字が読めません")
                return None

            if x < MIN_POSITION or x > MAX_POSITION or y < MIN_POSITION or y > MAX_POSITION:
                p.error(f"中心の点のCSVの{reader.line_num}行目：座標は {MIN_POSITION}〜{MAX_POSITION} で書いてください")
                return None

            centers[device] = (x, y)

    return centers

#? 2つのベクトルのなす角度（度）を返す
#? 内積の式：cosθ = (a・b) / (|a| × |b|)
def _angle_between(vector_a, vector_b):
    length_a = math.hypot(vector_a[0], vector_a[1])
    length_b = math.hypot(vector_b[0], vector_b[1])

    dot = vector_a[0] * vector_b[0] + vector_a[1] * vector_b[1]
    cosine = dot / (length_a * length_b)

    #! 計算の誤差で 1.0000001 などになると acos がエラーになるので、-1〜1 に収める
    if cosine > 1:
        cosine = 1
    if cosine < -1:
        cosine = -1

    return math.degrees(math.acos(cosine))

#? 指している家電を選ぶ
#? hand_landmarks：model.model_process() の返り値
#? frame_shape：映像の大きさ（frame.shape）
#? centers：load_centers() の返り値
#? max_angle：これより角度が大きければ、どの家電も選ばない
#? min_finger_length_ratio：指のベクトルが画面の幅のこの割合より短ければ、向きが分からないとする
def compare_direction(hand_landmarks, frame_shape, centers, max_angle=20, min_finger_length_ratio=0.005):
    height = frame_shape[0]
    width = frame_shape[1]

    #? 返す辞書。最初は「手がない」にしておいて、分かったところから書き換える
    result = {
        "origin": None,           #? 人差し指の根元（ピクセル）。線のプレビューで使う
        "tip": None,              #? 人差し指の先（ピクセル）
        "gesture": "NO HAND",     #? ジェスチャーの名前
        "angles": {},             #? 家電ごとの角度 {"AIRCON": 35.2, ...}
        "best_target": None,      #? 角度が一番小さい家電（20度を超えていても入る）
        "best_angle": None,       #? そのときの角度
        "candidate": None,        #? 選ばれた家電（選べなかったら None）
        "reason": "NO_HAND",      #? 選べた／選べなかった理由
        "finger_length_px": None, #? 指のベクトルの長さ（ピクセル）
        "min_finger_length_px": width * min_finger_length_ratio
    }

    hands = hand_landmarks.get("hands")
    if not hands:
        return result

    landmarks = hands[0].get("landmarks", [])
    if len(landmarks) < 21:
        return result

    #? 5番：人差し指の根元、8番：人差し指の先
    #? ランドマークは 0〜1 の割合なので、幅・高さをかけてピクセルにする
    #! 割合のまま計算すると、横長の画面では横と縦の長さがずれて角度がおかしくなる
    origin = (landmarks[5]["x"] * width, landmarks[5]["y"] * height)
    tip = (landmarks[8]["x"] * width, landmarks[8]["y"] * height)

    result["origin"] = origin
    result["tip"] = tip
    result["gesture"] = gesture.run(hands)["name"]

    #? 指のベクトル（根元 → 先）
    finger_vector = (tip[0] - origin[0], tip[1] - origin[1])
    finger_length = math.hypot(finger_vector[0], finger_vector[1])
    result["finger_length_px"] = finger_length

    #? 家電ごとに角度を計算する
    if finger_length > 0:
        for device in centers:
            center = centers[device]
            center_x = center[0] * width
            center_y = center[1] * height

            #? 家電へのベクトル（根元 → 家電の中心）
            target_vector = (center_x - origin[0], center_y - origin[1])
            target_length = math.hypot(target_vector[0], target_vector[1])

            if target_length < 1:
                continue #! 根元と家電の中心がほぼ同じ場所だと向きが決まらないので飛ばす

            result["angles"][device] = _angle_between(finger_vector, target_vector)

    #? 角度が一番小さい家電を探す
    for device in result["angles"]:
        angle = result["angles"][device]
        if result["best_angle"] is None or angle < result["best_angle"]:
            result["best_target"] = device
            result["best_angle"] = angle

    #? 選べるかどうかを、上から順に調べる
    if result["gesture"] != "POINT":
        result["reason"] = "NOT_POINTING"     #? 指差しの形ではない
    elif finger_length < result["min_finger_length_px"]:
        result["reason"] = "FINGER_TOO_SHORT" #? 指が短すぎて向きが分からない（カメラに向けて指している など）
    elif not result["angles"]:
        result["reason"] = "NO_TARGETS"       #? 比べる家電がない
    elif result["best_angle"] > max_angle:
        result["reason"] = "OUT_OF_ANGLE"     #? 一番近い家電でも角度が大きすぎる
    else:
        result["candidate"] = result["best_target"]
        result["reason"] = "TARGET_READY"     #? 選べた

    return result
