#? Managers/experimentManager.py
#? Norifumi Konndo
#? 役割：課題研究の実験。お題を出して、結果を数えて、CSVに保存する
#! ここでは数えるだけ。ほかのManagerは呼ばない(コンボの一覧などは main から受け取る)

import csv
import random
import time
from pathlib import Path

import Utils.logger as p

#?結果のCSVの置き場所
EXPERIMENT_DIR = Path(__file__).resolve().parent.parent / "Data" / "experiments"

#?実験の種類
EXPERIMENT_TYPES = ("gesture", "pointing", "combo")

#?お題にするジェスチャー(gestureRecognizerが出す名前)
GESTURES = ["OPEN_HAND", "FIST", "POINT", "PEACE"]

#?お題にする方向と、その真ん中の角度(右が0度、反時計回りが+)
DIRECTION_CENTERS = {
    "RIGHT": 0,
    "UP_RIGHT": 45,
    "UP": 90,
    "UP_LEFT": 135,
    "LEFT": 180,
    "DOWN_LEFT": 225,
    "DOWN": 270,
    "DOWN_RIGHT": 315,
}

#?CSVの列
CSV_COLUMNS = ["no", "time", "type", "target", "result", "correct", "reaction_seconds",
               "angle", "angle_error", "appliance", "send_success", "send_seconds"]

#?手が映ってから、この秒数たっても確定しなければ「時間切れ」にする
TRIAL_TIMEOUT_SECONDS = 10.0

running = False
experiment_type = None
targets = []        #?お題の並び(シャッフル済み)
trial_index = 0     #?今、何番目のお題か(0から)
phase = None        #?WAIT_NO_HAND(手を下ろして) / READY(お題を待っている) / MEASURING(測っている)
measure_started_at = None #?反応時間を測り始めた時刻
combo_appliance = None #?コンボの実験で、指差しで選ばれた家電
results = []        #?1回ごとの結果
csv_path = None


def Initialization(settings):

    p.info("experimentManagerを初期化中")

    try:
        EXPERIMENT_DIR.mkdir(parents=True, exist_ok=True)
    except OSError as error:
        p.error(f"実験のフォルダを作れませんでした: {error}")
        return False

    p.success("experimentManagerの初期化完了")

    return True


def is_running():
    return running


def get_type():
    return experiment_type


def make_targets(new_type, count, combo_list):
    #?お題を、1つにつき count 回ずつ並べて、シャッフルする
    #?順番をバラバラにするのは、同じ手が続いて「慣れ」で正解しやすくなるのを防ぐため
    if new_type == "gesture":
        base = list(GESTURES)
    elif new_type == "pointing":
        base = list(DIRECTION_CENTERS.keys())
    else:
        base = combo_list

    new_targets = []
    for target in base:
        for _ in range(count):
            new_targets.append(target)

    random.shuffle(new_targets)
    return new_targets


def start(new_type, count, combo_list):
    #?mainから呼ばれる。combo_listはcomboManager.get_combo_list()の結果
    global running, experiment_type, targets, trial_index, phase, measure_started_at, results, csv_path

    if new_type not in EXPERIMENT_TYPES:
        p.error(f"知らない実験です: {new_type}")
        return False

    new_targets = make_targets(new_type, count, combo_list)
    if not new_targets:
        p.error("お題がありません")
        return False

    #?CSVを作って、1行目(列の名前)を書く。ファイル名は「日時_種類.csv」
    new_path = EXPERIMENT_DIR / (time.strftime("%Y%m%d_%H%M%S") + "_" + new_type + ".csv")
    try:
        with open(new_path, "w", encoding="utf-8-sig", newline="") as file: #?utf-8-sig：Excelで開いても文字化けしない
            csv.writer(file).writerow(CSV_COLUMNS)
    except OSError as error:
        p.error(f"実験のCSVを作れませんでした: {error}")
        return False

    running = True
    experiment_type = new_type
    targets = new_targets
    trial_index = 0
    results = []
    csv_path = new_path
    start_trial()

    p.success(f"実験を開始しました: {new_type} ({len(targets)}回) → {csv_path.name}")
    return True


