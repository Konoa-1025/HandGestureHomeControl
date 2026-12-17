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
- **Web画面で確認・設定**：同じネットワークのスマートフォンやPCから、カメラ映像・状態の確認、カメラや効果音の切り替え、実験の記録ができます
 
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

| 環境 | Python | 推論バックエンド | ライブラリ一覧 | 起動 |
| --- | --- | --- | --- | --- |
| Mac | 3.11 | MediaPipe | `requirements_mac.txt` | `run.command` |
| Windows | 3.11 | MediaPipe | `requirements_windows.txt` | `run.bat` |
| Jetson Xavier NX（JetPack 5.1.2） | 3.8 | PipeTRT（TensorRT） | `requirements_jetson.txt` | `run.command` |

## セットアップ

```bash
git clone https://github.com/Konoa-1025/HandGestureHomeControl.git
cd HandGestureHomeControl
```

### Mac

```bash
python3.11 -m venv .venv
.venv/bin/python -m pip install -r requirements_mac.txt
```

### Windows

```bat
py -3.11 -m venv .venv
.venv\Scripts\python -m pip install -r requirements_windows.txt
```

### Jetson

JetPack に入っている OpenCV・NumPy・TensorRT を使うため、`--system-site-packages` を付けて仮想環境を作ります。

```bash
sudo apt install v4l-utils
python3 -m venv --system-site-packages .venv
.venv/bin/python -m pip install -r requirements_jetson.txt
```

### 設定ファイル

サンプルをコピーして、環境に合わせて編集します（設定ファイルはリポジトリに含めていません）。

```bash
cp Data/config/ex_setup_config.json Data/config/setup_config.json
cp Data/config/ex_user_config.json Data/config/user_config.json
```

- `user_config.json`：使うカメラ、画像の反転、家の機器表（`device_map_csv`）、効果音の種類
- `setup_config.json`：推論バックエンド（Jetson では `"model"` の `"backend"` を `"pipetrt"` にする）、Web画面のポート（初期値 8080）など

家電は `Data/echonet/（家の名前）/echonetMap.csv`、`Data/homeAppliances/appliancesMap.csv`、`Data/homeAppliances/combos.csv` に登録します。

## 使い方

```bash
./run.command      # Mac・Jetson（Mac は Finder でダブルクリックでも起動できます）
run.bat            # Windows（エクスプローラーでダブルクリックでも起動できます）
```

起動すると、ターミナルに Web画面の URL（`http://（実行しているコンピュータのIPアドレス）:8080`）が表示されます。同じネットワークのスマートフォンなどのブラウザで開くと、映像や状態の確認、設定の変更ができます。

指差しの家電中心を登録するときは、`main.py` を止めてから `pointing_preview.py` を起動します（クリックで中心を登録、`[` `]` で家電を切り替え、`s` で保存）。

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
 