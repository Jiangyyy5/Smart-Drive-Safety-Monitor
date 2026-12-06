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
function updateUI(data) {
    const { system_on, driver_state, driver_message, driver_color, is_night } = data;

    // 顶栏徽章
    const badge = document.getElementById('sys-badge');
    badge.textContent = system_on ? '运行中' : '系统关闭';
    badge.className = 'sys-badge ' + (system_on ? 'on' : 'off');

    // 左侧视图
    const cam = document.getElementById('camera-view');
    const stb = document.getElementById('standby-view');
    const act = document.getElementById('active-view');
    cam.classList.add('hidden');
    stb.classList.add('hidden');
    act.classList.add('hidden');

    if (!system_on) {
        cam.classList.remove('hidden');
    } else if (driver_state === 'noface') {
        stb.classList.remove('hidden');
        if (smallEye) smallEye.resize();
    } else {
        act.classList.remove('hidden');
        updateStateView(driver_state, driver_message, driver_color);
    }

    // 夜间提醒
    const nb = document.getElementById('night-banner');
    nb.classList.toggle('hidden', !(is_night && system_on && driver_state !== 'noface'));

    // LED
    updateLED(driver_color, system_on);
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

            const lightVal = d.light_value;
            document.getElementById('light-value').textContent =
                (lightVal !== undefined && lightVal !== null) ? Number(lightVal).toFixed(1) : '--';
            document.getElementById('light-label').textContent = '%';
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
        document.getElementById('light-value').textContent = isNight ? (Math.random() * 40).toFixed(1) : (60 + Math.random() * 40).toFixed(1);
        document.getElementById('light-label').textContent = '%';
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
}

document.addEventListener('DOMContentLoaded', init);
