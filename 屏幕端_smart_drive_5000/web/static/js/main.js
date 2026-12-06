/**
 * 智能驾驶安全监测系统 — 显示屏逻辑
 *
 * 状态机:
 *   未连接 → 全屏眼睛动画 + "系统初始化中..."
 *   10秒后无后端 → 自动演示循环
 *   后端上线 → 无缝切换真实数据
 *
 *   已连接:
 *     OFF   → 摄像头 LIVE FEED
 *     NOFACE→ 小眼睛动画
 *     其他   → 驾驶状态指示
 */

// ==================== 1. 眼睛动画引擎 ====================
function createEyeAnimation(canvasId) {
    const cv = document.getElementById(canvasId);
    if (!cv) return null;
    const ctx = cv.getContext('2d');
    let S = 0, running = true;
    let blink = 0, blinkTarget = 0, nextBlink = 1.5, doubleBlink = false;
    let gaze = { x: 0, y: 0 }, gazeTo = { x: 0, y: 0 }, nextSaccade = 1.0;

    function rand(a, b) { return a + Math.random() * (b - a); }

    function resize() {
        const dpr = window.devicePixelRatio || 1;
        const wrapper = cv.parentElement;
        let side;
        if (wrapper && (wrapper.classList.contains('eye-box') || wrapper.classList.contains('fullscreen-eye'))) {
            side = Math.min(wrapper.clientWidth, wrapper.clientHeight);
        } else {
            side = Math.min(window.innerWidth, window.innerHeight);
        }
        S = side;
        cv.width  = side * dpr;
        cv.height = side * dpr;
        cv.style.width  = side + 'px';
        cv.style.height = side + 'px';
        ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
    }

    function update(dt) {
        nextBlink -= dt;
        if (nextBlink <= 0) {
            blinkTarget = 1; doubleBlink = Math.random() < 0.3;
            nextBlink = rand(2.0, 5.0);
        }
        const speed = blinkTarget === 1 ? 18 : 11;
        blink += (blinkTarget - blink) * Math.min(1, speed * dt);
        if (blinkTarget === 1 && blink > 0.9) {
            blinkTarget = 0;
            if (doubleBlink) { doubleBlink = false; nextBlink = 0.14; }
        }
        nextSaccade -= dt;
        if (nextSaccade <= 0) {
            const r = Math.sqrt(Math.random()) * 0.9;
            const a = Math.random() * Math.PI * 2;
            gazeTo.x = Math.cos(a) * r; gazeTo.y = Math.sin(a) * r * 0.8;
            nextSaccade = rand(0.9, 3.2);
        }
        gaze.x += (gazeTo.x - gaze.x) * Math.min(1, 13 * dt);
        gaze.y += (gazeTo.y - gaze.y) * Math.min(1, 13 * dt);
    }

    function drawEye(cx, cy, R) {
        const open = 1 - blink, ew = R, eh = R * (0.15 + 0.85 * open);
        ctx.save();
        ctx.beginPath(); ctx.ellipse(cx, cy, ew, eh, 0, 0, Math.PI * 2);
        ctx.fillStyle = '#ffffff'; ctx.fill();
        ctx.lineWidth = R * 0.09; ctx.strokeStyle = '#1a1030'; ctx.stroke();
        ctx.beginPath(); ctx.ellipse(cx, cy, ew - R * 0.045, eh - R * 0.045, 0, 0, Math.PI * 2); ctx.clip();
        if (open > 0.12) {
            const px = cx + gaze.x * R * 0.42, py = cy + gaze.y * R * 0.42, pr = R * 0.55;
            const iris = ctx.createRadialGradient(px, py, pr * 0.2, px, py, pr);
            iris.addColorStop(0, '#5ec8ff'); iris.addColorStop(0.6, '#2b83d8'); iris.addColorStop(1, '#16407a');
            ctx.beginPath(); ctx.arc(px, py, pr, 0, Math.PI * 2); ctx.fillStyle = iris; ctx.fill();
            ctx.beginPath(); ctx.arc(px, py, pr * 0.62, 0, Math.PI * 2); ctx.fillStyle = '#141018'; ctx.fill();
            ctx.beginPath(); ctx.arc(px - pr * 0.28, py - pr * 0.34, pr * 0.24, 0, Math.PI * 2);
            ctx.fillStyle = 'rgba(255,255,255,0.95)'; ctx.fill();
            ctx.beginPath(); ctx.arc(px + pr * 0.22, py + pr * 0.18, pr * 0.12, 0, Math.PI * 2);
            ctx.fillStyle = 'rgba(255,255,255,0.7)'; ctx.fill();
        }
        ctx.restore();
        if (blink > 0.02) {
            const lid = eh * 2 * blink;
            ctx.save();
            ctx.beginPath(); ctx.ellipse(cx, cy, ew + R * 0.06, eh + R * 0.06, 0, 0, Math.PI * 2); ctx.clip();
            ctx.fillStyle = '#0c0f14';
            ctx.fillRect(cx - ew - R * 0.1, cy - eh - R * 0.1, (ew + R * 0.1) * 2, lid);
            ctx.restore();
            if (blink > 0.85) {
                ctx.beginPath(); ctx.moveTo(cx - ew * 0.85, cy);
                ctx.quadraticCurveTo(cx, cy + R * 0.12, cx + ew * 0.85, cy);
                ctx.lineWidth = R * 0.09; ctx.strokeStyle = '#1a1030'; ctx.lineCap = 'round'; ctx.stroke();
            }
        }
    }

    function draw() {
        if (!running) return;
        ctx.clearRect(0, 0, S, S);
        const bg = ctx.createRadialGradient(S / 2, S / 2, 0, S / 2, S / 2, S * 0.7);
        bg.addColorStop(0, '#141a2e'); bg.addColorStop(1, '#070a12');
        ctx.fillStyle = bg; ctx.fillRect(0, 0, S, S);
        const R = S * 0.2, gap = S * 0.26, cy = S * 0.5;
        drawEye(S / 2 - gap, cy, R);
        drawEye(S / 2 + gap, cy, R);
    }

    let last = performance.now();
    function loop(now) {
        if (!running) return;
        const dt = Math.min(0.05, (now - last) / 1000);
        last = now; update(dt); draw();
        requestAnimationFrame(loop);
    }
    resize(); requestAnimationFrame(loop);
    window.addEventListener('resize', resize);

    function look(e) {
        const x = (e.touches ? e.touches[0].clientX : e.clientX);
        const y = (e.touches ? e.touches[0].clientY : e.clientY);
        gazeTo.x = Math.max(-1, Math.min(1, (x - window.innerWidth / 2) / (S * 0.3)));
        gazeTo.y = Math.max(-1, Math.min(1, (y - window.innerHeight / 2) / (S * 0.3)));
        nextSaccade = rand(1.5, 3);
    }
    window.addEventListener('mousemove', look);
    window.addEventListener('touchmove', look);

    return { resize, stop() { running = false; } };
}