def stop():
    #?mainから呼ばれる。途中でやめる(ここまでの結果はCSVに残っている)
    global running, phase

    if not running:
        return

    running = False
    phase = None
    p.warning(f"実験を中止しました ({len(results)}/{len(targets)}回)")


def start_trial():
    #?次のお題を始める
    global phase, measure_started_at

    measure_started_at = None

    if experiment_type == "combo":
        phase = "READY" #?コンボは指差しから始まるので、手を下ろさなくてよい
    else:
        phase = "WAIT_NO_HAND" #!前のお題の手のままだと、すぐ確定してしまうので、一度手を下ろしてもらう


def get_target_text(target):
    #?CSVに書くお題の文字
    if experiment_type == "combo":
        return target["appliance"] + " " + ">".join(target["gestures"])
    return target


def angle_difference(angle, direction):
    #?お題の方向の真ん中から、何度ずれているか(-180〜180)
    difference = angle - DIRECTION_CENTERS[direction]
    #?例：350度と0度は、10度しか違わない(-10にする)
    while difference > 180:
        difference -= 360
    while difference <= -180:
        difference += 360
    return round(difference, 1)


def add_result(result, correct, angle=None, appliance=None, send_success=None, send_seconds=None):
    #?1回分の結果を記録して、CSVに1行書き、次のお題へ進む
    global trial_index, running, phase

    now = time.monotonic()
    target = targets[trial_index]

    if measure_started_at is None:
        reaction_seconds = None
    else:
        reaction_seconds = round(now - measure_started_at, 2)

    angle_error = None
    if experiment_type == "pointing" and angle is not None:
        angle_error = angle_difference(angle, target)

    record = {
        "no": trial_index + 1,
        "time": time.strftime("%H:%M:%S"),
        "type": experiment_type,
        "target": get_target_text(target),
        "result": result,
        "correct": correct,
        "reaction_seconds": reaction_seconds,
        "angle": angle,
        "angle_error": angle_error,
        "appliance": appliance,
        "send_success": send_success,
        "send_seconds": send_seconds,
    }
    results.append(record)

    #!1回ごとにすぐ書く(途中で止まっても、そこまでの結果が残るように)
    try:
        with open(csv_path, "a", encoding="utf-8-sig", newline="") as file:
            csv.DictWriter(file, fieldnames=CSV_COLUMNS).writerow(record)
    except OSError as error:
        p.error(f"実験のCSVに書けませんでした: {error}")

    mark = "○" if correct else "×"
    p.info(f"実験 {record['no']}/{len(targets)} {mark} お題:{record['target']} 結果:{result} 反応:{reaction_seconds}秒")

    trial_index += 1
    if trial_index >= len(targets):
        running = False
        phase = None
        p.success(f"実験が終わりました → {csv_path.name}")
        return record

    start_trial()
    return record


# ---------- ジェスチャー・指差しの実験 ----------

def no_hand():
    #?mainから呼ばれる。手が映っていないとき
    global phase, measure_started_at

    if not running or experiment_type == "combo":
        return

    #?手を下ろしたので、お題を出す
    if phase == "WAIT_NO_HAND":
        phase = "READY"

    #?測っている途中で手が消えたら、測り直す
    elif phase == "MEASURING":
        phase = "READY"
        measure_started_at = None


