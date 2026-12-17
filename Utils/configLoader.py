
#? Utils/configLoader.py
#? Norifumi Konndo
#? 役割：設定ファイルの読み込み・保存
import copy
import json
import os
from pathlib import Path

_BASE_DIR = Path(__file__).resolve().parent.parent
_CONFIG_DIR = _BASE_DIR / "Data" / "config"
_SETUP_CONFIG_PATH = _CONFIG_DIR / "setup_config.json" #?開発者用（プログラムの動きに関わる設定）
_USER_CONFIG_PATH = _CONFIG_DIR / "user_config.json"   #?ユーザー用（接続先・反転・効果音）
_ECHONET_DIR = _BASE_DIR / "Data" / "echonet"

FLIP_TYPES = ["none", "horizontal", "vertical", "both"]
SOUND_TYPES = ["magic", "normal", "silent"] #!Feedback/sound.py の supported_sound_types と合わせる
MOVIE_SUFFIXES = [".mp4", ".mov", ".avi", ".m4v"] #?録画映像として一覧に出すファイル

#?「表示」(webのカメラタブ)。user_config の "view" に保存する
#?pointing："off"(8方向・線なし) / "eight_directions"(8方向＋線を見る) / "angle"(角度で選ぶ)
POINTING_MODES = ["off", "eight_directions", "angle"]
DEFAULT_VIEW = {"pointing": "off", "draw_pointing": True, "window": False, "crop": True} #?user_config に "view" がないとき


def read_json(path):
    if not path.exists():
        raise FileNotFoundError(
            f"設定ファイルが見つかりません: {path}"
        )

    with open(path, "r", encoding="utf-8") as _file:
        return json.load(_file)


def load_setting_config():
    config = read_json(_SETUP_CONFIG_PATH)
    user_config = read_json(_USER_CONFIG_PATH)

    #!ユーザー設定を、今までと同じ場所に入れる（Managersは今まで通り読める）
    config["camera"]["sources"] = user_config["camera"]["sources"]
    config["camera"]["flip"] = user_config["camera"]["flip"]
    config["echonet"]["device_map_csv"] = user_config["echonet"]["device_map_csv"]
    config["feedback"]["sound"]["type"] = user_config["sound"]["type"]

    #?表示(webで変えられる)。pointing の3択を、今までの enabled と method の2つに分けて入れる
    view = get_view(user_config)
    if view["pointing"] == "off":
        config["pointing"]["enabled"] = False
        config["pointing"]["method"] = "eight_directions"
    else:
        config["pointing"]["enabled"] = True
        config["pointing"]["method"] = view["pointing"]
    config["preview"]["draw_pointing"] = view["draw_pointing"]
    config["preview"]["window"]["enabled"] = view["window"]
    if "crop" in config:
        config["crop"]["enabled"] = view["crop"]
    else:
        #!古い setup_config(Jetson)には "crop" がない。cropManager はしきい値を初めの値にして、オン / オフだけここから使う
        config["crop"] = {"enabled": view["crop"]}

    return config


def get_view(user_config):
    #?user_config の "view" を読む。ない項目・おかしい値は DEFAULT_VIEW にする(Jetson の古い user_config でも動くように)
    view = dict(DEFAULT_VIEW)

    if "view" in user_config:
        saved = user_config["view"]
        if saved.get("pointing") in POINTING_MODES:
            view["pointing"] = saved["pointing"]
        if isinstance(saved.get("draw_pointing"), bool):
            view["draw_pointing"] = saved["draw_pointing"]
        if isinstance(saved.get("window"), bool):
            view["window"] = saved["window"]
        if isinstance(saved.get("crop"), bool):
            view["crop"] = saved["crop"]

    return view


def save_view(view):
    #?webで変えた表示を user_config に保存する(次に起動したときも同じになるように)
    user_config = load_user_config()
    user_config["view"] = view
    save_user_config(user_config)

#?---------- ユーザー設定の変更（web から） ----------

def load_user_config():
    return read_json(_USER_CONFIG_PATH)


def save_user_config(user_config):
    #!いったん .tmp に書き終えてから入れ替える（書いている途中で落ちても、元のファイルが壊れない）
    tmp_path = _USER_CONFIG_PATH.with_name(_USER_CONFIG_PATH.name + ".tmp")
    with open(tmp_path, "w", encoding="utf-8") as _file:
        json.dump(user_config, _file, ensure_ascii=False, indent=4)
    os.replace(tmp_path, _USER_CONFIG_PATH)