const fullEye = createEyeAnimation('eye-canvas');
const smallEye = createEyeAnimation('eye-canvas-small');

// ==================== 2. 全局状态 ====================
let isConnected = false;
let lastAlarmId = null;

// ==================== 3. 后端轮询 ====================
function onConnected(data) {
    if (!isConnected) {
        document.getElementById('disconnected-view').classList.add('hidden');
        document.getElementById('connected-view').classList.remove('hidden');
        if (fullEye) fullEye.stop();
        isConnected = true;
        setConnStatus(true);
    }
    updateUI(data);
    fetch('/api/alarms/latest')
        .then(r => r.json())
        .then(d => {
            if (d.has_alarm && d.alarm && d.alarm.timestamp !== lastAlarmId) {
                lastAlarmId = d.alarm.timestamp;
                showAlarm(d.alarm);
            }
        }).catch(() => {});
}

// ==================== 4. UI ====================
// 驾驶状态 -> 视频角标文字 + 颜色
const CAM_STATUS = {
    neutral:     ['正常驾驶', '#2ef27a'],
    noface:      ['正常驾驶', '#2ef27a'],
    distraction: ['分心驾驶', '#f5c842'],
    cellphone:   ['危险行为', '#f97a3a'],
    microsleep:  ['疲劳 / 微睡', '#ff4050'],
    off:         ['系统关闭', '#7a9ab8'],
};

