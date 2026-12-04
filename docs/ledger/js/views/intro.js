// 「30 秒認識記帳本」解說動畫（#intro）。
// 做法和 Claude Motion 一樣是「用程式碼寫動畫」：整段動畫由時間 t（秒）決定，
// render(t) 依時間算出每個元素的樣子，所以可以播放、暫停、拖動，也可以一格一格匯出成影片。
import { goBack } from '../router.js';
import { subHeader } from './components.js';

export const DURATION = 31;

const clamp = (x, a = 0, b = 1) => Math.min(b, Math.max(a, x));
const ease = (x) => 1 - (1 - x) ** 3;
/** t 在 a～b 之間時的進度（0～1，帶緩動） */
const span = (t, a, b) => ease(clamp((t - a) / (b - a)));
/** 場景淡入淡出：a～b 之間顯示 */
const sceneAlpha = (t, a, b) => Math.min(span(t, a, a + 0.4), 1 - span(t, b - 0.4, b));
const money = (n) => `$${Math.round(n).toLocaleString('en-US')}`;

const SCENES = [
  { from: 0, to: 3.6 },
  { from: 3.4, to: 10.6 },
  { from: 10.4, to: 17.2 },
  { from: 17, to: 22.2 },
  { from: 22, to: 27.2 },
  { from: 27, to: DURATION },
];

const KEYS = ['7', '8', '9', '⌫', '4', '5', '6', '+', '1', '2', '3', '−', '00', '0', 'C', '儲存'];
const TYPED = ['1', '2', '0', '+', '3', '5'];
const typeAt = (i) => 4.6 + i * 0.38;

export function stageHtml() {
  return `
    <div class="iv-stage" data-stage>
      <div class="iv-scene" data-s="0">
        <div class="iv-logo" data-e="logo">
          <svg viewBox="0 0 512 512" aria-hidden="true"><rect width="512" height="512" rx="110" fill="#4f46e5"/>
            <path d="M166 128h180a14 14 0 0 1 14 14v242l-28-20-28 20-28-20-28 20-28-20-28 20-28-20-28 20V142a14 14 0 0 1 14-14z" fill="#fff"/>
            <path d="M196 196h120M196 244h120M196 292h72" stroke="#4f46e5" stroke-width="18" stroke-linecap="round"/></svg>
        </div>
        <h2 class="iv-big" data-e="title">記帳本</h2>
        <p class="iv-sub" data-e="sub">簡單、免費<br>資料只存在你的手機</p>
      </div>

      <div class="iv-scene" data-s="1">
        <h3 class="iv-head">記一筆，可以直接算加減</h3>
        <div class="iv-phone">
          <div class="iv-amount">$ <b data-e="expr">0</b><small data-e="res"></small></div>
          <div class="iv-cats"><span data-e="food">🍱<i>餐飲</i></span><span>🚌<i>交通</i></span><span>🏠<i>居住</i></span><span>🎁<i>人情</i></span></div>
          <div class="iv-keys">${KEYS.map((k) => `<span data-k="${k}" class="${k === '儲存' ? 'save' : ''}">${k}</span>`).join('')}</div>
          <div class="iv-toast" data-e="saved">已儲存</div>
        </div>
      </div>

      <div class="iv-scene" data-s="2">
        <h3 class="iv-head">刷卡後，自動記帳</h3>
        <div class="iv-flow">
          ${[['💳', 'Apple Pay 感應<br>或刷卡通知'], ['⚡', 'iPhone 捷徑<br>或 Gmail'], ['☁️', '你的 Google<br>收件匣'], ['📒', '記帳本<br>自動記好、分類']]
            .map(([i, l], n) => `<div class="iv-node" data-e="node${n}"><span>${i}</span><small>${l}</small></div>${n < 3 ? `<div class="iv-arrow" data-e="arrow${n}"></div>` : ''}`)
            .join('')}
        </div>
        <div class="iv-notify" data-e="notify"><b>刷卡自動記帳</b>記入 1 筆・🍱 全家 $85</div>
      </div>

      <div class="iv-scene" data-s="3">
        <h3 class="iv-head">預算，隨時知道還能花多少</h3>
        <div class="iv-card">
          <div class="iv-row"><span>🍱 餐飲</span><b data-e="used">$0 / $10,000</b></div>
          <div class="iv-bar"><i data-e="bar"></i></div>
          <p class="iv-note" data-e="left"></p>
        </div>
        <div class="iv-toast iv-toast-warn" data-e="warn">餐飲本月已用 85%，還剩 $1,500</div>
      </div>

      <div class="iv-scene" data-s="4">
        <h3 class="iv-head">一眼看懂錢花去哪</h3>
        <div class="iv-donut" data-e="donut"><span data-e="total">$0</span></div>
        <div class="iv-bars">${[38, 62, 45, 80, 55, 70].map((h, i) => `<i data-e="b${i}" data-h="${h}"></i>`).join('')}</div>
      </div>

      <div class="iv-scene" data-s="5">
        <ul class="iv-checks">
          <li data-e="c0">✓ 資料只存在你的手機</li>
          <li data-e="c1">✓ 每天自動備份到 Google 雲端硬碟</li>
          <li data-e="c2">✓ 沒網路也能記帳</li>
        </ul>
        <div class="iv-end" data-e="end">
          <b>記帳本</b>
          <span>gary900213.github.io/claude/ledger</span>
          <small>用 Safari 打開 → 加入主畫面</small>
        </div>
      </div>
    </div>`;
}

