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
        show("top-numbers", `${status.fps} fps / CPU ${status.cpu} %`);
        show("version", status.version);
        show("idle", status.idle ? "省エネ中（人が動くと戻る）" : "全力");
        show("cpu", status.cpu === null ? null : status.cpu + " %");
        show("memory", status.memory === null ? null : status.memory + " %");
        show("cascade-mode", status.cascade_mode);
        show("hand", status.hand ? "あり" : "なし");
        show("raw-gesture", status.raw_gesture);
        show("gesture", status.gesture);
        show("angle", status.angle === null || status.angle === undefined ? null : status.angle + " 度");
        show("direction", status.direction);
        show("flip", status.flip);
        updateMovie(status.movie);
        updateView(status.view);
        updateDirectionMap("direction-map", status.direction, status.angle);
        updateDirectionMap("video-direction-map", status.direction, status.angle);
        updateCombo(status.combo);
        highlightComboRows(status.combo);
        updateActionLog(status.actions);
        updateExperiment(status.experiment);
        updateRecorder(status.record, status.experiment);
        updateGuide(status.experiment);
        document.getElementById("restart-box").hidden = !status.restart_needed;
        show("connection", "接続OK");
        document.getElementById("connection").className = "";
    } catch (error) {
        // main.pyが止まっているときなど
        show("connection", "接続できません");
        document.getElementById("connection").className = "ng";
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

// 映像の上に重ねる方向の図の表示・非表示。選んだものは、このスマホのブラウザに覚えさせる(localStorage)
//!SVG には .hidden が効かない(HTMLの要素だけのもの)ので、hidden の属性を直接付け外しする
function applyShowDirection(show) {
    const map = document.getElementById("video-direction-map");
    if (show) {
        map.removeAttribute("hidden");
    } else {
        map.setAttribute("hidden", "");
    }
}
const showDirectionCheck = document.getElementById("show-direction");
showDirectionCheck.checked = localStorage.getItem("showDirection") !== "false"; //?初めは出す
applyShowDirection(showDirectionCheck.checked);
showDirectionCheck.addEventListener("change", () => {
    localStorage.setItem("showDirection", showDirectionCheck.checked ? "true" : "false");
    applyShowDirection(showDirectionCheck.checked);
});

// 映像の大きさ(大・中・小)。選んだものは、このスマホのブラウザに覚えさせる(localStorage)
function applyVideoSize(size) {
    const box = document.getElementById("video-box");
    box.classList.toggle("size-medium", size === "medium");
    box.classList.toggle("size-small", size === "small");
}
const videoSizeSelect = document.getElementById("video-size");
videoSizeSelect.value = localStorage.getItem("videoSize") || "large";
applyVideoSize(videoSizeSelect.value);
videoSizeSelect.addEventListener("change", () => {
    localStorage.setItem("videoSize", videoSizeSelect.value);
    applyVideoSize(videoSizeSelect.value);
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
        // success：true(成功) / false(失敗) / null(録画映像なので送らなかった)
        let result = "失敗";
        item.className = "failure";
        if (record.success === null) {
            result = "送っていない";
            item.className = "not-sent";
        } else if (record.success) {
            result = "成功";
            item.className = "success";
        }
        item.textContent = `${record.time}  ${record.appliance}  ${record.action}  ${result}`;
        list.appendChild(item);
    }
}

// ---------- 家電タブ(見るだけ) ----------

let lastHomeText = ""; // 中身が変わったときだけ表を作り直す
let homeAppliances = []; // 家電マップ(課題研究タブでも、家電の名前と方向を出すのに使う)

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
    homeAppliances = home.appliances;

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

// ---------- 課題研究(実験) ----------
// 開始・中止を送るだけ。お題を出す・数えるのは main と experimentManager

const GESTURE_LABELS = {
    OPEN_HAND: "パー (OPEN_HAND)",
    FIST: "グー (FIST)",
    POINT: "指差し (POINT)",
    PEACE: "チョキ (PEACE)",
};

// お題の絵(絵文字)。自分の写真にしたいときは、ここを変えて <img> で出す
// (写真のファイルは Network/web/ に置き、webServer.py の FILES にも書く)
const GESTURE_PICTURES = {
    OPEN_HAND: "🖐️",
    FIST: "✊",
    POINT: "☝️",
    PEACE: "✌️",
};
const DIRECTION_PICTURES = {
    RIGHT: "➡️", UP_RIGHT: "↗️", UP: "⬆️", UP_LEFT: "↖️",
    LEFT: "⬅️", DOWN_LEFT: "↙️", DOWN: "⬇️", DOWN_RIGHT: "↘️",
};

function targetPicture(type, target) {
    // お題の絵。コンボは、ジェスチャーの絵を並べる
    if (target === null || target === undefined) return "";
    if (type === "gesture") return GESTURE_PICTURES[target] || "";
    if (type === "pointing") return DIRECTION_PICTURES[target] || "";
    return target.gestures.map((name) => GESTURE_PICTURES[name] || name).join(" ");
}

function itemText(id) {
    // 指示書の項目番号 → 「4.6 (2) 各ジェスチャーの認識成功率」
    if (!id) return null;
    if (guide !== null) {
        for (const item of guide.items) {
            if (item.id === id) return item.no + "　" + item.title;
        }
    }
    return id;
}

const EXPERIMENT_NOTES = {
    gesture: "お題の手を出してください。最初に確定したジェスチャーを答えにします。手が映ってから確定するまでが反応時間です。実験中は家電を操作しません。",
    pointing: "お題の方向を指差してください。手が映ってから方向が確定するまでが反応時間です。実験中は家電を操作しません。",
    combo: "お題の家電を指差して、コンボを最後まで入力してください。家電を選んでからコンボが終わるまでが反応時間です。家電は実際に動きます。",
};

function targetText(type, target) {
    // お題を画面に出す文字にする
    if (target === null || target === undefined) return "-";
    if (type === "gesture") return GESTURE_LABELS[target] || target;
    if (type === "pointing") return directionLabel(target) + " (" + target + ")";
    // コンボ：{appliance, gestures, action}
    const appliance = findAppliance(homeAppliances, target.appliance);
    const name = appliance === null ? target.appliance : appliance.display_name;
    const point = appliance === null ? "" : directionLabel(appliance.abstract) + "を指差し → ";
    return name + "：" + point + target.gestures.join(" → ");
}

function phaseText(type, phase) {
    if (phase === "WAIT_NO_HAND") return "手を下ろしてください";
    if (phase === "READY") return type === "combo" ? "家電を指差してください" : "お題の手を出してください";
    if (phase === "MEASURING") return "測っています…";
    return "-";
}

function updateExperiment(info) {
    if (!info) return;

    document.getElementById("experiment-start").disabled = info.running;
    document.getElementById("experiment-stop").disabled = !info.running;
    show("experiment-file", info.file);
    document.getElementById("angle-error-head").hidden = (info.type !== "pointing");
    show("experiment-item", itemText(info.item)); // 指示書の項目(上の「開始」から始めたときは「-」)

    const overlay = document.getElementById("video-experiment");
    if (info.running) {
        // 実験中は、上の欄を本体の値に合わせる(ページを開き直しても・別のスマホでも同じになるように)
        document.getElementById("experiment-type").value = info.type;
        document.getElementById("experiment-count").value = info.count;

        show("experiment-progress", (info.index + 1) + " / " + info.total + " 回目");
        document.getElementById("experiment-picture").textContent = targetPicture(info.type, info.target);
        show("experiment-target", targetText(info.type, info.target));
        show("experiment-message", phaseText(info.type, info.phase));

        // 映像の上にも、お題と「手を下ろしてください」などを出す
        overlay.hidden = false;
        document.getElementById("video-experiment-picture").textContent = targetPicture(info.type, info.target);
        document.getElementById("video-experiment-text").textContent =
            targetText(info.type, info.target) + "　" + phaseText(info.type, info.phase);
    } else {
        show("experiment-progress", info.total > 0 ? "終わり（" + info.summary.reduce((sum, row) => sum + row.count, 0) + " / " + info.total + " 回）" : "-");
        document.getElementById("experiment-picture").textContent = "";
        show("experiment-target", "-");
        show("experiment-message", "-");
        overlay.hidden = true;
    }

    // 1つ前の結果
    const last = info.last;
    if (last) {
        const mark = last.correct ? "○ 正解" : "× まちがい";
        const time = last.reaction_seconds === null ? "" : "　" + last.reaction_seconds + " 秒";
        show("experiment-last", "前回：" + mark + "（" + last.result + "）" + time);
    } else {
        show("experiment-last", "-");
    }

    // 結果の表(お題ごと)
    const tbody = document.getElementById("experiment-table");
    tbody.innerHTML = "";
    for (const row of info.summary) {
        const tr = document.createElement("tr");
        addCell(tr, row.target);
        addCell(tr, row.count);
        addCell(tr, row.correct);
        addCell(tr, row.rate + " %");
        addCell(tr, row.reaction === null ? "-" : row.reaction + " 秒");
        if (info.type === "pointing") {
            addCell(tr, row.angle_error === null ? "-" : row.angle_error + " 度");
        }
        tbody.appendChild(tr);
    }
}

function showExperimentNote() {
    const type = document.getElementById("experiment-type").value;
    show("experiment-note", EXPERIMENT_NOTES[type]);
}
document.getElementById("experiment-type").addEventListener("change", showExperimentNote);
showExperimentNote();

document.getElementById("experiment-start").addEventListener("click", async () => {
    const type = document.getElementById("experiment-type").value;
    const count = Number(document.getElementById("experiment-count").value);
    if (!Number.isInteger(count) || count < 1 || count > 20) {
        alert("回数は1〜20にしてください");
        return;
    }
    await postJson("/api/experiment/start", { experiment: type, count: count });
});

document.getElementById("experiment-stop").addEventListener("click", async () => {
    if (!confirm("実験を中止しますか？（ここまでの結果はCSVに残ります）")) return;
    await postJson("/api/experiment/stop", {});
});

// ---------- 録画・状態の記録 ----------

let recording = false;       // いま録画中か(ボタンを押したときに、開始か停止かを決める)
let statusLogging = false;   // いま状態を記録中か
let experimentRunning = false;

function updateRecorder(record, info) {
    if (record) {
        recording = record.recording;
        document.getElementById("record-start").disabled = recording;
        document.getElementById("record-stop").disabled = !recording;
        if (recording) {
            show("record-state", "録画中 " + formatTime(record.seconds) + "（" + record.file + "）");
        } else {
            show("record-state", record.file === null ? "-" : "前回：" + record.file);
        }
    }

    if (info && info.status_log) {
        const log = info.status_log;
        statusLogging = log.running;
        document.getElementById("status-log-start").disabled = statusLogging;
        document.getElementById("status-log-stop").disabled = !statusLogging;
        if (statusLogging) {
            show("status-log-state", "記録中 " + log.rows + "行（" + log.file + "）");
        } else {
            show("status-log-state", log.file === null ? "-" : "前回：" + log.file);
        }
    }
}

async function startRecord(name) {
    await postJson("/api/record/start", { name: name });
}

document.getElementById("record-start").addEventListener("click", () => startRecord("free"));
document.getElementById("record-stop").addEventListener("click", () => postJson("/api/record/stop", {}));
document.getElementById("status-log-start").addEventListener("click", () => postJson("/api/status_log/start", {}));
document.getElementById("status-log-stop").addEventListener("click", () => postJson("/api/status_log/stop", {}));

// ---------- 指示書(research.json) ----------
// 最初に1回だけ research.json を読んで作る。チェックは 0.5秒ごとの状態(experiment.checklist)で付け直す

let guide = null;           // research.json の中身
const checkBoxes = {};      // 項目のid → チェックボックス
const changedAt = {};       // 項目のid → 押した時刻
// 押した直後は、まだ main が保存していない古い状態が届くので、少しの間は届いた状態で上書きしない
const CHECK_WAIT_MS = 2000;

const EXPERIMENT_NAMES = { gesture: "ジェスチャー", pointing: "指差し", combo: "コンボ" };

function makeGuideButton(item, button) {
    const element = document.createElement("button");
    element.type = "button";
    element.dataset.kind = button.type; // 状態に合わせて文字を変えるときに使う

    if (button.type === "experiment") {
        element.textContent = "実験を開始（" + EXPERIMENT_NAMES[button.experiment] + "・" + button.count + "回ずつ）";
        element.addEventListener("click", async () => {
            // 上の実験の欄に入れてから開始する(何の実験をしているか、上でも分かるように)
            document.getElementById("experiment-type").value = button.experiment;
            document.getElementById("experiment-count").value = button.count;
            showExperimentNote();
            // item：ファイル名に項目番号が入る(例：20261214_160000_4.6.2_gesture.csv)
            await postJson("/api/experiment/start", { experiment: button.experiment, count: button.count, item: item.id });
            // お題は上に出るので、上まで戻る
            document.getElementById("experiment-box").scrollIntoView({ behavior: "smooth" });
        });
    } else if (button.type === "record") {
        element.addEventListener("click", () => {
            if (recording) {
                postJson("/api/record/stop", {});
            } else {
                startRecord(item.id); // ファイル名の後ろに項目の番号がつく(例：20261214_160000_4.9.4.mp4)
            }
        });
    } else if (button.type === "status_log") {
        element.addEventListener("click", () => {
            // 開始のときは item を送る(ファイル名に項目番号が入る。例：20261214_160000_4.12.1_status.csv)
            postJson(statusLogging ? "/api/status_log/stop" : "/api/status_log/start", { item: item.id });
        });
    }
    return element;
}

function makeGuideItem(item) {
    const box = document.createElement("div");
    box.className = "guide-item";

    // チェックボックスは details の外に置く(中に置くと、押したときに開いたり閉じたりしてしまう)
    const check = document.createElement("input");
    check.type = "checkbox";
    check.addEventListener("change", () => {
        changedAt[item.id] = Date.now();
        postJson("/api/check", { id: item.id, done: check.checked });
        updateGuideProgress();
    });
    checkBoxes[item.id] = check;
    box.appendChild(check);

    const details = document.createElement("details");
    const summary = document.createElement("summary");
    summary.textContent = item.no + "　" + item.title + (item.star ? " ★" : "");
    const how = document.createElement("span");
    how.className = "guide-how";
    how.textContent = item.how;
    summary.appendChild(how);
    details.appendChild(summary);

    if (item.steps.length > 0) {
        const list = document.createElement("ol");
        for (const step of item.steps) {
            const li = document.createElement("li");
            li.textContent = step;
            if (step.startsWith("！")) li.className = "guide-warning"; // 注意は色を変える
            list.appendChild(li);
        }
        details.appendChild(list);
    }

    const report = document.createElement("p");
    report.className = "guide-report";
    report.textContent = "レポートに書くもの：" + item.report;
    details.appendChild(report);

    if (item.buttons) {
        const buttons = document.createElement("div");
        buttons.className = "guide-buttons";
        for (const button of item.buttons) {
            buttons.appendChild(makeGuideButton(item, button));
        }
        details.appendChild(buttons);
    }

    box.appendChild(details);
    return box;
}

function makeGuide() {
    const area = document.getElementById("research-guide");
    area.textContent = "";

    // 共通の準備
    const prepare = document.createElement("details");
    prepare.className = "guide-group";
    prepare.open = true;
    const prepareTitle = document.createElement("summary");
    prepareTitle.textContent = "はじめに（共通の準備）";
    prepare.appendChild(prepareTitle);
    const prepareList = document.createElement("ul");
    for (const line of guide.prepare) {
        const li = document.createElement("li");
        li.textContent = line;
        prepareList.appendChild(li);
    }
    prepare.appendChild(prepareList);
    area.appendChild(prepare);

    // A・B・C・D・済 のグループごとに並べる
    for (const group of guide.groups) {
        const groupBox = document.createElement("details");
        groupBox.className = "guide-group";
        groupBox.open = group.open;

        const title = document.createElement("summary");
        title.id = "guide-group-" + group.id; // 「何個やったか」を後で書き足す
        title.textContent = group.title;
        groupBox.appendChild(title);

        const note = document.createElement("p");
        note.className = "note";
        note.textContent = group.note;
        groupBox.appendChild(note);

        for (const item of guide.items) {
            if (item.group === group.id) groupBox.appendChild(makeGuideItem(item));
        }
        area.appendChild(groupBox);
    }
}

function updateGuideProgress() {
    // グループごとに「やった数 / 全部」を見出しに出す
    if (guide === null) return;
    for (const group of guide.groups) {
        let total = 0;
        let done = 0;
        for (const item of guide.items) {
            if (item.group !== group.id) continue;
            total += 1;
            if (checkBoxes[item.id].checked) done += 1;
        }
        document.getElementById("guide-group-" + group.id).textContent = group.title + "　" + done + " / " + total;
    }
}

function updateGuide(info) {
    if (guide === null || !info) return;
    experimentRunning = info.running;

    // チェックを付け直す(押した直後のものは除く)
    const checklist = info.checklist || {};
    for (const id in checkBoxes) {
        if (changedAt[id] && Date.now() - changedAt[id] < CHECK_WAIT_MS) continue;
        checkBoxes[id].checked = (checklist[id] === true);
    }
    updateGuideProgress();

    // ボタンの文字と、押せるかどうか
    document.querySelectorAll(".guide-buttons button").forEach((button) => {
        if (button.dataset.kind === "experiment") {
            button.disabled = experimentRunning;
        } else if (button.dataset.kind === "record") {
            button.textContent = recording ? "■ 録画停止" : "● 録画開始";
        } else if (button.dataset.kind === "status_log") {
            button.textContent = statusLogging ? "記録を停止" : "状態の記録を開始";
        }
    });
}

async function loadGuide() {
    try {
        const res = await fetch("/research.json");
        guide = await res.json();
        makeGuide();
    } catch (error) {
        show("research-guide", "指示書を読み込めません");
    }
}

loadGuide();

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

    // ---- 録画映像の一覧 ----
    showMovieList(options.movies);

    // ---- 家・効果音タブ ----
    addRow(otherArea, "ECHONETの家", makeSelect("device_map_csv", options.echonet, config.echonet.device_map_csv));
    addRow(otherArea, "効果音", makeSelect("sound", options.sound, config.sound.type));

    // ---- カメラタブ ----
    // 反転は「表示」にある(変えたらすぐ送る)。選択肢だけここで入れる
    const flip = document.getElementById("view-flip");
    flip.textContent = "";
    for (const option of options.flip) {
        const item = document.createElement("option");
        item.value = option;
        item.textContent = option;
        flip.appendChild(item);
    }
    flip.value = config.camera.flip;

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

// 反転：変えたらすぐ送る(読み込んだ設定の flip だけを変えて送る。mainがすぐ反映して保存する。再起動はしない)
//!接続先などで入力中の値は送らない(それは「保存して再起動」で送る)
document.getElementById("view-flip").addEventListener("change", async (event) => {
    if (loadedSettings === null) return;
    const data = JSON.parse(JSON.stringify(loadedSettings.user_config));
    data.camera.flip = event.target.value;
    if (await postJson("/api/settings", data)) {
        loadedSettings.user_config.camera.flip = event.target.value;
    }
});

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

    if (!confirm("保存して再起動しますか？")) return;

    const message = document.getElementById("settings-message");
    const ok = await postJson("/api/settings", data);
    if (!ok) {
        message.textContent = "送信できませんでした";
        return;
    }

    // 設定のあとに再起動を送る。mainは届いた順に処理するので、保存してから再起動になる
    await postJson("/api/restart", {});
    message.textContent = "保存しました。再起動しています…";
    // 再起動ボタンと同じく、少し待ってから開き直す
    setTimeout(() => location.reload(), 5000);
});

