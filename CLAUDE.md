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
- setup_config の `pointing`（角度・時間などのしきい値と centers_csv）と `preview.window.fps` は 2026-12-15 に追加。**Jetson の setup_config にも手で書き足す**（見本は ex_setup_config）
- 「表示」（指差しのモード・スマホの線・PC の窓）は user_config の `"view": {"pointing": "off" / "eight_directions" / "angle", "draw_pointing", "window"}`。web のカメラタブで変えるとすぐ反映して保存（2026-12-15）。configLoader が今までの `pointing.enabled`・`pointing.method`・`preview.draw_pointing`・`preview.window.enabled` に入れ直す（Manager は今までどおり読める）。`view` がない user_config（Jetson の古いもの）は、全部オフ・8方向・線あり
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
- カメラがないときは、ループの最初で 0.1 秒待つので FPS は約10になる（正常。2026-12-15 までは待たずに数千 fps と出ていた）

## 指差しの角度方式（ブランチ `feature/pointing-preview`、2026-12-15）
Codex 版（`codex/gesture-preview`）の指差しを、本人の書き方で書き直して移植した。web（3d78f5b）から分岐。**まだコミットしていない**（コミット・push は本人）。
- タグ `v0.5.0-exp1` → 3d78f5b（12/14 の実験の版、8方向方式）。ローカルだけ、まだ push していない
- 角度方式：画面上に家電ごとの「中心の点」を置き、人差し指（5番→8番）の向きと「根元→家電の中心」の向きの角度（内積）が一番小さい家電を選ぶ。20度を超えたら選ばない
- 8方向方式（今まで）と切り替え（2026-12-15 から web の「表示」の「指差し」の3択。`off` / `eight_directions` / `angle`。「false + angle」は選べない）：

| `pointing.enabled` | `pointing.method` | 動き |
|---|---|---|
| false | eight_directions | 今までと同じ（初めはこれ） |
| true | eight_directions | 8方向で選ぶ。角度も計算して線を出す（見比べ用） |
| true | angle | 角度で選ぶ |
| false | angle | 起動時にエラー |

```
main.py
 ├→ pointingManager   update(hand_landmarks, frame_shape, allow_selection) → {"action", "appliance"}
 │    ├→ Recognizers/devicePointing.py  load_centers(csv) / compare_direction()：角度を出す（math だけ、numpy なし）
 │    └→ Recognizers/pointingTrial.py   gestureStabilizer と同じ形。0.5秒指し続けたら確定、0.15秒の途切れは許す
 │                                       確定後はパー・グー・ピースまで次を受け付けない（WAIT_RELEASE）
 ├→ appliancesManager get_appliance(device) を追加
 └→ previewManager    make_jpeg(frame, pointing_view) / set_frame / show_window / close_window
      └→ Feedback/pointingPreview.py    描くだけ（Manager は呼ばない）
```
- 家電の中心：`Data/homeAppliances/pointCenters.csv`（`device, x_normalized, y_normalized`、0〜1 の割合、画面の外は -1〜2）。appliancesMap にない家電があると起動時にエラー
- LIGHT を角度方式で確定 → コンボに行かずに `all_lights_power_off`（main の `run_pointing_action()`）。操作の記録・実験ロガー（combo_started / combo_finished）にも残す。角度方式のときは、コンボ実験のお題から LIGHT を外す
- コンボ中・実験中（ジェスチャー・指差し）・`wait_point_release` 中は、角度の計算だけして確定しない
- 実験の「指差し」は今も8方向で判定している（角度方式で判定するかは未定）
- 線のプレビュー：
  - スマホの JPEG：縮めた映像に線＋左下に状態の1行（左上は画面外の家電のラベル・課題研究のお題と重なるので使わない）
  - PC の窓（web の「表示」、初めはオフ。15fps に抑える。画面がなくて作れないときは、止めずにオフに戻す）：映像の上に線＋**左下に文字だけ**（本人の希望でシンプルに。右のパネルはやめた）。q / Esc で止まる（表示はしない。止めるのは web のボタン）
  - 文字は英語だけ（cv2.putText は日本語が書けない）。縁取りは同じ太さの黒を上下左右に1px ずらして書く（太い文字だと右にはみ出る）
  - 画面がない Jetson（SSH だけ）で窓をオンにしても止まらない（警告を出してオフのまま。web のチェックも外れる）
  - 切り替えの流れ：スマホ → `POST /api/view`（3つまとめて）→ main の `handle_view_change()` → `pointing.set_mode()`（初めてオンにしたときに CSV を読む）・`preview.set_draw_pointing()`・`preview.set_window_enabled()` → 本当に今そうなっている値を `configLoader.save_view()` で保存
