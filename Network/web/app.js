// Network/web/app.js
// 役割：/api/status を一定間隔で取りに行って画面を更新する

function show(id, value) {
    // 値がない(null)ときは「-」を表示する
    document.getElementById(id).textContent = (value === null || value === undefined) ? "-" : value;
}

function formatTime(seconds) {
    // 秒を「1時間2分3秒」の形にする
    const hours = Math.floor(seconds / 3600);
    const minutes = Math.floor((seconds % 3600) / 60);
    const secs = seconds % 60;
    if (hours > 0) {
        return `${hours}時間${minutes}分${secs}秒`;
    }
    if (minutes > 0) {
        return `${minutes}分${secs}秒`;
    }
    return `${secs}秒`;
}

async function updateStatus() {
    try {
        const res = await fetch("/api/status");
        const status = await res.json();

        show("uptime", status.uptime === undefined ? null : formatTime(status.uptime));
        show("fps", status.fps);
        show("cpu", status.cpu === null ? null : status.cpu + " %");
        show("memory", status.memory === null ? null : status.memory + " %");
        show("cascade-mode", status.cascade_mode);
        show("hand", status.hand ? "あり" : "なし");
        show("raw-gesture", status.raw_gesture);
        show("gesture", status.gesture);
        show("angle", status.angle === null || status.angle === undefined ? null : status.angle + " 度");
        show("direction", status.direction);
        show("flip", status.flip);
        updateDirectionMap("direction-map", status.direction, status.angle);
        updateDirectionMap("video-direction-map", status.direction, status.angle);
        updateCombo(status.combo);
        highlightComboRows(status.combo);
        updateActionLog(status.actions);
        document.getElementById("restart-box").hidden = !status.restart_needed;
        show("connection", "接続中");
    } catch (error) {
        // main.pyが止まっているときなど
        show("connection", "接続できません");
    }
}

// ---------- 指差しの方向の図 ----------
// 角度は「右が0度、反時計回りが+」(Recognizers/pointingEstimator.py と同じ)
// 8つの方向は、真ん中の角度から±22.5度ずつの扇

const DIRECTIONS = [
    { name: "RIGHT",      label: "右",   center: 0 },
    { name: "UP_RIGHT",   label: "右上", center: 45 },
    { name: "UP",         label: "上",   center: 90 },
    { name: "UP_LEFT",    label: "左上", center: 135 },
    { name: "LEFT",       label: "左",   center: 180 },
    { name: "DOWN_LEFT",  label: "左下", center: 225 },
    { name: "DOWN",       label: "下",   center: 270 },
    { name: "DOWN_RIGHT", label: "右下", center: 315 },
];
const SVG_NS = "http://www.w3.org/2000/svg"; // SVGの部品を作るときに必要な名前
const RADIUS = 90; // 円の半径(viewBoxが-100〜100なので、少し内側)

function pointOnCircle(angle, radius) {
    // 角度と半径から、円の上の点(x, y)を求める
    // 画面(SVG)はyが下向きに増えるので、yの符号を反対にする
    const rad = angle * Math.PI / 180;
    return { x: radius * Math.cos(rad), y: -radius * Math.sin(rad) };
}

// 方向の図は2か所にある(状態タブ："direction-map"、映像の上："video-direction-map")
// どちらも同じ関数で作る。mapIdで、どちらの図かを指定する

function makeDirectionMap(mapId) {
    // 最初に1回だけ、8つの扇と文字を作る
    const svg = document.getElementById(mapId);
    const line = document.getElementById(mapId + "-line");

    for (const direction of DIRECTIONS) {
        const start = pointOnCircle(direction.center - 22.5, RADIUS);
        const end = pointOnCircle(direction.center + 22.5, RADIUS);

        // 扇の形：中心(0,0) → 扇の始まりまで直線 → 円弧で終わりまで → 中心に戻る
        const wedge = document.createElementNS(SVG_NS, "path");
        // idは図ごとに分ける(同じidが2つあると、片方しか見つからないため)
        wedge.setAttribute("id", mapId + "-" + direction.name);
        wedge.setAttribute("class", "wedge");
        wedge.setAttribute("d", `M 0 0 L ${start.x} ${start.y} A ${RADIUS} ${RADIUS} 0 0 0 ${end.x} ${end.y} Z`);
        svg.insertBefore(wedge, line); // 赤い線が扇に隠れないように、線より前(下)に入れる

        const labelPoint = pointOnCircle(direction.center, RADIUS * 0.65);
        const text = document.createElementNS(SVG_NS, "text");
        text.setAttribute("x", labelPoint.x);
        text.setAttribute("y", labelPoint.y);
        text.setAttribute("class", "wedge-label");
        text.textContent = direction.label;
        svg.insertBefore(text, line);
    }
}

