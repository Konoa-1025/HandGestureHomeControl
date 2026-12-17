#!/bin/bash
#? run.command
#? Norifumi Konndo
#? 役割：.venv の Python で main.py を起動する
#?   Mac：Finder でダブルクリック → ターミナルアプリが開いて起動する
#?   Jetson / ターミナル：./run.command
#! ターミナルアプリから起動されるので、VS Code にローカルネットワークの許可がなくてもカメラにつながる

#?このファイルがあるフォルダ(＝プロジェクト)に移動する(ダブルクリックだとホームフォルダから始まるため)
cd "$(dirname "$0")" || exit 1

PYTHON=".venv/bin/python"

if [ ! -x "$PYTHON" ]; then
    echo ".venv が見つかりません。先に python3 -m venv .venv で作って、requirements_mac.txt（Jetson は requirements_jetson.txt）を入れてください"
    read -r -p "Enterで閉じます"
    exit 1
fi

"$PYTHON" main.py "$@"

#?止まった(エラーで落ちた)ときにすぐ窓が閉じないようにする。最後のログを読めるように
echo
read -r -p "main.py が終了しました。Enterで閉じます"