- 家電の中心を登録するツール `pointing_preview.py`（main.py を止めて `.venv/bin/python pointing_preview.py`）：`[ ]` で家電、クリックで中心、`x` で消す、`s` で保存（.tmp に書いて入れ替え）。映像の周りに余白（画面外の LIGHT・AIRCON をクリックするため）。家電には送らない
- 終了処理（Ctrl+C で終われなかった件）：原因は EchonetLite の受信スレッドが `while True`（daemon でもない）で残っていたこと
  - `EchonetLite.close()`（`stop_event` で受信ループを抜ける＋ソケットを閉じる＋daemon=True）、`echonetManager.close()`、`modelManager.close()`（mediapipe の high/low にも close）、`feedbackManager.close()`
  - main の `close_managers()`：録画 → 窓 → 状態の記録 → web → カメラ → モデル → ECHONET → 効果音 の順に、1つずつ try で止める。初期化に失敗したとき・カメラが開けないときも呼ぶ
  - Ctrl+C は `except KeyboardInterrupt` で「Ctrl+Cで停止します」と出すだけ（Traceback を出さない）
- 確かめたこと：仮の手・仮のカメラで、ブラインドの選択→コンボ、LIGHT の消灯（1回だけ）、Ctrl+C で約1秒で終了、窓の表示、ツールのクリックと保存。Python 3.8 の文法は全ファイル OK
- まだ：本物のカメラでの角度方式、ツールでの本番の登録、Jetson で窓を出したときの FPS

## 手の切り出し（ブランチ `feature/pointing-preview`、2026-12-15）
遠い手が認識されない原因：手のモデル（mediapipe も PipeTRT も）は画面全体を約 192×192 に縮めてから手のひらを探すので、小さい手は数ピクセルになって見つからない（解像度を上げても効かない）。手のありそうな所だけを切ってから渡す。
- 比べた結果（scratchpad の試しスクリプト、1280×720・1秒5枚・1枚ずつ探す）：エアコン 指差し そのまま 6.7% → 動いたところ 45.9% / Pose の手首 64.2% / Pose の体 50.7%、位置別 遠距離 11.2% → 57.4% / 80.3% / 74.4%。Pose は約2倍重い・1人しか見ない（パソコンの人を選ぶことがある）・PipeTRT にないので、**動いたところ（A）を採用**
- main.py に入れたあと（録画映像、実時間）：エアコン 指差し で手が見つかった秒が 11秒 → 34秒（53秒中）。FPS は 13.5 → 12.6
- 流れ：`motionCascade.is_human()` が差分の一番大きいかたまりを四角に（`get_motion_box()`、画面の割合、1秒残す）→ `cascadeManager` の返り値 `motion_box` → main で `crop.decide_box()` → `crop.cut()` → `model.model_process()` → `crop.restore()`（手の点を元の画面の割合に戻す。この下は変えていない）
- `cropManager.decide_box()`：①前の絵で手があった → 手の大きさ×3 の正方形 ②動いたところ → ×1.2 の正方形 ③どちらもない → 切らない。一番小さくて画面の高さの 25%
- **手が今の四角の中にいる間は四角を動かさない**（`is_inside()`）。mediapipe は前の絵の手の場所を「渡した画像の中の位置」で覚えて追いかけるので、四角を動かすと次の絵で必ず見失う。最初はこれをせず、手の周りの四角では手が 0%、手あり↔なしが1枚ごとに切り替わっていた（2026-12-15 に本人が気づいた）。直して エアコン 指差し 手あり 16.7%（切り出しなし）→ 53.4%、切り替わり 324回 → 101回。位置別 遠距離 9.2% → 60.1%（scratchpad の flicker.py、本体と同じ Manager で1枚ずつ）
- high / low モデルの切り替え（CPU で決める）も同じように追いかけを壊す。CPU をその瞬間の値で見ていたので、3分で49回切り替わっていた → 2026-12-15 に modelManager を「CPU は2秒の平均（`cpu_average_seconds`）」「切り替えたら5秒は戻さない（`hold_seconds`）」に（setup_config の `model.switch_threshold`、古い setup_config になくても同じ値で動く）。エアコン 指差し（53秒）で切り替え4回。手の切り出しと合わせて、本物の main.py で 手あり 25.1% → 55.6%、FPS 12.6 → 27.1（Mac、録画映像）
- 設定：setup_config の `"crop": {margin, min_size_ratio, hand_box_scale, hold_seconds}`（Jetson の古い setup_config になくても初めの値で動く）。オン / オフは web の「表示」→ user_config の `view.crop`（初めはオン）
- 表示：スマホの映像と PC の窓に橙の細い四角（「線と四角を描く」がオンのとき）
- まだ：本物のカメラ・Jetson（PipeTRT）での確認