function updateUI(data) {
    const { system_on, driver_state, driver_color } = data;

    // 顶栏徽章
    const badge = document.getElementById('sys-badge');
    badge.textContent = system_on ? '运行中' : '系统关闭';
    badge.className = 'sys-badge ' + (system_on ? 'on' : 'off');

    // ★ 始终显示实时视频(带检测框),不再用眼睛/图标盖住画面 ★
    document.getElementById('camera-view').classList.remove('hidden');
    document.getElementById('standby-view').classList.add('hidden');
    document.getElementById('active-view').classList.add('hidden');

    // 视频左上角状态角标
    const el = document.getElementById('cam-status');
    if (el) {
        if (!system_on) {
            el.textContent = '系统关闭'; el.style.color = '#7a9ab8'; el.style.borderColor = '#7a9ab8';
        } else {
            const [txt, col] = CAM_STATUS[driver_state] || ['未知', '#7a9ab8'];
            el.textContent = txt; el.style.color = col; el.style.borderColor = col;
        }
    }

    // 夜间提醒
    const nb = document.getElementById('night-banner');
    if (nb) nb.classList.add('hidden');

    // LED
    updateLED(driver_color, system_on);

    // 评分历史 + 详情界面切换(物理按钮)
    pushHist('score', data.driving_score);
    currentView = data.current_view || 'dashboard';
    applyView(currentView);
}

// ==================== 详情界面 + 实时曲线 ====================
let currentView = 'dashboard';
const HIST_LEN = 60;
const HIST = { score: [], temp: [], hum: [], co2: [], light: [] };
function svgIcon(paths, color) {
    return '<svg width="26" height="26" viewBox="0 0 24 24" fill="none" stroke="' + color +
        '" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">' + paths + '</svg>';
}
const ICONS = {
    score: '<path d="M12 22s8-4 8-10V5l-8-3-8 3v7c0 6 8 10 8 10z"/><polyline points="9 12 11 14 15 10"/>',
    temp:  '<path d="M14 14.76V3.5a2.5 2.5 0 0 0-5 0v11.26a4.5 4.5 0 1 0 5 0z"/>',
    hum:   '<path d="M12 2.69l5.66 5.66a8 8 0 1 1-11.31 0z"/>',
    co2:   '<path d="M18 10h-1.26A8 8 0 1 0 9 20h9a5 5 0 0 0 0-10z"/>',
    light: '<circle cx="12" cy="12" r="4"/><path d="M12 2v2M12 20v2M4.93 4.93l1.41 1.41M17.66 17.66l1.41 1.41M2 12h2M20 12h2M4.93 19.07l1.41-1.41M17.66 6.34l1.41-1.41"/>',
};
const VIEW_META = {
    score:    { title: '驾驶评分', unit: '分',  color: '#2ef27a', key: 'score', icon: 'score', min: 0, max: 100, dec: 0 },
    temp:     { title: '温度',     unit: '°C',  color: '#f97a3a', key: 'temp',  icon: 'temp',  dec: 1 },
    humidity: { title: '湿度',     unit: '%',   color: '#5cb8ff', key: 'hum',   icon: 'hum',   dec: 1 },
    co2:      { title: 'CO₂ 浓度', unit: 'PPM', color: '#a0d0f0', key: 'co2',   icon: 'co2',   dec: 0 },
    light:    { title: '光照强度', unit: '',    color: '#f5c842', key: 'light', icon: 'light', dec: 0 },
};

function pushHist(k, v) {
    v = Number(v);
    if (v === null || isNaN(v)) return;
    const a = HIST[k]; a.push(v); if (a.length > HIST_LEN) a.shift();
}

