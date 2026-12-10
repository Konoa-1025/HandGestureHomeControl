# HandGestureHomeControl (HGHC)
 
カメラに向けた手のジェスチャーで、照明・エアコン・ブラインド・空気清浄機などの家電を操作するシステムです。
リモコンやスマートフォンを持たずに、「指差しで家電を選ぶ → 手の形で操作を決める」という2段階の動作で家電を動かします。
 
家電との通信には、スマートハウス向けの標準規格 **ECHONET Lite** を使用しています。
 
<p align="center">
  <img src="docs/images/opening.gif" alt="HGHCのデモ：指差しで家電を選び、ジェスチャーで操作する様子" width="640">
</p>
 
> 川崎総合科学高等学校 情報工学科の課題研究として開発しています。
 
## 主な特徴
 
- **指差しで家電を選択**：手の向き、または画面上の家電位置への指差しで、操作したい家電を選びます
- **ジェスチャーのコンボで操作**：パー・グー・チョキ・指差しの組み合わせを、家電ごとの操作に割り当てられます（CSVで編集可能）
- **誤操作を減らす仕組み**：複数フレームで判定を安定化してから確定し、コンボには制限時間を設けています
- **負荷に応じた処理の切り替え**：動きがあるときだけ手の推論を行い、CPU・メモリ使用率に応じて解像度やモデルを切り替えます
- **2つの推論バックエンド**：デスクトップでは MediaPipe、Jetson では TensorRT で高速化した [PipeTRT](https://github.com/Konoa-1025/PipeTRT) を使用できます
- **音とLEDでフィードバック**：家電の選択・操作の成功・キャンセルを音で知らせます
- **シミュレーションモード**：実機へ送信せずに、録画映像で動作を確認できます
 
### 実験環境
 
<p align="center">
  <img src="docs/images/room.gif" alt="実験環境：エアコン・ブラインド・空気清浄機を設置した和室" width="640">
</p>
 
## 処理の流れ
 
```mermaid
flowchart LR
    A[Camera] --> B[Cascade]
    B --> C[Hand Landmarks]
    C --> D[Gesture]
    D --> E{Combo?}
    E -- No --> F[Select Device]
    E -- Yes --> G[Match Combo]
    G --> H[ECHONET Lite]
    G --> I[Sound / LED]
```
 
| ステップ | 内容 |
| --- | --- |
| Camera | Webカメラまたは動画から映像を取得 |
| Cascade | 動きを検出し、負荷に合わせて解像度を調整 |
| Hand Landmarks | MediaPipe / PipeTRT で手の関節位置を推論 |
| Gesture | 手の形を判定し、複数フレームで安定化 |
| Select Device | 指差しで操作する家電を選択し、コンボを開始 |
| Match Combo | ジェスチャーの並びをコンボ定義と照合 |
| ECHONET Lite | 家電に操作コマンドを送信 |
| Sound / LED | 選択・成功・キャンセルを知らせる |
 
## 操作例
 
| 家電 | ジェスチャー | 操作 |
| --- | --- | --- |
| エアコン | 指差し | 電源の入/切 |
| エアコン | パー | 冷房 |
| エアコン | グー | 暖房 |
| ブラインド | チョキ → パー | 角度を上げる |
| ブラインド | チョキ → グー | 角度を下げる |
| 空気清浄機 | パー | 自動運転 |
| 照明 | パー / グー | 色を変える |
 
組み合わせは [`Data/homeAppliances/combos.csv`](Data/homeAppliances/combos.csv) で自由に変更できます。
 
## 動作環境
 
| 環境 | Python | 推論バックエンド | 依存ファイル |
| --- | --- | --- | --- |
| Mac（デスクトップ） | 3.11 | MediaPipe | `requirements-mac.txt` |
| Jetson Xavier NX（JetPack 5.1.2） | 3.8 | PipeTRT（TensorRT） | `requirements-jetson.txt` |
 
GPU関連の前提条件や、バージョンを固定した理由は [docs/dependencies.md](docs/dependencies.md) にまとめています。
 
## セットアップ
 
### Mac
 
```bash
git clone https://github.com/Konoa-1025/HandGestureHomeControl.git
cd HandGestureHomeControl
python3.11 -m venv .venv-desktop
source .venv-desktop/bin/activate
pip install -r requirements-mac.txt
cp ex_config.json config.json
```
 
### Jetson
 
```bash
python3 -m venv --system-site-packages .venv-jetson
source .venv-jetson/bin/activate
pip install --upgrade "pip<25.1"
pip install -r requirements-jetson.txt
cp ex_config-jetson.json config.json
```
 
`config.json` はリポジトリに含めていません。カメラ、ネットワーク、推論バックエンドなどの設定は、サンプル（`ex_config.json` / `ex_config-jetson.json`）をコピーして環境に合わせて編集してください。
 
## 使い方
 
```bash
# 実機を操作せずに動作確認（シミュレーション）
python main.py --dry-run
 
# 実際に家電を操作する
python main.py --live
 
# 録画した映像で確認（自動でシミュレーションになります）
python main.py --video path/to/video.mp4
```
 
| オプション | 説明 |
| --- | --- |
| `--dry-run` / `--live` | 実機への送信なし／ありを切り替え |
| `--video PATH` | Webカメラの代わりに動画ファイルを入力にする |
| `--start-frame N` / `--frames N` | 動画の開始フレーム／処理するフレーム数 |
| `--headless` | プレビュー画面を表示しない（`--frames` が必要） |
| `--snapshot PATH` | 終了時のプレビュー画像を保存する |
| `--edit-centers` | 指差し判定に使う家電の中心位置を編集する（`S` で保存） |
| `--paused` | 一時停止した状態で開始する |
 
動画再生中は `スペース` で一時停止、`N` でコマ送りができます。
 
## 評価実験
 
認識精度、距離・角度による影響、安定化の効果、処理時間を測る実験スクリプトを [`experiments/`](experiments/) に用意しています。手順は [experiments/README.md](experiments/README.md) を参照してください。
 
## テスト
 
```bash
python -m unittest discover tests
```
 
## 関連リポジトリ
 
- [PipeTRT](https://github.com/Konoa-1025/PipeTRT) — Jetson 上で手のランドマーク推論を TensorRT により高速化するライブラリ（本システムで使用）
 
## 生成AIの利用について
 
本プロジェクトの開発では、コードのリファクタリング（整理・書き直し）の補助に生成AIを使用しています。
システムの構成、ジェスチャーとコンボによる操作方法、評価実験の設計は作者自身が行っています。
AIの出力は作者が内容を確認し、動作を確かめたうえで取り込んでいます。
 
## ライセンス
 
[MIT License](LICENSE)
 
## 作者
 
近藤 紀史（Norifumi Kondo）
 