## 省エネ（ブランチ `feature/pointing-preview`、2026-12-15）
前から言われていた「人がいないときは処理をゆっくりにして負荷を減らす」。
- `Managers/idleManager.py`：動きも手もない時間が `after_seconds`（3秒）続いたら省エネ → ループを `fps`（10）に抑える。動きか手があったらすぐ全力に戻す。コンボ中・実験中は省エネにしない
- main：Cascade の後で `idle.update(is_active)`、モデルを飛ばす `continue` の手前で `idle.wait(now)`（now はループの最初の時刻。1/fps 秒たつまで待つ）
- 設定：setup_config の `"idle": {"enabled", "after_seconds", "fps"}`（古い setup_config になくても初めの値で動く）
- 表示：状態タブの「省エネ」、PC の窓の fps の行に `IDLE`、状態の記録の CSV に `idle` の列（省エネ中は FPS が低いので、4.12 の FPS はこの列で分ける）
- 確かめたこと（Mac、録画映像を一時停止して動きなしを作った）：3秒後に省エネ、fps 19 → 9.6、main のプロセスの CPU 66% → 40%、再開で全力に戻る（流している間は 21fps・210%）
- 気をつけること：省エネ中はカメラを読む間隔が空くので、人が入ってきた最初の1枚が少し古い（0.1秒くらい）。まだ本物のカメラ・Jetson では試していない

## 録画映像を web から流す（ブランチ `feature/pointing-preview`、2026-12-15）
模擬家屋で撮った動画を、カメラの代わりに流して認識させる。web の「カメラ」タブの上の「録画映像」から操作（再起動いらない）。
- 動画のフォルダ：`user_config` の `"movie": {"folder": "~/Desktop/KAIT_camera"}`（git に入れない。Jetson は別の場所を書ける）。一覧は `configLoader.list_movies()`（.mp4 / .mov / .avi / .m4v）
  - web から来た名前は `configLoader.get_movie_path()` で**一覧にあるものだけ**開く（`../` などで好きなファイルを開けないように）
- 流れ：スマホ → `POST /api/movie {"action": start/stop/pause/resume/restart/loop/send/refresh}` → webServer の `get_movie_change()` で確かめる → main の `handle_movie_change()` → cameraManager
- cameraManager：`open_movie(path, name)` / `close_movie()` / `is_movie()` / `restart_movie()` / `set_movie_paused()` / `set_movie_loop()` / `get_movie_info()`
  - 流している間は `read_frame("front")` が動画のフレームを返す（カメラは開いたまま読まないだけ）。反転もかかる
  - **速さを本物に合わせる**：「動き始めてからの秒 × fps」で今の枚数を決める。進みすぎ → 次の絵の時間まで待つ（本物のカメラと同じ）、遅れ → grab() で飛ばす（1回10枚まで。それ以上は時間の方をずらす＝少しスロー）
  - 一時停止中・最後まで来たとき（くり返さない）は 1/fps 待って同じ絵を返す（待たないとループが空回りする）
- **家電に送るか**：web の「家電に送る」（初めはオフ、オンにするとき確認）。main の `send_action()` がコンボ成功・LIGHT の消灯の手前で判断。送らないときは `None` を返し、操作の記録は「送っていない」（success が null）、実験ロガーの send_success も空
- 表示：状態タブの「入力」、カメラタブの「流しています：…」、PC の窓の `MOVIE 3.9/28.6s`（名前は日本語が多く cv2 で書けないので出さない）、操作の記録の `NOT SENT`
- 状態の記録の CSV に `input` の列（`camera` か `movie:動画の名前`）を追加
- 確かめたこと（2026-12-15、Mac）：`照明　指差し.mp4` を web から流す → 照明を指差してコンボ開始 → `all_lights_toggle_power` は「録画映像なので家電には送りません」。一時停止・再開・カメラに戻す・悪い名前（`../../.ssh/id_rsa`）は開かない。30fps の動画が約30fps で流れる
- 気をつけること：
  - KAIT_camera の動画は 4K（3840×2160）・300MB 近いものもある。Jetson では読むのが重い可能性（未確認）
  - HGHC の録画（`Data/recordings/`）には手の点が薄く描いてあるので、流すと認識が少し変わるかも
  - 2026-12-15：カメラが1台も開けなくても main は止まらない（警告だけ出して、web から録画映像を流せる）。カメラも映像もないときは 0.1 秒待つ（空回り・ログの出しすぎを防ぐ）。Mac でカメラなしの起動 → 映像 → カメラに戻す → web で停止 を確認
  - 実験の結果 CSV（gesture / pointing / combo）には、まだ入力の列がない（状態の記録にはある）

