
#? Utils/configLoader.py
#? Norifumi Konndo
import json
from pathlib import Path

_BASE_DIR = Path(__file__).resolve().parent.parent
_CONFIG_DIR = _BASE_DIR / "Data" / "config"
_SETUP_CONFIG_PATH = _CONFIG_DIR / "setup_config.json" #?開発者用（プログラムの動きに関わる設定）
_USER_CONFIG_PATH = _CONFIG_DIR / "user_config.json"   #?ユーザー用（接続先・反転・効果音）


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

    return config