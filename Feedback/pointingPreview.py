#? Feedback/pointingPreview.py
#? Norifumi Konndo
#? 役割：指差しの線（指の矢印・家電の中心の点・角度）と、PCの窓の文字（左下）を描く
#?       描くだけ。Managerは呼ばない（必要なものは引数で受け取る）
#!cv2.putText は日本語が書けないので、文字は英語だけ
#!映像は RGB（Cascade の出力）。色も (R, G, B) の順で書く

import cv2
import numpy as np

#? 色 (R, G, B)
COLOR_CANDIDATE = (120, 220, 120) #?緑：選ばれた家電
COLOR_NEAREST = (240, 200, 80)    #?黄：一番近いけど max_angle を超えている家電
COLOR_OTHER = (100, 200, 240)     #?水色：それ以外の家電
COLOR_FINGER = (255, 120, 200)    #?ピンク：指の矢印
COLOR_TEXT = (240, 240, 240)      #?白：文字
COLOR_CROP = (255, 160, 0)        #?橙：手の切り出しの四角

FONT = cv2.FONT_HERSHEY_SIMPLEX
LINE_HEIGHT = 22                  #?文字の1行の高さ

WINDOW_WIDTH = 960                #?PCの窓の映像の横幅（縦は比率を保つ）
TOOL_MARGIN = 150                 #?登録ツールだけ、映像の周りに付ける余白（画面の外の家電をクリックするため）


#?---------- 小さな道具 ----------

def draw_text(image, text, x, y, scale=0.5, color=COLOR_TEXT):
    #?黒い縁取りを付けて文字を書く（明るい映像の上でも読めるように）
    #?黒い文字を上下左右に1ピクセルずつずらして4回書いてから、真ん中に色の文字を書く
    #!太い文字で縁取りすると、太さのぶん文字の幅が広がって右にはみ出るので、同じ太さで書く
    text = str(text)
    for dx, dy in ((-1, 0), (1, 0), (0, -1), (0, 1)):
        cv2.putText(image, text, (x + dx, y + dy), FONT, scale, (0, 0, 0), 1, cv2.LINE_AA)
    cv2.putText(image, text, (x, y), FONT, scale, color, 1, cv2.LINE_AA)


def draw_lines(image, lines, x, y):
    #?文字を何行か、上から順に書く（lines は文字のリスト）
    for line in lines:
        draw_text(image, line, x, y)
        y = y + LINE_HEIGHT


def to_int_point(x, y):
    #?cv2 の点は整数にしないといけない
    return (int(round(x)), int(round(y)))


def keep_inside(value, minimum, maximum):
    #?value を minimum〜maximum の中に収める
    if value < minimum:
        return minimum
    if value > maximum:
        return maximum
    return value


#?---------- 指差しの線 ----------

