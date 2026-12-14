# HGHC（HandGestureHomeControl）作業メモ

高校の課題研究。ハンドジェスチャーで家電（ECHONET Lite）を操作するシステム。
- 動作環境：Mac（Python 3.11 / MediaPipe）、Jetson Xavier NX（Python 3.8 / PipeTRT・TensorRT）
- 目標：Python 3.8 で動くこと
- 手の認識ライブラリ：https://github.com/Konoa-1025/PipeTRT

## 作業ルール（必ず守る）
- 何かを作る・変える・実行する前に、内容を説明して本人の go をもらう
- **コミットと push は本人がやる**（気が向いたときに）。Claude はしない
- 本人が理解できることが最優先。コードは「どのファイルのどこに何を書くか」を示して、本人が手で入れる。本人が「直して」「変えていいよ」と言ったときだけ Claude が直接編集する
- コメントは既存の `#?`（説明）/ `#!`（注意）スタイルに合わせる。ファイルの先頭は `#? パス` `#? Norifumi Konndo` `#? 役割：…`
- 変数名は本人が分かりやすい名前に変えることがある（例：`FLIP_CODE`）。本人の命名に合わせる
- 説明には仕組み（なぜそう書くか）も添える。新しい概念は、コードを出す前に短く説明する
- パスワードなどの秘密を表示しない（`Data/config/user_config.json` にカメラのパスワードがある。中身を出すときは値を伏せる）
- システムの python3 には OpenCV がない。動かして確かめるときは `.venv/bin/python` を使う

## 設計の決まり
- **main.py が司令塔**。main → Manager → 下の層 の順に指示を出し、結果は main に返る（上から下に流れる）
- 1つの役割に1つの Manager（`Managers/〇〇Manager.py`）。Manager は `Initialization(settings)` で初期化し、`Core/initializer.py` から呼ぶ
- 下の層（Network/ など）は、ほかの Manager を直接呼ばない

## 設定ファイル（Data/config/）
| ファイル | 中身 | git |
|---|---|---|
| `setup_config.json` | 開発者用。しきい値・モデル・解像度・コンボの時間・web・preview など、プログラムの動きに関わるもの | 管理外 |
| `user_config.json` | ユーザー用。`camera.flip`・`camera.sources`（接続先）・`echonet.device_map_csv`（どの家か）・`sound.type` | 管理外 |
| `ex_setup_config.json` / `ex_user_config.json` | 見本 | 管理する |

- `Utils/configLoader.load_setting_config()` が2つを読み、**今までと同じ形の1つの辞書**にまとめて返す（Manager 側は `settings["camera"]["sources"]` などのまま）。まとめ方は1項目ずつ明示的に書いている
- ポートはユーザー設定に入れない（触ると怖いので）
- `flip`：`none` / `horizontal`（左右）/ `vertical`（上下）/ `both`。全カメラ共通。反転は `cameraManager.read_frame` の1か所だけでかける

## Web（HTTP）でのプレビューと状態表示
cv2 のウィンドウは廃止し、ブラウザ（スマホ）で見る方式にした。同じ Wi-Fi の人なら誰でも見られる・設定できる（パスワードなし）。

```
main.py
 ├→ cameraManager    映像を返す（反転はここ）← main が set_flip() で指示
 ├→ previewManager   make_jpeg(frame)：縮小して JPEG を返す（stream_fps に達していなければ None）。文字は描かない
 ├→ webManager       main とサーバースレッドの窓口。ロックはここだけ
 │    publish_status(status) / publish_frame(jpeg) / get_status() / get_frame() / close()
 │    └→ Network/webServer.py   http.server（ThreadingHTTPServer）。別スレッド。webManager の関数を引数で受け取る（循環 import を避ける）
 │         └→ Network/web/      index.html / style.css / app.js（0.5秒ごとに /api/status をポーリング）
 └→ Utils/configLoader
```
- URL：`/`（画面）、`/api/status`（JSON）、`/stream.mjpg`（MJPEG）。返すファイルは `FILES` に書いたものだけ
- main.py はループの**最初**で `web.publish_status(status)` を呼ぶ（ループ内に `continue` が多く、最後に置くと飛ばされるため）。ループ内ではローカルの `status` 辞書を書き換えるだけ
- 設定：`setup_config.json` の `"web": {"host": "0.0.0.0", "port": 8080}`、`"preview": {"width": 960, "stream_fps": 10, "jpeg_quality": 70}`
- 送る映像は `cased_frame`（Cascade 後、モデルが見ている映像）
- カメラがないと毎ループ `continue` するため FPS が異常に大きく出る（正常）