// ---------- 録画映像 ----------
// 一覧は設定と一緒に読む(GET /api/settings の options.movies)。状態は /api/status の movie

function showMovieList(movies) {
    const select = document.getElementById("movie-select");
    const chosen = select.value; // 読み直しても、選んでいたものを残す
    select.textContent = "";

    if (movies === undefined || movies.length === 0) {
        const item = document.createElement("option");
        item.value = "";
        item.textContent = "動画がありません（user_config の movie.folder を確認）";
        select.appendChild(item);
        return;
    }

    for (const name of movies) {
        const item = document.createElement("option");
        item.value = name;
        item.textContent = name;
        select.appendChild(item);
    }
    if (movies.includes(chosen)) {
        select.value = chosen;
    }
}

let moviePaused = false; // 一時停止ボタンで、止めるか再開するかを決める

function updateMovie(movie) {
    const state = document.getElementById("movie-state");
    const pauseButton = document.getElementById("movie-pause");
    if (movie === undefined || !movie.active) {
        show("input", "カメラ");
        state.textContent = "今はカメラの映像です";
        state.className = "";
        moviePaused = false;
        pauseButton.textContent = "一時停止";
        return;
    }

    let text = `${movie.name}  ${movie.seconds} / ${movie.length} 秒`;
    if (movie.paused) text += "（一時停止）";
    if (movie.ended) text += "（最後まで来ました）";
    text += movie.send ? "  家電に送る" : "  家電には送らない";

    show("input", "録画映像：" + text);
    state.textContent = "流しています：" + text;
    state.className = "playing";
    moviePaused = movie.paused;
    pauseButton.textContent = movie.paused ? "再開" : "一時停止";

    // チェックは本体の値に合わせる(ほかのスマホで変えたときも分かるように)
    document.getElementById("movie-loop").checked = movie.loop;
    document.getElementById("movie-send").checked = movie.send;
}

