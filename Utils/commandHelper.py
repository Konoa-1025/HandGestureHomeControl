#? Utils/commandHelper.py
#? Norifumi Konndo
#? 役割：webのログ画面で打ったコマンドを読み取り、mainが処理できる形(change)にする
#! ここでは読み取るだけ。実際に動かすのはmain(Managerに指示を出すのはmainだけ)
#! シェルのコマンド(ls など)は動かさない。パスワードなしで同じWi-Fiの人が誰でも打てるため

import Utils.configLoader as figload

#?コマンドと説明(help で表示する)
COMMANDS = {
    "help": "コマンドの一覧",
    "status": "今の状態(FPS・CPU・メモリ・手・ジェスチャー)",
    "cameras": "接続先の一覧",
    "flip <none|horizontal|vertical|both>": "反転を変えて保存",
    "logs clear": "いま以外のログファイルを削除",
    "restart": "再起動",
    "stop": "停止",
}

#?引数なしで打つコマンド
NO_ARG_COMMANDS = ("help", "status", "cameras", "restart", "stop")


def parse(text):
    #?返り値：(change, None) か、だめなら (None, 理由)
    words = text.strip().split() #?"flip  vertical" → ["flip", "vertical"]
    if not words:
        return None, "コマンドが空です"

    name = words[0].lower()
    args = words[1:]

    if name in NO_ARG_COMMANDS and not args:
        return {"type": name}, None

    if name == "flip" and len(args) == 1:
        if args[0] not in figload.FLIP_TYPES:
            return None, f"反転は {' / '.join(figload.FLIP_TYPES)} のどれかです"
        return {"type": "flip", "value": args[0]}, None

    if name == "logs" and args == ["clear"]:
        return {"type": "delete_log", "name": "all"}, None #?ボタンの「すべて削除」と同じ形にする

    return None, f"知らないコマンドです: {text}（help で一覧）"


def help_lines():
    return [f"{command} : {text}" for command, text in COMMANDS.items()]