function applyView(view) {
    const main = document.querySelector('.main-area');
    const det = document.getElementById('detail-view');
    if (!main || !det) return;
    if (view && VIEW_META[view]) {
        main.classList.add('hidden'); det.classList.remove('hidden');
        renderDetail(view);
    } else {
        det.classList.add('hidden'); main.classList.remove('hidden');
    }
}

function tickDetail() {
    const det = document.getElementById('detail-view');
    if (det && !det.classList.contains('hidden') && VIEW_META[currentView]) renderDetail(currentView);
}

function renderDetail(view) {
    const m = VIEW_META[view];
    const arr = HIST[m.key];
    document.getElementById('detail-icon').innerHTML = svgIcon(ICONS[m.icon], m.color);
    document.getElementById('detail-title').textContent = m.title;
    document.getElementById('detail-unit').textContent = m.unit;
    const numEl = document.getElementById('detail-num');
    const cur = arr.length ? arr[arr.length - 1] : null;
    numEl.textContent = (cur == null) ? '--' : cur.toFixed(m.dec);
    numEl.style.color = m.color;
    // 最高/最低/平均
    const fmt = v => (v == null || isNaN(v)) ? '--' : v.toFixed(m.dec);
    if (arr.length) {
        const mx = Math.max.apply(null, arr), mn = Math.min.apply(null, arr);
        const avg = arr.reduce((a, b) => a + b, 0) / arr.length;
        document.getElementById('stat-max').textContent = fmt(mx);
        document.getElementById('stat-min').textContent = fmt(mn);
        document.getElementById('stat-avg').textContent = fmt(avg);
    } else {
        document.getElementById('stat-max').textContent = '--';
        document.getElementById('stat-min').textContent = '--';
        document.getElementById('stat-avg').textContent = '--';
    }
    drawChart(document.getElementById('detail-chart'), arr, m.color, m.min, m.max, m.dec);
}

function drawChart(canvas, data, color, minV, maxV, dec) {
    const ctx = canvas.getContext('2d');
    const w = canvas.width = canvas.clientWidth;
    const h = canvas.height = canvas.clientHeight;
    const padL = 44, padR = 8, padT = 8, padB = 6;       // 左侧留刻度
    const gw = w - padL - padR, gh = h - padT - padB;
    ctx.clearRect(0, 0, w, h);

    let mn = minV, mx = maxV;
    if (mn == null || mx == null) {
        if (!data || !data.length) { mn = 0; mx = 1; }
        else {
            mn = Math.min.apply(null, data); mx = Math.max.apply(null, data);
            if (mn === mx) { mn -= 1; mx += 1; }
            const pad = (mx - mn) * 0.15; mn -= pad; mx += pad;
        }
    }

    // 网格 + y 轴刻度
    ctx.strokeStyle = 'rgba(80,160,240,0.12)';
    ctx.fillStyle = 'rgba(160,190,220,0.6)';
    ctx.lineWidth = 1;
    ctx.font = '11px sans-serif'; ctx.textAlign = 'right'; ctx.textBaseline = 'middle';
    for (let i = 0; i <= 4; i++) {
        const y = padT + gh * i / 4;
        ctx.beginPath(); ctx.moveTo(padL, y); ctx.lineTo(w - padR, y); ctx.stroke();
        const val = mx - (mx - mn) * i / 4;
        ctx.fillText(val.toFixed(dec || 0), padL - 6, y);
    }
    if (!data || data.length < 2) return;

    const X = i => padL + gw * i / (HIST_LEN - 1);
    const Y = v => padT + gh - (v - mn) / (mx - mn) * gh;
    const off = HIST_LEN - data.length;

    // 渐变填充
    const grad = ctx.createLinearGradient(0, padT, 0, padT + gh);
    grad.addColorStop(0, color + '55'); grad.addColorStop(1, color + '05');
    ctx.beginPath();
    data.forEach((v, i) => { const x = X(i + off), y = Y(v); i ? ctx.lineTo(x, y) : ctx.moveTo(x, y); });
    ctx.lineTo(X(data.length - 1 + off), padT + gh); ctx.lineTo(X(off), padT + gh); ctx.closePath();
    ctx.fillStyle = grad; ctx.fill();

    // 折线
    ctx.strokeStyle = color; ctx.lineWidth = 2.2; ctx.beginPath();
    data.forEach((v, i) => { const x = X(i + off), y = Y(v); i ? ctx.lineTo(x, y) : ctx.moveTo(x, y); });
    ctx.stroke();

    // 最新点高亮
    const lx = X(HIST_LEN - 1), ly = Y(data[data.length - 1]);
    ctx.beginPath(); ctx.arc(lx, ly, 4, 0, Math.PI * 2); ctx.fillStyle = color; ctx.fill();
    ctx.beginPath(); ctx.arc(lx, ly, 7, 0, Math.PI * 2); ctx.strokeStyle = color + '66'; ctx.lineWidth = 2; ctx.stroke();
}

