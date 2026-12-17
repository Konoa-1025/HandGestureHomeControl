@echo off
rem run.bat
rem Norifumi Konndo
rem 役割：.venv の Python で main.py を起動する（run.command の Windows 版）
rem   エクスプローラーでダブルクリック → コマンドプロンプトが開いて起動する
rem   コマンドプロンプト / PowerShell：run.bat

rem 日本語が文字化けしないように UTF-8 にする
chcp 65001 > nul

rem このファイルがあるフォルダ(＝プロジェクト)に移動する(ダブルクリックだと別のフォルダから始まることがあるため)
cd /d "%~dp0"

set PYTHON=.venv\Scripts\python.exe

if not exist "%PYTHON%" (
    echo .venv が見つかりません。先に py -3.11 -m venv .venv で作って、
    echo .venv\Scripts\python -m pip install -r requirements_windows.txt で必要なものを入れてください
    pause
    exit /b 1
)

"%PYTHON%" main.py %*

rem 止まった(エラーで落ちた)ときにすぐ窓が閉じないようにする。最後のログを読めるように
echo.
echo main.py が終了しました。
pause
