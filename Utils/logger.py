
#? Utils/logger.py
#? Norifumi Konndo
#? 役割：ログ出力（画面・ファイル・web用の直近ログ）

from datetime import datetime
from pathlib import Path
import collections
import inspect
import os
import threading

_print_lock = threading.Lock() #!webServer(別スレッド)からも読むので、ログの中身はこのロックの中でさわる

_LOG_DIR = Path(__file__).resolve().parent.parent / "Data" / "logs" #?ログファイルの置き場所
_RECENT_MAX = 200 #?webに見せる直近ログの行数
_recent_logs = collections.deque(maxlen=_RECENT_MAX) #?古いものから自動で消える入れ物
_log_file = None      #?いま書き込んでいるファイル
_log_file_name = None #?そのファイル名（削除させないために覚えておく）

def now():
    return datetime.now().strftime("%H:%M:%S")


class Color:    #?カラーパレット
    RED = '\033[31m'
    GREEN = '\033[32m'
    YELLOW = '\033[33m'
    ORANGE = '\033[38;5;208m'
    CYAN = '\033[36m'

    BLACK = '\033[30m'
    WHITE = '\033[97m'

    BG_RED = '\033[48;5;106m'
    BG_GREEN = '\033[42m'
    BG_YELLOW = '\033[43m'
    BG_ORANGE = '\033[48;5;208m'
    BG_CYAN = '\033[46m'

    RESET = '\033[0m'


def _get_source():  #?ファイル名の取得
    frame = inspect.stack()[3]
    filename = os.path.basename(frame.filename)
    return os.path.splitext(filename)[0]


def _use_bg(source):    #?ソース別背景追加
    return source in [
        "standbyModel",
        "lowModel",
        "highModel",
        "highCascade",
        "lowCascade",
        "cameraManager",
        "cascadeManager",
        "modelManager",
        "systemManager"
    ]


def _display_name(source):  #?ソース名短縮
    names = {
        #main
        "main": "main",
        #sender
        "tcpSender": "tcp",
        "echonetSender": "echo",
        #model
        "standbyModel": "standby",
        "lowModel": "Model-low",
        "highModel": "Model-high",
        #cascade
        "lowCascade": "Cascade-low",
        "highCascade": "Cascade-high",
        "motionCascade": "Cascade-moti",
        #SystemManager
        "systemManager": "SysManager",
        #camera
        "cameraManager": "CamManager",
        #cascade
        "cascadeManager": "CasManager",
        #echonet
        "echonetManager": "EchoManager",
        #exiperiment
        "experimentManager": "ExpManager",
        #recognizer
        "recognitionManager": "RecogManager",
        "gestureRecognizer": "GestRecog",
        "personTracker": "PersonTracker",
        "pointingEstimator": "PointEstimator",
        "gestureStabilizer": "GestStabilizer",
        #feedback
        "feedbackManager": "FeedManager"
        #
    }

    return names.get(source, source)


def _label(level, source): #?ラベルの追加・配色
    use_bg = _use_bg(source)

    if level == "INFO":
        return f"{Color.BLACK}{Color.BG_CYAN}[ INFO  ]{Color.RESET}" if use_bg else f"{Color.CYAN}[ INFO  ]{Color.RESET}"

    if level == "DEBUG":
        return f"{Color.BLACK}{Color.BG_ORANGE}[DEBUG  ]{Color.RESET}" if use_bg else f"{Color.ORANGE}[DEBUG  ]{Color.RESET}"

    if level == "CHANGE":
        return f"{Color.BLACK}{Color.BG_ORANGE}[CHANGE ]{Color.RESET}" if use_bg else f"{Color.ORANGE}[CHANGE ]{Color.RESET}"

    if level == "SUCCESS":
        return f"{Color.BLACK}{Color.BG_GREEN}[SUCCESS]{Color.RESET}" if use_bg else f"{Color.GREEN}[SUCCESS]{Color.RESET}"

    if level == "WARNING":
        return f"{Color.BLACK}{Color.BG_YELLOW}[WARNING]{Color.RESET}" if use_bg else f"{Color.YELLOW}[WARNING]{Color.RESET}"

    if level == "ERROR":
        return f"{Color.WHITE}{Color.BG_RED}[ ERROR ]{Color.RESET}" if use_bg else f"{Color.RED}[ ERROR ]{Color.RESET}"

    return "[UNKNOWN]"


