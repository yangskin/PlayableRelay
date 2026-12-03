(() => {
  'use strict';

  const timings = {
    A: { warning: 0.35, open: 1.6, lower: 0.6, raise: 0.6 },
    B: { warning: 0.9, open: 3, lower: 0.6, raise: 0.6 }
  };
  const canvas = document.getElementById('view');
  const context = canvas.getContext('2d');
  const status = document.getElementById('status');
  const summary = document.getElementById('summary');
  const held = new Set();
  let model = 'v1';
  let variant = 'B';
  let phase = 'idle';
  let elapsed = 0;
  let position = -1.5;
  let result = 'in-progress';
  let attempt = 1;
  let time = 0;
  let lastFrame = performance.now();
  let events = [];
  let replay = null;

  function record(type, data = {}) {
    if (!replay) events.push({ t: Math.round(time * 1000) / 1000, attempt, type, ...data });
  }

  function restart() {
    attempt++;
    phase = 'idle';
    elapsed = 0;
    position = -1.5;
    result = 'in-progress';
    held.clear();
    record('restart');
  }

  function input(action, down = true) {
    record('input', { action, down });
    if (!down) {
      held.delete(action);
      return;
    }
    if (action === 'trigger' && phase === 'idle' && position <= 0) {
      phase = 'warning';
      elapsed = 0;
      record('phase', { phase });
    } else if (action === 'restart') {
      restart();
    } else if (action === 'left' || action === 'right') {
      held.add(action);
    }
  }

  function selectVariant(value) {
    variant = value;
    document.querySelector(`[name=variant][value=${value}]`).checked = true;
    record('select', { variant });
    restart();
  }

  function advance(delta) {
    const end = time + delta;
    while (replay && replay.index < replay.events.length && replay.events[replay.index].t <= end) {
      const eventTime = Math.max(time, replay.events[replay.index].t);
      simulate(eventTime - time);
      time = eventTime;
      while (replay.index < replay.events.length && replay.events[replay.index].t <= time) {
        const event = replay.events[replay.index++];
        if (event.type === 'input') input(event.action, event.down !== false);
        else if (event.type === 'select' && event.variant !== variant) selectVariant(event.variant);
        else if (event.type === 'model') model = event.model;
      }
      if (replay.index === replay.events.length) {
        replay = null;
        document.body.dataset.replay = 'done';
      }
    }
    simulate(end - time);
    time = end;
  }

  function simulate(delta) {
    if (result !== 'in-progress') return;
    const timing = timings[variant];
    const limits = { warning: timing.warning, lowering: timing.lower, open: timing.open, raising: timing.raise };
    const next = { warning: 'lowering', lowering: 'open', open: 'raising', raising: 'idle' };
    if (phase in limits) {
      elapsed += delta;
      while (phase in limits && elapsed >= limits[phase]) {
        elapsed -= limits[phase];
        phase = next[phase];
        record('phase', { phase });
      }
    }
    const direction = Number(held.has('right')) - Number(held.has('left'));
    position = Math.max(-1.5, Math.min(7, position + direction * delta * 4.6));
    if (position > 0 && position < 6.5 && phase !== 'open') {
      result = 'failed';
      held.clear();
      record('result', { result, phase });
    } else if (position >= 6.5) {
      result = 'success';
      held.clear();
      record('result', { result });
    }
  }

  function draw() {
    document.body.dataset.result = result;
    document.body.dataset.position = String(position);
    document.body.dataset.variant = variant;
    document.body.dataset.model = model;
    document.querySelector('[name=variant][value=' + variant + ']').checked = true;
    document.getElementById('model').value = model;
    context.clearRect(0, 0, 900, 440);
    context.fillStyle = '#203c49'; context.fillRect(0, 0, 900, 440);
    context.fillStyle = '#d4c7a0'; context.fillRect(0, 322, 260, 118); context.fillRect(720, 322, 180, 118);
    context.fillStyle = '#2d7383'; context.fillRect(260, 322, 460, 118);
    context.fillStyle = '#80a5a4'; context.fillRect(270, 370, 440, 4);
    context.fillStyle = '#83967e'; context.fillRect(725, 240, 7, 82);
    context.fillStyle = '#f1c56e'; context.beginPath(); context.moveTo(732, 240); context.lineTo(770, 255); context.lineTo(732, 270); context.fill();
    let angle = -Math.PI / 2;
    if (phase === 'lowering') angle *= 1 - Math.min(1, elapsed / timings[variant].lower);
    else if (phase === 'open') angle = 0;
    else if (phase === 'raising') angle *= Math.min(1, elapsed / timings[variant].raise);
    context.save(); context.translate(260, 322); context.rotate(angle);
    for (const part of window.bridgeModels[model]) {
      context.fillStyle = model === 'v2' ? (part.material === 0 ? '#8e9085' : '#c2a45b') : (part.material === 0 ? '#b67944' : '#63717a');
      for (let i = 0; i < part.indices.length; i += 3) {
        context.beginPath();
        for (let j = 0; j < 3; j++) {
          const index = part.indices[i + j] * 3;
          const x = part.vertices[index] * 460 / 6 + part.vertices[index + 2] * 7;
          const y = -part.vertices[index + 1] * 460 / 6 + part.vertices[index + 2] * 3;
          if (j === 0) context.moveTo(x, y); else context.lineTo(x, y);
        }
        context.closePath(); context.fill();
      }
    }
    context.restore();
    const playerX = 260 + position * 460 / 6;
    context.fillStyle = '#f4d56e'; context.beginPath(); context.arc(playerX, 278, 13, 0, Math.PI * 2); context.fill();
    context.fillStyle = '#e6e8da'; context.fillRect(playerX - 10, 291, 20, 31);
    context.fillStyle = '#e9c783'; context.fillRect(155, 290, 30, 32);
    context.fillStyle = '#243541'; context.font = 'bold 17px system-ui'; context.fillText('E', 164, 312);
    context.fillStyle = '#fff'; context.font = '20px system-ui'; context.fillText('起点', 35, 355); context.fillText('终点', 790, 355);
    const messages = { idle: '靠近机关，按 E 开始。', warning: '预警中：准备过桥。', lowering: '桥正在下放，等它放平。', open: '桥已放平，快过桥！', raising: '桥正在抬起！' };
    const message = result === 'failed' ? '失败：桥未放平或已经抬起。按 R 重试。' : result === 'success' ? '通关！已到达对岸。可切换方案继续比较。' : messages[phase];
    if (status.textContent !== message) status.textContent = message;
    summary.textContent = `当前 ${variant} · 第 ${attempt} 次 · ${result === 'success' ? '通关' : result === 'failed' ? '失败' : '进行中'}`;
  }

  function tick(now) {
    const delta = Math.min((now - lastFrame) / 1000, 0.05);
    lastFrame = now;
    advance(delta);
    draw();
    requestAnimationFrame(tick);
  }

  document.getElementById('model').addEventListener('change', event => {
    model = event.target.value;
    record('model', { model });
    draw();
  });
  document.getElementById('replay').onclick = () => document.getElementById('import').click();
  document.getElementById('import').onchange = async event => {
    try {
      const data = JSON.parse(await event.target.files[0].text());
      if (data.schema !== 'playablerelay.drawbridge.choice.v1' || !Array.isArray(data.events)) throw Error('不支持的记录');
      variant = 'B'; model = 'v1'; phase = 'idle'; elapsed = 0; position = -1.5;
      held.clear(); result = 'in-progress'; attempt = 1; time = 0;
      document.body.dataset.replay = 'running';
      replay = { events: data.events, index: 0 };
      document.querySelector('[name=variant][value=B]').checked = true;
    } catch (error) {
      status.textContent = '无法读取记录：' + error.message;
    }
    event.target.value = '';
  };
  const keys = { a: 'left', arrowleft: 'left', d: 'right', arrowright: 'right', e: 'trigger', r: 'restart' };
  window.addEventListener('keydown', event => {
    const action = keys[event.key.toLowerCase()];
    if (!action || event.repeat) return;
    event.preventDefault(); input(action);
  });
  window.addEventListener('keyup', event => {
    const action = keys[event.key.toLowerCase()];
    if (action) { event.preventDefault(); input(action, false); }
  });
  window.addEventListener('blur', () => held.clear());
  for (const action of ['left', 'right']) {
    const button = document.getElementById(action);
    button.addEventListener('pointerdown', event => { button.setPointerCapture(event.pointerId); input(action); });
    button.addEventListener('pointerup', () => input(action, false));
    button.addEventListener('pointercancel', () => input(action, false));
  }
  document.getElementById('trigger').onclick = () => input('trigger');
  document.getElementById('reset').onclick = () => input('restart');
  document.querySelectorAll('[name=variant]').forEach(element => element.addEventListener('change', () => selectVariant(element.value)));
  document.getElementById('export').onclick = () => {
    record('export');
    const data = { schema: 'playablerelay.drawbridge.choice.v1', createdUtc: new Date().toISOString(), selected: variant, model,
      recommendation: 'B', recommendationStatus: 'automated-comparison', parameters: timings, result, finalPositionMeters: position, events };
    const link = document.createElement('a');
    link.href = URL.createObjectURL(new Blob([JSON.stringify(data, null, 2)], { type: 'application/json' }));
    link.download = 'drawbridge-choice.json'; link.click();
    setTimeout(() => URL.revokeObjectURL(link.href), 1000);
  };
  record('select', { variant });
  draw();
  requestAnimationFrame(tick);
})();