function updateStateView(state, msg, color) {
    const states = {
        'neutral':     { icon: '✅', title: '正常驾驶' },
        'distraction': { icon: '⚠️', title: '分心驾驶' },
        'cellphone':   { icon: '📱', title: '使用手机' },
        'microsleep':  { icon: '🔴', title: '疲劳 / 微睡' },
    };
    const c = states[state] || { icon: '👀', title: '未知' };
    document.getElementById('state-icon').textContent = c.icon;
    document.getElementById('state-title').textContent = c.title;
    document.getElementById('state-msg').textContent = msg || '';
}

function updateLED(color, sysOn) {
    const dot = document.getElementById('led-dot');
    const txt = document.getElementById('led-text');
    dot.className = 'led-dot';
    if (!sysOn || !color || color === 'None') {
        dot.classList.add('off'); txt.textContent = '熄灭'; return;
    }
    const h = color.replace('#', '').toUpperCase();
    if (h === 'FFFFFF')      { dot.classList.add('white');  txt.textContent = '白色'; }
    else if (h === '00FF00') { dot.classList.add('green');  txt.textContent = '绿色'; }
    else if (h.startsWith('FF')) { dot.classList.add('yellow'); txt.textContent = '黄色'; }
    else if (h === 'FF0000') { dot.classList.add('red');    txt.textContent = '红色'; }
}

// ==================== 5. 传感器 ====================
function pollSensors() {
    fetch('/api/sensors')
        .then(r => r.json())
        .then(d => {
            document.getElementById('temp-value').textContent  = d.temperature ? d.temperature.toFixed(1) : '--';
            document.getElementById('hum-value').textContent   = d.humidity    ? d.humidity.toFixed(1)    : '--';
            const co2El = document.getElementById('co2-value');
            const co2Val = d.co2 || 0;
            co2El.textContent = d.co2 || '--';
            // CO2 动态颜色：<800 正常蓝，800-1500 警告黄，>1500 危险红
            if (co2Val > 1500)      co2El.style.color = '#ff4050';
            else if (co2Val > 800)  co2El.style.color = '#f5c842';
            else                    co2El.style.color = '#4da8ff';

            document.getElementById('light-value').textContent = d.light_value !== undefined ? d.light_value : '--';
            document.getElementById('light-label').textContent = d.is_night ? '夜间' : '白天';

            // 写入历史(供详情曲线图)
            pushHist('temp', d.temperature);
            pushHist('hum', d.humidity);
            pushHist('co2', d.co2);
            pushHist('light', d.light_value);
        }).catch(() => {});
}

// ==================== 6. 报警弹窗 ====================
function showAlarm(alarm) {
    document.getElementById('alarm-msg').textContent = alarm.message || '';
    document.getElementById('alarm-temp').textContent = alarm.temperature ? alarm.temperature.toFixed(1) : '--';
    document.getElementById('alarm-hum').textContent  = alarm.humidity    ? alarm.humidity.toFixed(1)    : '--';
    document.getElementById('alarm-co2').textContent  = alarm.co2         || '--';
    document.getElementById('alarm-overlay').classList.remove('hidden');
}
function dismissAlarm() {
    document.getElementById('alarm-overlay').classList.add('hidden');
}