def _plain_label(level):
    return f"[{level:<7}]"


#def _send_tcp_log(message): #!自動tcpログ追加機能 <未完成>
    try:
        import senders.tcpSender as tcpSender
        tcpSender.send_log(message)
    except:
        pass


#def _send_tcp_research_log(message):#!自動tcpログ追加機能 <未完成>
    try:
        import senders.tcpSender as tcpSender
        tcpSender.send_research_log(message)
    except:
        pass


def _log(level, text, source=None, research=False):
    if source is None:
        source = _get_source()

    name = _display_name(source)

    console_message = (
        f"[{now()}] "
        f"{_label(level, source)} "
        f"[{name:<7}] "
        f"{text}"
    )

    tcp_message = (
        f"[{now()}] "
        f"{_plain_label(level)} "
        f"[{name:<7}] "
        f"{text}"
    )

    with _print_lock:
        print(console_message)
        _recent_logs.append(tcp_message) #?色なしの文字をwebとファイルに使う
        if _log_file is not None:
            _log_file.write(tcp_message + "\n")

    #! tcp通信関数
    #if research:
    #    _send_tcp_research_log(tcp_message)
    #else:
    #   _send_tcp_log(tcp_message)



def info(text, source=None):
    _log("INFO", text, source)


def debug(text, source=None):
    _log("DEBUG", text, source)


def change(text, source=None):
    _log("CHANGE", text, source)


def success(text, source=None):
    _log("SUCCESS", text, source)


def warning(text, source=None):
    _log("WARNING", text, source)


def error(text, source=None):
    _log("ERROR", text, source)


def research(text, source=None):
    _log("INFO", text, source, research=True)


def research_debug(text, source=None):
    _log("DEBUG", text, source, research=True)


def research_change(text, source=None):
    _log("CHANGE", text, source, research=True)


def research_success(text, source=None):
    _log("SUCCESS", text, source, research=True)


def research_warning(text, source=None):
    _log("WARNING", text, source, research=True)


def research_error(text, source=None):
    _log("ERROR", text, source, research=True)


def clear():
    os.system("cls" if os.name == "nt" else "clear")


#?---------- ログファイル ----------

def start_log_file():
    #?起動時に1回呼ぶ。起動した日時の名前でファイルを作る
    global _log_file, _log_file_name

    _LOG_DIR.mkdir(parents=True, exist_ok=True)
    name = datetime.now().strftime("%Y-%m-%d_%H-%M-%S") + ".log"

    #!buffering=1：1行ごとにファイルへ書き出す（途中で落ちてもそこまでのログが残る）
    new_file = open(_LOG_DIR / name, "a", encoding="utf-8", buffering=1)

    with _print_lock:
        _log_file = new_file
        _log_file_name = name


def close_log_file():
    #?停止時に呼ぶ
    global _log_file

    with _print_lock:
        if _log_file is not None:
            _log_file.close()
            _log_file = None


def get_recent_logs():
    #?webServer(別スレッド)から呼ばれる。直近のログを新しいリストにして返す
    with _print_lock:
        return list(_recent_logs)


def list_log_files():
    #?ログファイルの一覧（新しい順）
    if not _LOG_DIR.exists():
        return []

    files = []
    for path in sorted(_LOG_DIR.glob("*.log"), reverse=True):
        files.append({
            "name": path.name,
            "size": path.stat().st_size,
            "current": path.name == _log_file_name, #?いま書いているファイルか
        })
    return files


def _find_log_file(name):
    #!一覧にある名前だけを受け付ける（"../user_config.json" のような名前で、ほかのファイルを読まれたり消されたりしないように）
    for path in _LOG_DIR.glob("*.log"):
        if path.name == name:
            return path
    return None


def read_log_file(name):
    path = _find_log_file(name)
    if path is None:
        return None
    return path.read_text(encoding="utf-8", errors="replace")


def delete_log_file(name):
    #?name に "all" を渡すと、いま書いているもの以外をすべて消す
    if name == "all":
        targets = [path for path in _LOG_DIR.glob("*.log") if path.name != _log_file_name]
    else:
        path = _find_log_file(name)
        if path is None:
            warning(f"ログファイルが見つかりません: {name}")
            return False
        if path.name == _log_file_name:
            warning("いま書き込んでいるログファイルは削除できません")
            return False
        targets = [path]

    for path in targets:
        path.unlink()
    info(f"ログファイルを{len(targets)}件削除しました")
    return True