def list_echonet_maps():
    #?Data/echonet/〇〇/echonetMap.csv の一覧（＝選べる家）
    paths = _ECHONET_DIR.glob("*/echonetMap.csv")
    return sorted(path.relative_to(_BASE_DIR).as_posix() for path in paths)


def hide_passwords(user_config):
    #!webに出すときはパスワードを空にする（元の辞書は変えない）
    safe_config = copy.deepcopy(user_config)
    for source in safe_config["camera"]["sources"]:
        connection = source.get("connection", {})
        if "password" in connection:
            connection["password"] = ""
    return safe_config


#?---------- 録画映像(webから選んで流す) ----------

def get_movie_folder(user_config):
    #?user_config の movie.folder(なければNone)。~ はホームのフォルダにする
    if "movie" not in user_config:
        return None
    folder = user_config["movie"].get("folder")
    if not folder:
        return None
    return Path(folder).expanduser()


def list_movies(user_config):
    #?録画映像のフォルダの中の動画の名前の一覧(名前の順)
    folder = get_movie_folder(user_config)
    if folder is None or not folder.is_dir():
        return []

    names = []
    for path in folder.iterdir():
        if path.is_file() and path.suffix.lower() in MOVIE_SUFFIXES:
            names.append(path.name)
    names.sort()
    return names


def get_movie_path(name):
    #?webから来た名前を、動画のファイルの場所にする。一覧にない名前ならNone
    #!一覧にあるものだけ開く(webから "../" などで好きな場所のファイルを開けないように)
    user_config = load_user_config()
    if name not in list_movies(user_config):
        return None
    return str(get_movie_folder(user_config) / name)


def make_settings_view(user_config):
    #?webの設定画面に渡すもの：今の設定（パスワードなし）と選択肢
    return {
        "user_config": hide_passwords(user_config),
        "options": {
            "flip": FLIP_TYPES,
            "sound": SOUND_TYPES,
            "echonet": list_echonet_maps(),
            "movies": list_movies(user_config), #?録画映像の一覧
            "pointing_modes": POINTING_MODES,    #?表示の「指差し」の選択肢
        },
    }


def merge_user_config(old_config, new_config):
    #?webから来た設定を確かめて、新しい user_config を作る
    #?返り値：(新しい設定, None) か、だめなら (None, 理由)
    try:
        flip = new_config["camera"]["flip"]
        new_sources = new_config["camera"]["sources"]
        device_map_csv = new_config["echonet"]["device_map_csv"]
        sound_type = new_config["sound"]["type"]
    except (KeyError, TypeError):
        return None, "設定の形が正しくありません"

    if flip not in FLIP_TYPES:
        return None, f"反転の設定が正しくありません: {flip}"
    if sound_type not in SOUND_TYPES:
        return None, f"効果音の種類が正しくありません: {sound_type}"
    if device_map_csv != old_config["echonet"]["device_map_csv"] and device_map_csv not in list_echonet_maps():
        return None, f"ECHONETの家が見つかりません: {device_map_csv}"

    merged = copy.deepcopy(old_config)
    old_sources = merged["camera"]["sources"]
    if not isinstance(new_sources, list) or len(new_sources) != len(old_sources):
        return None, "接続先の数が変わっています"

    merged["camera"]["flip"] = flip
    merged["echonet"]["device_map_csv"] = device_map_csv
    merged["sound"]["type"] = sound_type

    #?接続先は「何番目か」で対応させる。id・type は変えない
    for old_source, new_source in zip(old_sources, new_sources):
        if not isinstance(new_source, dict):
            return None, "接続先の形が正しくありません"

        old_source["enabled"] = bool(new_source.get("enabled", old_source.get("enabled", False)))
        old_source["display_name"] = str(new_source.get("display_name", old_source.get("display_name", "")))

        old_connection = old_source.get("connection", {})
        new_connection = new_source.get("connection") or {}

        #!もとからある項目だけ変えられる（知らない項目は増やさない）
        for key in old_connection:
            if key not in new_connection:
                continue
            value = new_connection[key]

            if key == "password" and value == "":
                continue #?空のときは「変えない」

            if key == "device_id":
                try:
                    value = int(value)
                except (TypeError, ValueError):
                    return None, f"device_idは数字にしてください: {value}"
            else:
                value = str(value)

            old_connection[key] = value

    return merged, None
