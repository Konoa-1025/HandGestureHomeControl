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
- [x] 2026-12-14：課題研究タブ（実験）を作成、Mac で確認済み。`experimentManager` がお題を出して数え、`Data/experiments/日時_種類.csv` に1回ごとに保存。ジェスチャー／指差し（実験中は家電を動かさない）／コンボ（家電は動く）。反応時間は、ジェスチャーと指差しが「手が映ってから確定まで」、コンボが「家電を選んでから終わりまで」。web からは開始と中止だけ
- [ ] 2026-12-14：課題研究タブに指示書・録画・状態の記録を追加（カメラなしで動作確認済み、実機では未確認）
  - 指示書：`Network/web/research.json`（4.1〜4.15 の全項目を A/B/C/D/済 に分け、手順・レポートに書くもの・ボタン）。チェックは `Data/experiments/checklist.json`
  - 録画：`recordManager`。`cased_frame` に手の21点と1行の文字を薄く（半透明）重ねて `Data/recordings/日時_項目番号.mp4`（10fps・横960。mp4 が作れなければ avi）。main がループの最初に `write_frame(status)`、Cascade の後に `set_frame`、モデルの後に `set_hands`。`Data/recordings/` は .gitignore に追加
  - 状態の記録：`experimentManager.start_status_log()`。1秒ごとに FPS・CPU・メモリ・Cascade・手・録画中か・backend・OS を `Data/experiments/日時_status.csv` へ
  - 2026-12-14 追加：指示書のボタンから始めると、ファイル名に項目番号が入る（`日時_4.6.2_gesture.csv`・`日時_4.12.1_status.csv`。上の「開始」からは今までどおり `日時_gesture.csv`）。お題の箱に項目名と絵文字（🖐️✊✌️☝️・矢印）。実験中は上の欄を本体の値に合わせ、映像の左上にお題を重ねる。映像の大きさ 大/中/小（localStorage）、課題研究タブでは映像を上に貼り付け（sticky）
  - コンボ実験のお題は、方向がある家電のコンボだけ（main の `make_experiment_combo_list()`。TEST を外すため）
- [ ] Jetson で確認（Python 3.8 + PipeTRT、スマホで見ながら）
  - [x] 2026-12-14：モニター購入。`requirements.txt`（Mac）/ `requirements_jetson.txt`（Jetson）を作成。Jetson は `python3 -m venv --system-site-packages .venv`（JetPack の cv2・numpy・tensorrt を使うため）。uv の 3.8.20 で入ることを確認
  - Jetson のバージョン（venv から見えたもの）：cv2 5.0.0・numpy 1.17.4・TensorRT 8.5.2.2。cv2 は JetPack 標準（4.5 系）ではないので、pip で入れたものの可能性あり（`cv2.__file__` で確認）
  - [x] 起動できた。`setup_config` の `model.backend` を `pipetrt` にして、mediapipe 6fps → PipeTRT 26fps。Web カメラ（ロジクール）は `user_config` の `connection` に width/height/fps を書かないと 1280×720・60fps（720p60 のままがおすすめ。PipeTRT に渡すときは縮めるので）
  - [x] BGR：PipeTRT の `detect()` は BGR を受け取り中で RGB に変える。Cascade が RGB にしているので二重に変わっていた → `Models/pipetrt/highmodel.py` の `detect()` の直前で RGB→BGR に戻した（2026-12-14、Jetson で精度は未確認）
  - CPU がボトルネック（電源 MODE_20W_6CORE・jetson_clocks 済み、全コア 85〜100%、GPU 0〜7%、HGHC が 260%）
  - [x] main.py に一時的に時間の計測（`lap()` / `report_timing()`）を入れて原因を調べ、2026-12-14 に消した。ログは `Data/logs/2026-12-14_19-*.log` に残っている（レポートの「改善」に使える）
  - 計測の結果①：Cascade が 15ms → `setup_config` の `cascade.resolution.high` が 2560×1440 でカメラ（1280×720）を**拡大**していた。high を 1280×720、low を 960×540 にして 5ms に
  - 計測の結果②：その後は1ループ 42ms で固定＝カメラ待ち。C922 の `exposure_auto_priority` が 1（暗いと露光優先で fps を下げる）で 23.8fps だった。0 にすると 59.5fps（v4l2-ctl で確認）。抜き差し・再起動で戻るので、`cameraManager.set_fps_priority()` が Linux のときだけ開くたびに `v4l2-ctl` でかける（要 `sudo apt install v4l-utils`）。fps 優先だと暗い部屋で画面が暗くなる（4.7 の明るさの実験に関係）
  - 結果：手なし 42ms（24fps）→ **21ms（約47fps）**、手あり 45ms（22fps）→ **30ms（約33fps）**。残りのカメラ 12〜15ms はほぼ次のフレーム待ち
  - BGR 修正後の精度：mediapipe よりは悪いが「まぁまぁ」（本人の感想、2026-12-14）
  - PipeTRT v0.1.2 は手を1つだけ検出、右手左手の判定なし、自動でトラッキング（4.7 の右手左手の実験に関係）
- [ ] 実験とレポートの「結果」の章 → main にマージ
  - 2026-12-14 決定：「結果」の小項目は全部はやらない。**A を先にやり、時間が余れば C**。B は動作確認（スクショ＋文章）、D は「今後の課題」に回す
    - A（測る）：4.6(2)(3)(4) ジェスチャー成功率・誤認識・未認識／4.8(2)(3)(4) 家電ごとの選択成功率・間違い・時間／4.9(1)〜(5) コンボの成立・キャンセル、(8) 日常動作での誤作動／4.10(5)(6) 実機の動作・成功率／4.11(13) Jetson での動作／4.12(1)(5) 全体の FPS・CPU・メモリ
    - B（動作確認だけ）：4.1 全部、4.2(1)、4.3(1)〜(4)、4.4(1)、4.5(1)〜(3)、4.6(1)、4.10(1)〜(3)、4.11(3)(14)(15)
    - C（条件を変えて A を繰り返す、2〜3個）：4.7 から距離・明るさ・右手左手など
    - D（削る）：4.2(3)〜(7)、4.4(6)〜(9)、4.8(10)(11)、4.11(5)〜(8)、4.12(7)(8)(10)(11)、4.13、4.14
  - 順番：モニター（ハードオフ）を買う → Jetson で起動・スマホで確認 → エラー（BGR）を直す（済、精度は未確認） → Jetson で A（ジェスチャー → 指差し → コンボ → 誤作動）
  - 4.11 の表5〜9：3行目が「実験1 試行1」になっているが、本文から「実験2 試行1」のはず

## Codex が入れていたもの（main の 0e918a7 までの履歴にある。必要なら1つずつ説明してから戻す）
- HTTP 化で不要：プレビュー UI、headless、flip の変更
- 戻した（2026-12-14、本人の書き方で書き直し）：
  - Python 3.8 対応：`EchonetLite/` の3ファイルに `from __future__ import annotations`（`list[int]|str` の型ヒント対策）
  - mediapipe の import を `Initialization()` の中に移す（Jetson で mediapipe なしでも起動できるように）
  - コンボの `next_input_at` を、手を受け付けたときだけ更新する（`timestamp` 引数と `expire()` は入れていない）
- Jetson で決める：
  - ~~PipeTRT に渡す画像の RGB→BGR 変換~~ → BGR を受け取ると分かったので highmodel.py で戻した（2026-12-14）
  - ~~TensorRT 8.5 と NumPy 1.24 の `np.bool` 対策~~ → Jetson の numpy は 1.17.4 なので不要（2026-12-14 確認）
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
