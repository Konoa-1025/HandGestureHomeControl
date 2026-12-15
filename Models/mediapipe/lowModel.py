
#? Models/cpu/lowModel.py
#? Norifumi Kondo

import Utils.logger as p


initialized = False
hands_model = None


def Initialization(settings):
    global initialized
    global hands_model

    p.info("lowModelを初期化中")

    try:
        #?mediapipe は使うときだけ読み込む(Jetson には mediapipe がないため、ファイルの先頭で読むと起動できない)
        import mediapipe as mp

        low_settings = settings["model"]["profiles"]["low"]

        max_hands = low_settings["max_hands"]
        detection_confidence = low_settings["detection_confidence"]
        tracking_confidence = low_settings["tracking_confidence"]

        hands_model = mp.solutions.hands.Hands( # type: ignore #!pylanceのエラーは無視
            static_image_mode=False,
            max_num_hands=max_hands,
            model_complexity=0,
            min_detection_confidence=detection_confidence,
            min_tracking_confidence=tracking_confidence
        )

        initialized = True

        p.success("lowModelの初期化完了")
        return True

    except KeyError as error:
        p.error(f"lowModelの設定が不足しています: {error}")
        return False

    except Exception as error:
        p.error(f"lowModelの初期化に失敗しました: {error}")
        return False


def run(frame):
    global hands_model

    if not initialized or hands_model is None:
        p.error("lowModelが初期化されていません")

        return {
            "is_hand": False,
            "hands": []
        }

    if frame is None:
        p.error("lowModelに空の画像が渡されました")

        return {
            "is_hand": False,
            "hands": []
        }

    try:
        result = hands_model.process(frame)

        hands = []

        if not result.multi_hand_landmarks:
            return {
                "is_hand": False,
                "hands": []
            }

        for hand_index, hand_landmarks in enumerate(
            result.multi_hand_landmarks
        ):
            landmarks = []

            for landmark_index, landmark in enumerate(
                hand_landmarks.landmark
            ):
                landmarks.append({
                    "id": landmark_index,
                    "x": landmark.x,
                    "y": landmark.y,
                    "z": landmark.z
                })

            handedness = None
            handedness_score = None

            if (
                result.multi_handedness
                and hand_index < len(result.multi_handedness)
            ):
                classification = (
                    result
                    .multi_handedness[hand_index]
                    .classification[0]
                )

                handedness = classification.label
                handedness_score = classification.score

            hands.append({
                "hand_index": hand_index,
                "handedness": handedness,
                "handedness_score": handedness_score,
                "landmarks": landmarks
            })

        return {
            "is_hand": len(hands) > 0,
            "hands": hands
        }

    except Exception as error:
        p.error(f"lowModelの推論中にエラーが発生しました: {error}")

        return {
            "is_hand": False,
            "hands": []
        }

def close():
    #?終わるときに呼ぶ。mediapipeのモデルを閉じる（pipetrt/highmodel.py の close() と同じ形）
    global hands_model
    global initialized

    if hands_model is not None:
        try:
            hands_model.close()

        except Exception as error:
            p.warning(
                f"MediaPipe lowModel の終了処理中にエラー: {error}"
            )

    hands_model = None
    initialized = False