## 進み具合（ブランチ `web`）
- [x] Codex の変更を外して ed0c691 に戻す（`restore`、main にマージ済み）
- [x] ステップ1：config を setup_config / user_config に分割、`Data/config/` に移動
- [x] ステップ2：反転を Cascade から cameraManager に移動
- [x] ステップ3：webManager / webServer、`/` と `/api/status`（FPS・CPU・メモリ・手・ジェスチャー・方向）
- [x] ステップ4：`/stream.mjpg`、cv2 ウィンドウ廃止、previewManager を JPEG 作成だけに
- [x] ステップ5：設定の変更 `/api/settings`（変更は `{"type": settings / delete_log / restart}` で webManager に置き、main の `handle_web_changes()` が処理）
  - スマホ → webServer → webManager に「変更あり」を置く → main がループ最初に `web.get_changes()` で受け取り、`camera.set_flip()` と `configLoader.save_user_config()` を指示
  - 反転はすぐ反映。接続先・ECHONET の家・効果音は保存して再起動で反映
  - パスワードは画面に表示しない（変えるときだけ入力）
- [x] 再起動：「再起動が必要です」の表示＋再起動ボタン（`/api/restart`）。main が受け取り、止めてから `os.execv` で起動し直す
- [x] 停止・再起動ボタン（`/api/stop`・`/api/restart`、常に表示）。main の `handle_change()` が "stop" / "restart" を返してループを抜ける
- [x] ~~コマンド（ログタブで入力）~~ → 2026-12-14 に削除（使わなかったため）。設定の「保存」は「保存して再起動」に変更
- [x] ログ：`logger.py` が `Data/logs/起動日時.log` に保存（1行ごとに書き出し）＋直近200行を web に表示。`/api/logs`・`/api/logs/file?name=`・`POST /api/logs/delete`（記録中のファイルは消せない）
- [ ] 画面の項目を増やす：起動してからの時間、Cascade のモード、確定前のジェスチャー、指差しの角度と8方向の図、コンボ（家電・履歴・残り時間）、操作の記録（家電・アクション・成功/失敗・時刻、直近数件）
- [ ] Codex が入れたものの取捨選択（下の一覧）
  - [x] 2026-12-14：Python 3.8 対応（`__future__`・mediapipe の import の位置）、コンボの `next_input_at`。uv の Python 3.8.20 で全ファイルの文法と import を確認済み
- [x] 2026-12-14：既存の問題を修正（modelManager の PipeTRT import、initializer の二重初期化、cameraManager の webcam を OS で切り替え）
- [ ] 2026-12-14：課題研究タブ（実験）を作成、実機では未確認。`experimentManager` がお題を出して数え、`Data/experiments/日時_種類.csv` に1回ごとに保存。ジェスチャー／指差し（実験中は家電を動かさない）／コンボ（家電は動く）。反応時間は、ジェスチャーと指差しが「手が映ってから確定まで」、コンボが「家電を選んでから終わりまで」。web からは開始と中止だけ
- [ ] Jetson で確認（Python 3.8 + PipeTRT、スマホで見ながら）
- [ ] 実験とレポートの「結果」の章 → main にマージ

## Codex が入れていたもの（main の 0e918a7 までの履歴にある。必要なら1つずつ説明してから戻す）
- HTTP 化で不要：プレビュー UI、headless、flip の変更
- 戻した（2026-12-14、本人の書き方で書き直し）：
  - Python 3.8 対応：`EchonetLite/` の3ファイルに `from __future__ import annotations`（`list[int]|str` の型ヒント対策）
  - mediapipe の import を `Initialization()` の中に移す（Jetson で mediapipe なしでも起動できるように）
  - コンボの `next_input_at` を、手を受け付けたときだけ更新する（`timestamp` 引数と `expire()` は入れていない）
- Jetson で決める：
  - PipeTRT に渡す画像の RGB→BGR 変換（`Models/pipetrt/highmodel.py`）：PipeTRT の `detect()` が BGR を受け取るかを本人に確認
  - TensorRT 8.5 と NumPy 1.24 の `np.bool` 対策：Jetson の NumPy が 1.24 以上なら必要
- これから決める：
  - EchonetLite の `close()`（受信スレッドを止める終了処理）
  - ポインティングモード（指差し先で家電を選ぶ）、畳の位置で家電を切り替える仕組み、録画映像のループ再生、experiments/

## 気づいている既存の問題（未対応）
- cv2 と pygame がそれぞれ SDL2 を持っていて、起動時に `Class SDL... is implemented in both` の警告が大量に出る（今のところ害はない）
- cameraManager の webcam（OS で開き方を切り替え）は、実物のカメラではまだ試していない
- setup_config の `network`・`system`・`data`・`max_active_cameras`・`memory_percent`・`motion.timeout_seconds`・`home_appliances.files.actions/combos` はどこからも読まれていない（将来用として残している）

## 未確定
- レポートの締め切り（12月末の予定か確認中）
- main にマージする条件（Jetson で動くまで待つか）
