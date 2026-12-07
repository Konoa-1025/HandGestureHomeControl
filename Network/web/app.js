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
        show("flip", status.flip);
        document.getElementById("restart-box").hidden = !status.restart_needed;
        show("connection", "接続中");
    } catch (error) {
        // main.pyが止まっているときなど
        show("connection", "接続できません");
    }
}

updateStatus();
setInterval(updateStatus, 500); // 0.5秒ごと

// ---------- 設定 ----------
// 設定は最初と保存のあとだけ読み込む(ポーリングで読み直すと、入力中の値が消えるため)

let loadedSettings = null; // GET /api/settings で受け取ったもの

async function postJson(url, data) {
    const res = await fetch(url, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(data),
    });
    return res.ok;
}

function addRow(parent, labelText, element) {
    const label = document.createElement("label");
    label.textContent = labelText + " ";
    label.appendChild(element);
    parent.appendChild(label);
}

function makeSelect(name, options, value) {
    const select = document.createElement("select");
    select.name = name;
    for (const option of options) {
        const item = document.createElement("option");
        item.value = option;
        item.textContent = option;
        item.selected = (option === value);
        select.appendChild(item);
    }
    return select;
}

function makeInput(name, type, value) {
    const input = document.createElement("input");
    input.name = name;
    input.type = type;
    if (type === "checkbox") {
        input.checked = value;
    } else {
        input.value = (value === null || value === undefined) ? "" : value;
    }
    return input;
}

let selectedSource = 0; // カメラタブで選んでいる接続先(何番目か)。保存後に読み直しても同じものを開く

function showSource(index) {
    // 接続先の枠は全部作っておき、選んだものだけ表示する(切り替えても入力した値が消えない)
    selectedSource = index;
    document.querySelectorAll(".source-box").forEach((box, i) => {
        box.hidden = (i !== index);
    });
}

async function loadSettings() {
    const cameraArea = document.getElementById("camera-settings");
    const otherArea = document.getElementById("other-settings");
    try {
        const res = await fetch("/api/settings");
        loadedSettings = await res.json();
    } catch (error) {
        cameraArea.textContent = "設定を読み込めません";
        otherArea.textContent = "設定を読み込めません";
        return;
    }

    const config = loadedSettings.user_config;
    const options = loadedSettings.options;
    cameraArea.textContent = "";
    otherArea.textContent = "";

    // ---- 家・効果音タブ ----
    addRow(otherArea, "ECHONETの家", makeSelect("device_map_csv", options.echonet, config.echonet.device_map_csv));
    addRow(otherArea, "効果音", makeSelect("sound", options.sound, config.sound.type));

    // ---- カメラタブ ----
    addRow(cameraArea, "反転（全カメラ共通・すぐ反映）", makeSelect("flip", options.flip, config.camera.flip));

    // どの接続先を編集するか選ぶ
    const sources = config.camera.sources;
    if (selectedSource >= sources.length) selectedSource = 0;

    const chooser = document.createElement("select");
    sources.forEach((source, i) => {
        const item = document.createElement("option");
        item.value = i;
        item.textContent = `${source.display_name}（${source.id} / ${source.type}）${source.enabled ? " ●使用中" : ""}`;
        chooser.appendChild(item);
    });
    chooser.value = selectedSource;
    chooser.addEventListener("change", () => showSource(Number(chooser.value)));
    addRow(cameraArea, "接続先", chooser);

    // 接続先：1つずつ枠を作る
    sources.forEach((source, i) => {
        const box = document.createElement("fieldset");
        box.className = "source-box";
        const legend = document.createElement("legend");
        legend.textContent = `${source.id} / ${source.type}`;
        box.appendChild(legend);

        addRow(box, "使う", makeInput(`source-${i}-enabled`, "checkbox", source.enabled));
        addRow(box, "名前", makeInput(`source-${i}-display_name`, "text", source.display_name));

        for (const key in source.connection) {
            if (key === "password") {
                // パスワードは表示しない。空のまま保存すると「変えない」
                const input = makeInput(`source-${i}-conn-${key}`, "password", "");
                input.placeholder = "変えるときだけ入力";
                addRow(box, key, input);
            } else {
                addRow(box, key, makeInput(`source-${i}-conn-${key}`, "text", source.connection[key]));
            }
        }
        cameraArea.appendChild(box);
    });
    showSource(selectedSource);
}