## web の見た目（2026-12-15）
- 配色は本人の発表スライドに合わせる：生成りの背景 `#faf8f2`・黒い文字 `#1e1e1e`・からし色 `#f0b83c`（見出しの下半分に重ねる太い下線 `.marker`、選んでいるタブの下線）。色は style.css の `:root` にまとめた
- 本人は「AIっぽい」見た目が嫌い（丸いラベル・アイコン・キャッチコピー・角の丸い箱など）。文字と線だけの、手で作った感じにする
- 上：`HandGestureHomeControl`（フルの名前。スマホでは小さく）＋「接続OK / 接続できません（赤）」、その下に `fps / CPU` と 再起動・停止。映像の下に「8方向の図」「遠くの手も探す」（手の切り出し）「狙いの線を表示」（線と四角）「PCにも映す」（PCの窓）「映像 大中小」（名前は 2026-12-15 に分かりやすく変えた）。8方向の図のオン / オフはブラウザの localStorage に覚えさせる（SVG には .hidden が効かないので hidden 属性を直接付け外し）（真ん中の3つはカメラタブの「表示」と同じ。`quick-*` を変えると `view-*` に写して `sendView()` で送る）
- タブの順：状態・家電・カメラ・家・音・ログ・課題研究（一番右）
- 状態タブ：横が 700px 以上（PC）なら左右2列（左：数字、右：指差しの方向・コンボ・操作の記録）。スマホは縦に並ぶ（`.status-columns`）
- カメラタブ：①表示（指差し・反転・手の切り出し・線と四角・PCの窓。すぐ変わる）②録画映像 ③接続先の設定（`<details>` で畳む。保存すると再起動）
  - 反転は「表示」に移し、変えたらすぐ `/api/settings` に送る（読み込んだ設定の flip だけ変えて送る。再起動しない）
- 一番下：`HandGestureHomeControl v0.6.0 GitHub`。バージョンは `systemManager.get_version()`（`git describe --tags --always`、起動時に1回）→ status の `version`。GitHub は本人のページ（github.com/Konoa-1025）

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
  - [x] 2026-12-15：`feature/pointing-preview`（タグ `v0.6.1`）を Jetson で起動できた
    - Jetson の `setup_config.json` に `preview.window`（`{"fps": 15}`）と `pointing`（ex_setup_config と同じ値）を書き足した。ないと configLoader が KeyError で止まる（`crop`・`idle`・`cpu_average_seconds` はなくても動く）
    - 動いたもの：全 Manager の初期化、省エネの切り替え、手の切り出しの四角、表示の切り替え（すぐ反映・保存）、PC の窓、コンボ → ECHONET 送信（LIGHT1〜5）
    - 手なし 51fps・CPU 69%（12/14 は約47fps）
    - 狙いの線は「指差し」が `eight_directions` か `angle` のときだけ出る（`off` だと `pointingManager.get_preview()` が None。バグではない）
    - TensorRT の `Using an engine plan file across different models of devices` の警告が出るが、動作に問題なし
    - まだ：角度方式の精度、手の切り出しの効果（PipeTRT）、手ありの FPS・PC の窓を出したときの FPS
  - LIGHT の `color_up` / `color_down` が送れないのは、今の device_map（CSV）に LIGHT がないため（ログ：`ECHONET Lite機器が登録されていません: LIGHT`）。12/14 のコンボ実験（15/32）では、コンボ自体は正解（correct=True）で、送信だけ失敗（send_success=False）になっている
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
- 戻した（2026-12-15、ブランチ `feature/pointing-preview`、上の「指差しの角度方式」）：
  - ポインティングモード（角度方式）、線のプレビュー、中心の登録ツール、EchonetLite の `close()`、modelManager の `close()`
- 移植しないと決めたもの（2026-12-15）：人の位置・畳の判定、動画検証モード（`--video` など。録画映像は web から流す形で別に作った）、Core/application.py、tests/、`timestamp` 引数
- これから決める：
  - ~~録画映像のループ再生~~ → web から選んで流す形で作った（2026-12-15、上の「録画映像を web から流す」）
  - experiments/

## 気づいている既存の問題（未対応）
- cv2 と pygame がそれぞれ SDL2 を持っていて、起動時に `Class SDL... is implemented in both` の警告が大量に出る（今のところ害はない）
- cameraManager の webcam（OS で開き方を切り替え）は、実物のカメラではまだ試していない
- Mac で起動すると `powermetrics error: sudo: a password is required` が出る（systemManager。前からある）
- setup_config の `network`・`system`・`data`・`max_active_cameras`・`memory_percent`・`motion.timeout_seconds`・`home_appliances.files.actions/combos` はどこからも読まれていない（将来用として残している）

## 未確定
- レポートの締め切り（12月末の予定か確認中）
- main にマージする条件（Jetson で動くまで待つか）