def draw_pointing(image, centers, result, source_shape, area_x, area_y, area_width, area_height):
    #?指差しの線を描く
    #?image：描く先
    #?area_x, area_y, area_width, area_height：image の中で、映像が置いてある場所と大きさ
    #?   （ふつうは 0, 0, 映像の幅, 映像の高さ。登録ツールだけ余白のぶんずれる）
    #?source_shape：result の origin / tip（ピクセル）が、どの大きさの映像で計算されたか
    #!result の origin / tip は元の映像のピクセルなので、いったん 0〜1 の割合に戻してから描く
    if result is None:
        return image

    image_height = image.shape[0]
    image_width = image.shape[1]
    source_height = source_shape[0]
    source_width = source_shape[1]

    origin = None
    if result["origin"] is not None:
        origin_x = area_x + result["origin"][0] / source_width * area_width
        origin_y = area_y + result["origin"][1] / source_height * area_height
        origin = to_int_point(origin_x, origin_y)

    #? ① 家電の中心の点と、根元からの線
    for device in centers:
        center = centers[device]
        center_x = area_x + center[0] * area_width
        center_y = area_y + center[1] * area_height

        #?描く先の外にある点は、端に寄せる（ラベルに ^ などを付けて「外にある」と分かるように）
        outside_mark = ""
        if center_y < 0:
            outside_mark = "^"
        elif center_y > image_height:
            outside_mark = "v"
        elif center_x < 0:
            outside_mark = "<"
        elif center_x > image_width:
            outside_mark = ">"
        center_point = to_int_point(keep_inside(center_x, 4, image_width - 4), keep_inside(center_y, 4, image_height - 4))

        if device == result["candidate"]:
            color = COLOR_CANDIDATE
        elif device == result["best_target"]:
            color = COLOR_NEAREST
        else:
            color = COLOR_OTHER

        if origin is not None:
            #!線は本当の位置（画面の外でも）に向かって引く。外に出た分は cv2 が切ってくれる
            cv2.line(image, origin, to_int_point(center_x, center_y), color, 1, cv2.LINE_AA)

        cv2.drawMarker(image, center_point, color, cv2.MARKER_CROSS, 18, 2, cv2.LINE_AA)

        label = outside_mark + device
        if device in result["angles"]:
            label = label + " " + str(round(result["angles"][device], 1)) + "deg"

        #?ラベルが画面からはみ出ないように位置を決める
        label_x = keep_inside(center_point[0] + 10, 4, image_width - 150)
        label_y = keep_inside(center_point[1] + 5, 18, image_height - 6)
        draw_text(image, label, label_x, label_y, 0.5, color)

    #? ② 指の矢印（根元 → 先 の向きに長く伸ばす）
    if origin is not None and result["tip"] is not None:
        tip_x = area_x + result["tip"][0] / source_width * area_width
        tip_y = area_y + result["tip"][1] / source_height * area_height

        vector_x = tip_x - origin[0]
        vector_y = tip_y - origin[1]
        length = (vector_x ** 2 + vector_y ** 2) ** 0.5

        if length >= 1:
            #?長さ1の向きにしてから、画面の大きさぶん伸ばす
            arrow_length = image_width + image_height
            end_x = origin[0] + vector_x / length * arrow_length
            end_y = origin[1] + vector_y / length * arrow_length
            cv2.arrowedLine(image, origin, to_int_point(end_x, end_y), COLOR_FINGER, 2, cv2.LINE_AA, tipLength=0.02)

        cv2.circle(image, origin, 5, COLOR_TEXT, -1, cv2.LINE_AA)
        cv2.circle(image, to_int_point(tip_x, tip_y), 5, COLOR_FINGER, -1, cv2.LINE_AA)

    return image


def make_state_text(result, state):
    #?指差しの状態の1行。例："SELECTING 0.32/0.5s  BRAIND 4.7deg"
    text = state["state"]
    if state["state"] == "SELECTING":
        text = text + " " + str(round(state["hold_elapsed"], 2)) + "/" + str(state["hold_seconds"]) + "s"
    if result is not None and result["best_target"] is not None:
        text = text + "  " + result["best_target"] + " " + str(round(result["best_angle"], 1)) + "deg"
    return text


#?---------- 手の切り出しの四角 ----------

def draw_crop_box(image, crop_box):
    #?crop_box：cropManager.get_box() の返り値(画面の割合)。Noneなら描かない
    if crop_box is None:
        return image

    height = image.shape[0]
    width = image.shape[1]
    top_left = to_int_point(crop_box[0] * width, crop_box[1] * height)
    bottom_right = to_int_point(crop_box[2] * width, crop_box[3] * height)
    cv2.rectangle(image, top_left, bottom_right, COLOR_CROP, 1)
    return image


#?---------- スマホの映像 ----------

def draw_stream(image, pointing_view, source_shape):
    #?スマホに送る映像に描く：線 ＋ 左下に状態の1行
    #!左上は、画面の外の家電のラベルや、課題研究タブのお題と重なるので使わない
    draw_pointing(image, pointing_view["centers"], pointing_view["result"], source_shape,
                  0, 0, image.shape[1], image.shape[0])
    draw_text(image, make_state_text(pointing_view["result"], pointing_view["state"]), 8, image.shape[0] - 10)
    return image


#?---------- PCの窓 ----------