def hand_process(gesture):
    #?mainから呼ばれる。手が映っているとき(gestureはrecognitionManager.gesture_processの結果)
    #?返り値：1回分の結果(まだ決まっていなければNone)
    global phase, measure_started_at

    if not running or experiment_type == "combo":
        return None

    if phase == "WAIT_NO_HAND":
        return None

    now = time.monotonic()

    #?手が映った瞬間から、反応時間を測り始める
    if phase == "READY":
        phase = "MEASURING"
        measure_started_at = now
        return None

    #?ここからは MEASURING
    if now - measure_started_at >= TRIAL_TIMEOUT_SECONDS:
        return add_result("TIMEOUT", False)

    confirmed_gesture = gesture["confirmed_gesture"]
    if confirmed_gesture is None:
        return None #?まだ確定していない

    target = targets[trial_index]

    if experiment_type == "gesture":
        #?最初に確定したジェスチャーを答えにする(UNKNOWNも答えとして数える)
        return add_result(confirmed_gesture, confirmed_gesture == target)

    #?指差しの実験：POINTで方向が確定するまで待つ
    if confirmed_gesture != "POINT" or gesture["confirmed_direction"] is None:
        return None

    direction = gesture["confirmed_direction"]
    return add_result(direction, direction == target, angle=gesture["angle"])


# ---------- コンボの実験 ----------

def combo_started(appliance):
    #?mainから呼ばれる。指差しで家電を選んで、コンボが始まったとき(applianceはappliancesManagerの家電)
    global phase, measure_started_at, combo_appliance

    if not running or experiment_type != "combo":
        return

    phase = "MEASURING"
    measure_started_at = time.monotonic()
    combo_appliance = appliance["device"] #?失敗・キャンセルのときも、どの家電を選んでいたかCSVに残すため


def combo_finished(combo_status, action_name=None, appliance=None, send_success=None, send_seconds=None):
    #?mainから呼ばれる。コンボが COMPLETED / FAILED / CANCELED になったとき
    if not running or experiment_type != "combo" or phase != "MEASURING":
        return None

    target = targets[trial_index]

    if appliance is None:
        appliance = combo_appliance

    if combo_status == "COMPLETED":
        result = action_name
        correct = (action_name == target["action"] and appliance == target["appliance"])
    else:
        result = combo_status
        correct = False

    return add_result(result, correct, appliance=appliance, send_success=send_success, send_seconds=send_seconds)


# ---------- webに見せるもの ----------

def make_summary():
    #?お題ごとに「回数・正解・平均反応時間・平均角度のずれ」をまとめる
    summary = {}

    for record in results:
        target = record["target"]
        if target not in summary:
            summary[target] = {"target": target, "count": 0, "correct": 0,
                               "reaction_total": 0.0, "reaction_count": 0,
                               "angle_error_total": 0.0, "angle_error_count": 0}
        row = summary[target]

        row["count"] += 1
        if record["correct"]:
            row["correct"] += 1
        if record["reaction_seconds"] is not None and record["result"] != "TIMEOUT":
            row["reaction_total"] += record["reaction_seconds"]
            row["reaction_count"] += 1
        if record["angle_error"] is not None:
            row["angle_error_total"] += abs(record["angle_error"]) #?ずれの大きさなので、+-は気にしない
            row["angle_error_count"] += 1

    summary_list = []
    for row in summary.values():
        summary_list.append({
            "target": row["target"],
            "count": row["count"],
            "correct": row["correct"],
            "rate": round(row["correct"] / row["count"] * 100, 1),
            "reaction": round(row["reaction_total"] / row["reaction_count"], 2) if row["reaction_count"] > 0 else None,
            "angle_error": round(row["angle_error_total"] / row["angle_error_count"], 1) if row["angle_error_count"] > 0 else None,
        })

    return summary_list


def get_info():
    #?mainから呼ばれる。webの「課題研究」タブに見せるもの
    current_target = None
    if running:
        current_target = targets[trial_index]

    return {
        "running": running,
        "type": experiment_type,
        "phase": phase,
        "target": current_target,
        "index": trial_index,
        "total": len(targets),
        "last": results[-1] if results else None,
        "summary": make_summary(),
        "file": csv_path.name if csv_path is not None else None,
    }
