
#? Managers/webManager.py
#? Norifumi Konndo
#? 役割：mainとwebServer(別スレッド)の間の窓口
#! mainとwebServerがぶつかるのはここだけ。ロックはこのファイルの中だけに置く

#? 作る予定の関数
#? Initialization(settings)  : webServerを別スレッドで起動する
#? publish_frame(jpeg)       : mainから映像(JPEG)を受け取って置いておく
#? publish_status(status)    : mainから状態を受け取って置いておく
#? get_changes()             : スマホからの設定変更・再起動の指示をmainに返す
#? close()                   : webServerを止める