// ==================== 7. 连接状态 + 时钟 ====================
function setConnStatus(ok) {
    const el = document.getElementById('conn-status');
    el.textContent = ok ? '已连接' : '连接断开';
    el.style.color = ok ? 'var(--green)' : 'var(--yellow)';
}
function updateClock() {
    document.getElementById('clock').textContent =
        new Date().toLocaleString('zh-CN', {
            year: 'numeric', month: '2-digit', day: '2-digit',
            hour: '2-digit', minute: '2-digit', second: '2-digit',
        });
}

// ==================== 8. 演示模式 ====================
const DEMO_WAIT = 10;
const DEMO_STATES = [
    [false, 'off',         '',                    null,       false, 3],
    [true,  'noface',      '',                    '#FFFFFF',  false, 3],
    [true,  'neutral',     '正常驾驶，请保持安全车速',       '#00FF00',  false, 5],
    [true,  'distraction', '检测到分心驾驶，请集中注意力',   '#FFFF00',  false, 4],
    [true,  'cellphone',   '检测到使用手机，请勿使用手机',   '#FF7800',  false, 4],
    [true,  'microsleep',  '检测到疲劳/微睡，请立即休息',   '#FF0000',  true,  5],
];

let demoActive = false, demoIndex = 0, demoTimer = null;

function startDemo() {
    if (isConnected || demoActive) return;
    demoActive = true;
    document.getElementById('disconnected-view').classList.add('hidden');
    document.getElementById('connected-view').classList.remove('hidden');
    if (fullEye) fullEye.stop();
    isConnected = true;
    setConnStatus(true);

    function tick() {
        const s = DEMO_STATES[demoIndex % DEMO_STATES.length];
        const [system_on, state, msg, color, isNight] = s;
        updateUI({ system_on, driver_state: state, driver_message: msg, driver_color: color, is_night: isNight });
        document.getElementById('temp-value').textContent  = (25 + Math.random() * 5).toFixed(1);
        document.getElementById('hum-value').textContent   = (48 + Math.random() * 18).toFixed(1);
        document.getElementById('co2-value').textContent   = Math.floor(380 + Math.random() * 350);
        document.getElementById('light-value').textContent = isNight ? Math.floor(Math.random() * 80) : Math.floor(120 + Math.random() * 135);
        document.getElementById('light-label').textContent = isNight ? '夜间' : '白天';
        demoIndex++;
        demoTimer = setTimeout(tick, (s[5] || 3) * 1000);
    }
    tick();
}

// ==================== 9. 启动 ====================
function init() {
    updateClock();
    setInterval(updateClock, 1000);

    let cd = DEMO_WAIT;
    const hint = document.querySelector('.disconnected-hint');
    if (hint) hint.textContent = '系统初始化中... ' + cd + 's';
    const cdTimer = setInterval(() => {
        cd--;
        if (hint && cd > 0) hint.textContent = '系统初始化中... ' + cd + 's';
        else if (hint) hint.textContent = '系统初始化中...';
    }, 1000);

    let pollCount = 0;
    setInterval(() => {
        pollCount++;
        fetch('/api/status')
            .then(r => r.ok ? r.json() : Promise.reject())
            .then(data => {
                if (demoActive) { clearTimeout(demoTimer); demoActive = false; }
                clearInterval(cdTimer);
                onConnected(data);
            })
            .catch(() => {
                if (!demoActive && pollCount >= DEMO_WAIT) {
                    clearInterval(cdTimer);
                    if (hint) hint.textContent = '系统初始化中...';
                    startDemo();
                }
            });
    }, 1000);

    setInterval(pollSensors, 2000);
    setInterval(tickDetail, 1000);   // 详情界面曲线实时刷新
}

document.addEventListener('DOMContentLoaded', init);
