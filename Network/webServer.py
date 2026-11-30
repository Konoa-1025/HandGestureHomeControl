
#? Network/webServer.py
#? Norifumi Konndo
#? 役割：URLごとの処理(http.server / ThreadingHTTPServer)
#! webManagerとしか話さない。ほかのManagerは呼ばない

#? 作る予定のURL
#? /              : スマホ用の画面(Network/web/index.html)
#? /api/status    : 状態(JSON)
#? /stream.mjpg   : 映像(MJPEG)
#? /api/settings  : 設定を読む(GET)・変える(POST)
#? /api/restart   : 再起動の指示(POST)
