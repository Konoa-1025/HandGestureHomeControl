// Network/web/app.js
// 役割：/api/status を一定間隔で取りに行って画面を更新する

function show(id, value) {
    // 値がない(null)ときは「-」を表示する
    document.getElementById(id).textContent = (value === null || value === undefined) ? "-" : value;
}

async function updateStatus() {
    try {
        const res = await fetch("/api/status");
        const status = await res.json();

        show("fps", status.fps);
        show("cpu", status.cpu === null ? null : status.cpu + " %");
        show("memory", status.memory === null ? null : status.memory + " %");
        show("hand", status.hand ? "あり" : "なし");
        show("gesture", status.gesture);
        show("direction", status.direction);
        show("connection", "接続中");
    } catch (error) {
        // main.pyが止まっているときなど
        show("connection", "接続できません");
    }
}

updateStatus();
setInterval(updateStatus, 500); // 0.5秒ごと