def make_window_image(frame, pointing_view, status):
    #?PCの窓に出す画像：カメラ映像 ＋ 線 ＋ 左下に文字
    height = frame.shape[0]
    width = frame.shape[1]
    image = cv2.resize(frame, (WINDOW_WIDTH, int(height * WINDOW_WIDTH / width)))

    draw_crop_box(image, status["crop_box"])

    if pointing_view is not None:
        draw_pointing(image, pointing_view["centers"], pointing_view["result"], frame.shape,
                      0, 0, image.shape[1], image.shape[0])

    #?文字は全部左下にまとめる
    #!上の方は、画面の外にある家電(LIGHT・AIRCONなど)のラベルが端に寄せて描かれるので使わない
    lines = []
    fps_line = str(status["fps"]) + " fps   CPU " + str(status["cpu"]) + "%   MEM " + str(status["memory"]) + "%"
    if status["idle"]:
        fps_line = fps_line + "   IDLE"
    lines.append(fps_line)
    if status["record"]["recording"]:
        lines.append("REC " + str(status["record"]["seconds"]) + "s")
    if status["experiment"]["running"]:
        lines.append("EXPERIMENT " + str(status["experiment"]["type"]))
    if status["movie"]["active"]:
        #!動画の名前は日本語のことが多く、cv2では書けないので、名前は出さない(webで見る)
        movie_line = "MOVIE " + str(status["movie"]["seconds"]) + "/" + str(status["movie"]["length"]) + "s"
        if status["movie"]["paused"]:
            movie_line = movie_line + " PAUSED"
        if status["movie"]["send"]:
            movie_line = movie_line + "  SEND TO APPLIANCES"
        lines.append(movie_line)
    lines.append("GESTURE " + str(status["gesture"]) + "  (raw " + str(status["raw_gesture"]) + ")")
    if pointing_view is not None:
        lines.append("POINT " + make_state_text(pointing_view["result"], pointing_view["state"]))
    if status["combo"]["active"]:
        lines.append("COMBO " + str(status["combo"]["appliance"]) + "  " + " > ".join(status["combo"]["history"]) + "  " + str(status["combo"]["remaining"]) + "s")
    if len(status["actions"]) > 0:
        last_action = status["actions"][0] #?0番目が一番新しい
        if last_action["success"] is None:
            result_text = "NOT SENT" #?録画映像なので送らなかった
        elif last_action["success"]:
            result_text = "OK"
        else:
            result_text = "NG"
        lines.append("LAST " + last_action["time"] + " " + str(last_action["action"]) + " " + result_text)

    #?下から積むので、行の数だけ上から始める
    start_y = image.shape[0] - 12 - (len(lines) - 1) * LINE_HEIGHT
    draw_lines(image, lines, 10, start_y)

    return image


#?---------- 家電の中心を登録するツール（pointing_preview.py） ----------

def make_tool_image(frame, centers, result, state, selected_device, unsaved):
    #?登録ツールの画像：映像の周りに暗い余白を付ける（カメラの外にある家電の中心もクリックできるように）
    height = frame.shape[0]
    width = frame.shape[1]
    video_height = int(height * WINDOW_WIDTH / width)

    image = np.zeros((video_height + TOOL_MARGIN * 2, WINDOW_WIDTH + TOOL_MARGIN * 2, 3), dtype=np.uint8)
    image[:] = (35, 35, 35)
    small_frame = cv2.resize(frame, (WINDOW_WIDTH, video_height))
    image[TOOL_MARGIN:TOOL_MARGIN + video_height, TOOL_MARGIN:TOOL_MARGIN + WINDOW_WIDTH] = small_frame

    draw_pointing(image, centers, result, frame.shape, TOOL_MARGIN, TOOL_MARGIN, WINDOW_WIDTH, video_height)

    top_lines = ["EDIT: " + str(selected_device)]
    if unsaved:
        top_lines[0] = top_lines[0] + "   * not saved (press s)"
    top_lines.append("click: set center   [ ]: change appliance   x: remove   s: save   space: pause   q: quit")
    draw_lines(image, top_lines, 10, 24)

    draw_text(image, "POINT " + make_state_text(result, state), 10, image.shape[0] - 12)
    return image


def tool_click_to_center(x, y, frame_shape):
    #?登録ツールでクリックした場所(窓のピクセル)を、0〜1 の割合(中心の点の書き方)にする
    height = frame_shape[0]
    width = frame_shape[1]
    video_height = int(height * WINDOW_WIDTH / width)

    center_x = (x - TOOL_MARGIN) / WINDOW_WIDTH
    center_y = (y - TOOL_MARGIN) / video_height
    return (center_x, center_y)