document.getElementById("settings-form").addEventListener("submit", async (event) => {
    event.preventDefault(); // ページの再読み込みを止める
    if (loadedSettings === null) return;

    const form = event.target;
    // 読み込んだ設定をコピーして、画面の値で上書きする
    const data = JSON.parse(JSON.stringify(loadedSettings.user_config));
    data.camera.flip = form.elements["flip"].value;
    data.echonet.device_map_csv = form.elements["device_map_csv"].value;
    data.sound.type = form.elements["sound"].value;

    data.camera.sources.forEach((source, i) => {
        source.enabled = form.elements[`source-${i}-enabled`].checked;
        source.display_name = form.elements[`source-${i}-display_name`].value;
        for (const key in source.connection) {
            source.connection[key] = form.elements[`source-${i}-conn-${key}`].value;
        }
    });

    const message = document.getElementById("settings-message");
    const ok = await postJson("/api/settings", data);
    message.textContent = ok ? "送信しました（結果はログを見てください）" : "送信できませんでした";

    // mainが反映するのは次のループなので、少し待ってから読み直す
    setTimeout(loadSettings, 1000);
});

// ---------- タブ ----------

document.querySelectorAll(".tabs button").forEach((button) => {
    button.addEventListener("click", () => {
        const name = button.dataset.tab; // data-tab="camera" → "camera"
        document.querySelectorAll(".tabs button").forEach((b) => b.classList.toggle("active", b === button));
        document.querySelectorAll(".tab-page").forEach((page) => {
            page.hidden = (page.id !== "tab-" + name);
        });
    });
});

// ---------- 再起動・停止 ----------

document.getElementById("restart-button").addEventListener("click", async () => {
    if (!confirm("再起動しますか？")) return;
    await postJson("/api/restart", {});
    // 再起動後に開き直す
    setTimeout(() => location.reload(), 5000);
});

document.getElementById("stop-button").addEventListener("click", async () => {
    if (!confirm("停止しますか？（もう一度動かすには、本体で main.py を起動し直す必要があります）")) return;
    await postJson("/api/stop", {});
});

// ---------- コマンド ----------

const commandHistory = []; // 打ったコマンド(↑↓で呼び出す)
let historyIndex = 0;

document.getElementById("command-form").addEventListener("submit", async (event) => {
    event.preventDefault();
    const input = document.getElementById("command-input");
    const text = input.value.trim();
    if (text === "") return;

    commandHistory.push(text);
    historyIndex = commandHistory.length;
    input.value = "";
    // 結果はログに出るので、ここでは送るだけ
    await postJson("/api/command", { text: text });
    // 送ったらログの一番下を見る
    const pre = document.getElementById("log");
    setTimeout(() => { pre.scrollTop = pre.scrollHeight; }, 1100);
});

document.getElementById("command-input").addEventListener("keydown", (event) => {
    const input = event.target;
    if (event.key === "ArrowUp" && historyIndex > 0) {
        historyIndex -= 1;
        input.value = commandHistory[historyIndex];
        event.preventDefault();
    } else if (event.key === "ArrowDown" && historyIndex < commandHistory.length) {
        historyIndex += 1;
        input.value = commandHistory[historyIndex] || "";
        event.preventDefault();
    }
});

// ---------- ログ ----------

let lastFilesText = ""; // 一覧が変わったときだけ作り直す(ボタンが押しにくくならないように)

async function deleteLog(name) {
    const text = (name === "all") ? "いま以外のログをすべて削除しますか？" : `${name} を削除しますか？`;
    if (!confirm(text)) return;
    await postJson("/api/logs/delete", { name: name });
}

function showLogFiles(files) {
    const filesText = JSON.stringify(files);
    if (filesText === lastFilesText) return;
    lastFilesText = filesText;

    const list = document.getElementById("log-files");
    list.textContent = "";
    for (const file of files) {
        const item = document.createElement("li");

        const link = document.createElement("a");
        link.href = "/api/logs/file?name=" + encodeURIComponent(file.name);
        link.target = "_blank";
        link.textContent = file.name;
        item.appendChild(link);
        item.append(` (${Math.ceil(file.size / 1024)} KB) `);

        if (file.current) {
            item.append("いま記録中");
        } else {
            const button = document.createElement("button");
            button.type = "button";
            button.textContent = "削除";
            button.addEventListener("click", () => deleteLog(file.name));
            item.appendChild(button);
        }
        list.appendChild(item);
    }
}

async function updateLogs() {
    try {
        const res = await fetch("/api/logs");
        const logs = await res.json();

        const pre = document.getElementById("log");
        // 一番下を見ているときだけ、自動で下までスクロールする
        const atBottom = pre.scrollTop + pre.clientHeight >= pre.scrollHeight - 10;
        pre.textContent = logs.lines.join("\n");
        if (atBottom) pre.scrollTop = pre.scrollHeight;

        showLogFiles(logs.files);
    } catch (error) {
        // 接続できないときは何もしない(上の「接続できません」で分かる)
    }
}

document.getElementById("delete-all-logs").addEventListener("click", () => deleteLog("all"));

loadSettings();
updateLogs();
setInterval(updateLogs, 1000); // 1秒ごと