/** 依時間 t（秒）畫出這一刻的畫面 */
export function renderAt(stage, t) {
  const $ = (name) => stage.querySelector(`[data-e="${name}"]`);
  const set = (el, alpha, dy = 0, scale = 1) => {
    el.style.opacity = alpha;
    el.style.transform = `translateY(${dy}px) scale(${scale})`;
  };

  stage.querySelectorAll('[data-s]').forEach((s) => {
    const { from, to } = SCENES[Number(s.dataset.s)];
    const a = sceneAlpha(t, from, to);
    s.style.opacity = a;
    s.style.visibility = a > 0 ? 'visible' : 'hidden';
  });

  // 1. 開場
  const lp = span(t, 0.2, 1);
  set($('logo'), lp, 0, 0.6 + 0.4 * lp);
  set($('title'), span(t, 0.7, 1.4), 16 * (1 - span(t, 0.7, 1.4)));
  set($('sub'), span(t, 1.2, 1.9), 16 * (1 - span(t, 1.2, 1.9)));

  // 2. 記帳鍵盤
  const typed = TYPED.filter((_, i) => t >= typeAt(i)).join('');
  $('expr').textContent = typed || '0';
  $('expr').classList.toggle('placeholder', !typed);
  $('res').textContent = t >= 7 ? '= $155' : '';
  stage.querySelectorAll('[data-k]').forEach((k) => {
    const i = TYPED.indexOf(k.dataset.k);
    const pressed = (i >= 0 && t >= typeAt(i) && t < typeAt(i) + 0.18) || (k.dataset.k === '儲存' && t >= 8.6 && t < 8.8);
    k.classList.toggle('on', pressed);
  });
  $('food').classList.toggle('sel', t >= 7.7);
  set($('saved'), span(t, 8.7, 9.1), 10 * (1 - span(t, 8.7, 9.1)));

  // 3. 自動記帳流程：方塊一個一個出現，箭頭長出來，最後跳出通知
  for (let n = 0; n < 4; n++) {
    const p = span(t, 11 + n * 0.8, 11.5 + n * 0.8);
    set($(`node${n}`), p, 0, 0.7 + 0.3 * p);
    if (n < 3) $(`arrow${n}`).style.setProperty('--p', span(t, 11.4 + n * 0.8, 11.8 + n * 0.8));
  }
  const np = span(t, 14.4, 14.9);
  set($('notify'), np, -30 * (1 - np));

  // 4. 預算：進度條長到 85%，超過 80% 變橘色
  const bp = span(t, 17.6, 19.4) * 0.85;
  $('bar').style.width = `${bp * 100}%`;
  $('bar').classList.toggle('warn', bp >= 0.8);
  $('used').textContent = `${money(bp * 10000)} / $10,000`;
  $('left').textContent = t >= 19.4 ? '還可以花 $1,500，接下來 12 天平均每天 $125' : '';
  set($('warn'), span(t, 19.9, 20.3), 10 * (1 - span(t, 19.9, 20.3)));

  // 5. 統計：圓環掃出、總額跳數字、長條長高
  const dp = span(t, 22.5, 24);
  $('donut').style.setProperty('--p', dp);
  $('total').textContent = money(8420 * dp);
  stage.querySelectorAll('[data-h]').forEach((b, i) => {
    b.style.height = `${Number(b.dataset.h) * span(t, 23 + i * 0.15, 24 + i * 0.15)}%`;
  });

  // 6. 結尾
  for (let i = 0; i < 3; i++) set($(`c${i}`), span(t, 27.4 + i * 0.5, 27.9 + i * 0.5), 12 * (1 - span(t, 27.4 + i * 0.5, 27.9 + i * 0.5)));
  set($('end'), span(t, 29, 29.6), 0, 0.9 + 0.1 * span(t, 29, 29.6));
}

export async function render(el) {
  el.innerHTML = `
    ${subHeader('30 秒認識記帳本')}
    <div class="iv-wrap">${stageHtml()}</div>
    <div class="iv-controls">
      <button class="btn small" type="button" data-iv="play">暫停</button>
      <input type="range" min="0" max="${DURATION}" step="0.1" value="0" data-iv="seek" aria-label="播放進度">
      <span class="iv-time" data-iv="time">0:00</span>
    </div>
    <p class="hint">想看一步一步的操作，請到 <a href="#tutorial">使用教學</a>。
      想分享給朋友？<a href="media/intro.mp4" target="_blank" rel="noopener">打開影片版（MP4）</a>，在影片上長按就能存到手機或分享。</p>`;
  el.querySelector('[data-act="back"]').addEventListener('click', () => goBack('#prefs'));

  const stage = el.querySelector('[data-stage]');
  const playBtn = el.querySelector('[data-iv=play]');
  const seek = el.querySelector('[data-iv=seek]');
  const time = el.querySelector('[data-iv=time]');
  const reduced = matchMedia('(prefers-reduced-motion: reduce)').matches;
  let t = 0;
  let playing = !reduced;
  let last = null;

  const draw = () => {
    renderAt(stage, t);
    seek.value = t;
    time.textContent = `0:${String(Math.floor(t)).padStart(2, '0')}`;
    playBtn.textContent = playing ? '暫停' : t >= DURATION ? '重播' : '播放';
  };
  const tick = (now) => {
    if (!el.isConnected) return;
    if (playing) {
      if (last !== null) t = Math.min(DURATION, t + (now - last) / 1000);
      last = now;
      if (t >= DURATION) playing = false;
      draw();
    }
    requestAnimationFrame(tick);
  };

  playBtn.addEventListener('click', () => {
    if (!playing && t >= DURATION) t = 0;
    playing = !playing;
    last = null;
    draw();
  });
  seek.addEventListener('input', () => {
    t = Number(seek.value);
    playing = false;
    draw();
  });

  // 減少動態效果：不自動播放，停在開場畫面，可以自己拖動進度
  if (reduced) t = 2;
  draw();
  requestAnimationFrame(tick);
}