function updateDirectionMap(mapId, direction, angle) {
    // 確定した方向の扇に色をつける
    for (const d of DIRECTIONS) {
        const wedge = document.getElementById(mapId + "-" + d.name);
        wedge.classList.toggle("active", d.name === direction);
    }

    // いまの角度(確定前)を赤い線で表示する
    const line = document.getElementById(mapId + "-line");
    if (angle === null || angle === undefined) {
        line.setAttribute("visibility", "hidden");
        return;
    }
    const tip = pointOnCircle(angle, RADIUS);
    line.setAttribute("x2", tip.x);
    line.setAttribute("y2", tip.y);
    line.setAttribute("visibility", "visible");
}

// 映像の上に重ねるものの表示・非表示
document.getElementById("show-direction").addEventListener("change", (event) => {
    document.getElementById("video-direction-map").hidden = !event.target.checked;
});

// ---------- コンボ ----------

function updateCombo(combo) {
    if (combo === undefined || !combo.active) {
        show("combo-appliance", "コンボ中ではありません");
        show("combo-history", null);
        show("combo-remaining", null);
        return;
    }
    show("combo-appliance", combo.appliance);
    show("combo-history", combo.history.length === 0 ? null : combo.history.join(" → "));
    show("combo-remaining", combo.remaining + " 秒");
}

// ---------- 操作の記録 ----------

function updateActionLog(actions) {
    const list = document.getElementById("action-log");
    list.textContent = "";

    if (actions === undefined || actions.length === 0) {
        const item = document.createElement("li");
        item.textContent = "まだありません";
        list.appendChild(item);
        return;
    }

    for (const record of actions) {
        const item = document.createElement("li");
        const result = record.success ? "成功" : "失敗";
        item.textContent = `${record.time}  ${record.appliance}  ${record.action}  ${result}`;
        item.className = record.success ? "success" : "failure";
        list.appendChild(item);
    }
}

// ---------- 家電タブ(見るだけ) ----------

let lastHomeText = ""; // 中身が変わったときだけ表を作り直す

function addCell(row, text) {
    // 表の行に、マスを1つ足す。空のときは「-」
    const cell = document.createElement("td");
    if (text === null || text === undefined || text === "") {
        cell.textContent = "-";
    } else {
        cell.textContent = text;
    }
    row.appendChild(cell);
    return cell;
}

function powerText(power) {
    if (power === true) return "ON";
    if (power === false) return "OFF";
    return "不明"; // まだ一度も送っていない
}

function directionLabel(name) {
    // "UP_LEFT" → "左上"(方向の図と同じ名前)
    for (const direction of DIRECTIONS) {
        if (direction.name === name) return direction.label;
    }
    return name;
}

function findAppliance(appliances, device) {
    // コンボの家電(LIGHTなど)から、名前と指差しの方向を探す
    for (const appliance of appliances) {
        if (appliance.device === device) return appliance;
    }
    return null;
}

function showHome(home) {
    // ---- 家電の状態 ----
    const deviceTable = document.getElementById("device-table");
    deviceTable.textContent = "";

    for (const device of home.devices) {
        const row = document.createElement("tr");
        // ECHONETのCSVには日本語の名前がないので、家電マップに同じ機器があればその名前を使う
        const appliance = findAppliance(home.appliances, device.device);
        if (appliance === null) {
            addCell(row, device.display_name);
        } else {
            addCell(row, appliance.display_name);
        }
        const powerCell = addCell(row, powerText(device.power));
        if (device.power === true) powerCell.className = "power-on";
        addCell(row, device.detail);
        deviceTable.appendChild(row);
    }

    // ---- コンボ一覧 ----
    const comboTable = document.getElementById("combo-table");
    comboTable.textContent = "";

    for (const combo of home.combos) {
        const appliance = findAppliance(home.appliances, combo.appliance);
        const row = document.createElement("tr");
        row.dataset.device = combo.appliance; // コンボ中の家電に色をつけるときに使う

        if (appliance === null) {
            addCell(row, combo.appliance);
            addCell(row, null);
        } else {
            addCell(row, appliance.display_name);
            addCell(row, directionLabel(appliance.abstract));
        }
        addCell(row, combo.gestures.join(" → "));
        addCell(row, combo.action);
        comboTable.appendChild(row);
    }
}

function highlightComboRows(combo) {
    // コンボ中の家電の行に色をつける(状態は0.5秒ごとに届くので、ここで毎回つけ直す)
    let selected = null;
    if (combo !== undefined && combo.active) {
        selected = combo.appliance;
    }
    document.querySelectorAll("#combo-table tr").forEach((row) => {
        row.classList.toggle("selected", row.dataset.device === selected);
    });
}

async function updateHome() {
    try {
        const res = await fetch("/api/home");
        const home = await res.json();

        const homeText = JSON.stringify(home);
        if (homeText === lastHomeText) return;
        lastHomeText = homeText;

        // 起動直後でまだ届いていないときは空の{}なので、表を作らない
        if (home.devices === undefined) return;
        showHome(home);
    } catch (error) {
        // 接続できないときは何もしない(上の「接続できません」で分かる)
    }
}

makeDirectionMap("direction-map");
makeDirectionMap("video-direction-map");
updateHome();
setInterval(updateHome, 1000); // 1秒ごと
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