document.getElementById("movie-start").addEventListener("click", async () => {
    const name = document.getElementById("movie-select").value;
    if (name === "") return;
    await postJson("/api/movie", { action: "start", name: name });
});
document.getElementById("movie-stop").addEventListener("click", async () => {
    await postJson("/api/movie", { action: "stop" });
});
document.getElementById("movie-pause").addEventListener("click", async () => {
    await postJson("/api/movie", { action: moviePaused ? "resume" : "pause" });
});
document.getElementById("movie-restart").addEventListener("click", async () => {
    await postJson("/api/movie", { action: "restart" });
});
document.getElementById("movie-refresh").addEventListener("click", async () => {
    await postJson("/api/movie", { action: "refresh" });
    setTimeout(loadSettings, 1000); // mainが一覧を作り直すのを少し待ってから読み直す
});
document.getElementById("movie-loop").addEventListener("change", async (event) => {
    await postJson("/api/movie", { action: "loop", value: event.target.checked });
});
document.getElementById("movie-send").addEventListener("change", async (event) => {
    if (event.target.checked && !confirm("録画映像でも、本物の家電に命令を送りますか？")) {
        event.target.checked = false;
        return;
    }
    await postJson("/api/movie", { action: "send", value: event.target.checked });
});

// ---------- 表示 ----------
// 3つのどれかを変えたら、3つまとめて送る(mainが今の値に合わせて、user_config に保存する)

function updateView(view) {
    // 本体の今の値に合わせる(窓が作れなかったとき・×で閉じたときも、チェックが外れる)
    if (view === undefined) return;
    document.getElementById("view-pointing").value = view.pointing;
    document.getElementById("view-draw-pointing").checked = view.draw_pointing;
    document.getElementById("view-window").checked = view.window;
    document.getElementById("view-crop").checked = view.crop;

    // 映像の下にも同じチェックがあるので、そちらも合わせる
    document.getElementById("quick-crop").checked = view.crop;
    document.getElementById("quick-draw-pointing").checked = view.draw_pointing;
    document.getElementById("quick-window").checked = view.window;
}

async function sendView() {
    await postJson("/api/view", {
        pointing: document.getElementById("view-pointing").value,
        draw_pointing: document.getElementById("view-draw-pointing").checked,
        window: document.getElementById("view-window").checked,
        crop: document.getElementById("view-crop").checked,
    });
}

document.getElementById("view-pointing").addEventListener("change", sendView);
document.getElementById("view-draw-pointing").addEventListener("change", sendView);
document.getElementById("view-window").addEventListener("change", sendView);
document.getElementById("view-crop").addEventListener("change", sendView);

// 映像の下のチェック：カメラタブの同じチェックに写してから送る(送るのは sendView の1か所だけ)
const quickPairs = [
    ["quick-crop", "view-crop"],
    ["quick-draw-pointing", "view-draw-pointing"],
    ["quick-window", "view-window"],
];
for (const [quickId, viewId] of quickPairs) {
    document.getElementById(quickId).addEventListener("change", (event) => {
        document.getElementById(viewId).checked = event.target.checked;
        sendView();
    });
}

// ---------- タブ ----------

document.querySelectorAll(".tabs button").forEach((button) => {
    button.addEventListener("click", () => {
        const name = button.dataset.tab; // data-tab="camera" → "camera"
        document.querySelectorAll(".tabs button").forEach((b) => b.classList.toggle("active", b === button));
        document.querySelectorAll(".tab-page").forEach((page) => {
            page.hidden = (page.id !== "tab-" + name);
        });
        // 課題研究タブのときは、映像を画面の上に貼り付ける(style.css の body.tab-research)
        document.body.classList.toggle("tab-research", name === "research");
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
