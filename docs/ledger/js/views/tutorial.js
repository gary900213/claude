// 使用教學（#tutorial）：用動畫示範常用操作。
// 每個示範是一支縮小的「示意手機」，一根手指會移到要點的地方點下去，旁邊的步驟同步亮起。
// 手機設定「減少動態效果」時不自動播放，改成按「下一步」一步一步看。
import { goBack } from '../router.js';
import { subHeader } from './components.js';

const KEYS = ['7', '8', '9', '⌫', '4', '5', '6', '+', '1', '2', '3', '−', '00', '0', 'C', '儲存'];
const keypad = () =>
  `<div class="m-keys">${KEYS.map((k) => `<span data-k="${k}" class="${k === '儲存' ? 'save' : ''}">${k}</span>`).join('')}</div>`;

// ---------- 示範內容 ----------
// 每個示範：title、captions（步驟說明）、html（一開始的畫面）、steps（手指要點哪裡、點了之後畫面怎麼變）

const show = (s, view) => {
  for (const v of s.querySelectorAll('[data-v]')) v.hidden = v.dataset.v !== view;
};
const toast = (s, text) => {
  const t = s.querySelector('[data-m=toast]');
  t.innerHTML = text;
  t.classList.add('show');
};
const typeKey = (s, k) => {
  const expr = s.querySelector('[data-m=expr]');
  expr.textContent = expr.textContent === '0' ? k : expr.textContent + k;
};

const DEMOS = [
  {
    title: '記一筆，金額可以直接算加減',
    captions: ['點右下角的「＋」', '用鍵盤輸入 120+35，自動算出 $155', '點選類別「餐飲」', '按「儲存」就記好了'],
    html: `
      <div class="m-view" data-v="home">
        <div class="m-title">12 月</div>
        <div class="m-sum">支出 <b data-m="spent">$120</b></div>
        <div class="m-list" data-m="list">
          <div class="m-row"><span>🚌 交通</span><b>-$30</b></div>
          <div class="m-row"><span>🍱 餐飲</span><b>-$90</b></div>
        </div>
        <div class="m-fab" data-m="fab">＋</div>
      </div>
      <div class="m-view" data-v="add" hidden>
        <div class="m-title">記一筆</div>
        <div class="m-amount">$ <b data-m="expr">0</b><small data-m="res"></small></div>
        <div class="m-cats"><span data-m="food">🍱<i>餐飲</i></span><span>🚌<i>交通</i></span><span>🏠<i>居住</i></span><span>🎁<i>人情</i></span></div>
        ${keypad()}
      </div>
      <div class="m-toast" data-m="toast"></div>`,
    steps: [
      { cap: 0, at: '[data-m=fab]', do: (s) => show(s, 'add') },
      ...['1', '2', '0', '+', '3', '5'].map((k) => ({ cap: 1, at: `[data-k="${k}"]`, do: (s) => typeKey(s, k), wait: 150 })),
      { cap: 1, at: null, do: (s) => { s.querySelector('[data-m=res]').textContent = '= $155'; } },
      { cap: 2, at: '[data-m=food]', do: (s) => s.querySelector('[data-m=food]').classList.add('on') },
      {
        cap: 3,
        at: '[data-k="儲存"]',
        do: (s) => {
          show(s, 'home');
          s.querySelector('[data-m=list]').insertAdjacentHTML('afterbegin', '<div class="m-row new"><span>🍱 餐飲</span><b>-$155</b></div>');
          s.querySelector('[data-m=spent]').textContent = '$275';
          toast(s, '已儲存');
        },
        wait: 1600,
      },
    ],
  },
  {
    title: '常記的東西，一鍵記好',
    captions: ['點「＋」打開記一筆', '點「常用」裡的「午餐便當 $90」', '金額、類別、備註都填好了，按「儲存」'],
    html: `
      <div class="m-view" data-v="home">
        <div class="m-title">12 月</div>
        <div class="m-list" data-m="list"><div class="m-row"><span>🚌 交通 捷運</span><b>-$30</b></div></div>
        <div class="m-fab" data-m="fab">＋</div>
      </div>
      <div class="m-view" data-v="add" hidden>
        <div class="m-title">記一筆</div>
        <div class="m-amount">$ <b data-m="expr">0</b></div>
        <div class="m-chips"><small>常用</small><span data-m="chip">🍱 午餐便當 $90</span><span>🚌 捷運 $30</span></div>
        <div class="m-cats"><span data-m="food">🍱<i>餐飲</i></span><span>🚌<i>交通</i></span><span>🏠<i>居住</i></span><span>🎁<i>人情</i></span></div>
        <div class="m-field">備註 <b data-m="note"></b></div>
        ${keypad()}
      </div>
      <div class="m-toast" data-m="toast"></div>`,
    steps: [
      { cap: 0, at: '[data-m=fab]', do: (s) => show(s, 'add') },
      {
        cap: 1,
        at: '[data-m=chip]',
        do: (s) => {
          s.querySelector('[data-m=expr]').textContent = '90';
          s.querySelector('[data-m=food]').classList.add('on');
          s.querySelector('[data-m=note]').textContent = '午餐便當';
        },
        wait: 900,
      },
      {
        cap: 2,
        at: '[data-k="儲存"]',
        do: (s) => {
          show(s, 'home');
          s.querySelector('[data-m=list]').insertAdjacentHTML('afterbegin', '<div class="m-row new"><span>🍱 餐飲 午餐便當</span><b>-$90</b></div>');
          toast(s, '已儲存');
        },
        wait: 1600,
      },
    ],
  },
  {
    title: '從統計找出錢花去哪',
    captions: ['到「統計」看支出分佈', '點想看的類別，例如「餐飲」', '直接列出這個月所有餐飲紀錄'],
    html: `
      <div class="m-view" data-v="stats">
        <div class="m-title">統計</div>
        <div class="m-donut"><span>$8,420</span></div>
        <div class="m-rank" data-m="food"><i style="background:#f97316"></i>🍱 餐飲<b>52%</b></div>
        <div class="m-rank"><i style="background:#3b82f6"></i>🚌 交通<b>31%</b></div>
        <div class="m-rank"><i style="background:#a855f7"></i>🏠 居住<b>17%</b></div>
      </div>
      <div class="m-view" data-v="list" hidden>
        <div class="m-title">明細</div>
        <div class="m-filter">🍱 餐飲</div>
        <div class="m-list">
          <div class="m-row new"><span>🍱 晚餐 拉麵</span><b>-$280</b></div>
          <div class="m-row new"><span>🍱 午餐便當</span><b>-$90</b></div>
          <div class="m-row new"><span>🍱 咖啡</span><b>-$60</b></div>
        </div>
      </div>
      <div class="m-toast" data-m="toast"></div>`,
    steps: [
      { cap: 0, at: null, do: () => {}, wait: 900 },
      { cap: 1, at: '[data-m=food]', do: (s) => show(s, 'list') },
      { cap: 2, at: null, do: () => {}, wait: 1800 },
    ],
  },
  {
    title: '刪錯了也能救回來',
    captions: ['點一筆紀錄打開', '按「刪除這筆」，再確認刪除', '按錯了？點提示上的「復原」'],
    html: `
      <div class="m-view" data-v="list">
        <div class="m-title">明細</div>
        <div class="m-list">
          <div class="m-row" data-m="row"><span>🍱 午餐便當</span><b>-$90</b></div>
          <div class="m-row"><span>🚌 捷運</span><b>-$30</b></div>
        </div>
      </div>
      <div class="m-view" data-v="edit" hidden>
        <div class="m-title">編輯紀錄</div>
        <div class="m-amount">$ <b>90</b></div>
        <div class="m-field">備註 <b>午餐便當</b></div>
        <div class="m-btn danger" data-m="del">刪除這筆</div>
        <div class="m-confirm" data-m="confirm" hidden>確定要刪除嗎？<span data-m="ok">刪除</span></div>
      </div>
      <div class="m-toast" data-m="toast"></div>`,
    steps: [
      { cap: 0, at: '[data-m=row]', do: (s) => show(s, 'edit') },
      { cap: 1, at: '[data-m=del]', do: (s) => { s.querySelector('[data-m=confirm]').hidden = false; } },
      {
        cap: 1,
        at: '[data-m=ok]',
        do: (s) => {
          show(s, 'list');
          s.querySelector('[data-m=row]').hidden = true;
          toast(s, '已刪除 <u data-m="undo">復原</u>');
        },
      },
      {
        cap: 2,
        at: '[data-m=undo]',
        do: (s) => {
          s.querySelector('[data-m=toast]').classList.remove('show');
          const row = s.querySelector('[data-m=row]');
          row.hidden = false;
          row.classList.add('new');
        },
        wait: 1600,
      },
    ],
  },
];

// ---------- 播放器 ----------

const sleep = (ms) => new Promise((r) => setTimeout(r, ms));

function mountDemo(card, demo, reduced) {
  const screen = card.querySelector('.demo-screen');
  const finger = card.querySelector('.demo-finger');
  const caps = [...card.querySelectorAll('.demo-steps li')];
  const playBtn = card.querySelector('[data-demo=play]');
  let run = 0; // 每次重新開始都換一個編號，舊的迴圈看到編號變了就停
  let playing = false;
  let stepIndex = 0;

  const reset = () => {
    screen.innerHTML = demo.html;
    finger.classList.remove('show', 'tap');
    caps.forEach((c) => c.classList.remove('on', 'done'));
    stepIndex = 0;
  };
  const highlight = (cap) =>
    caps.forEach((c, i) => {
      c.classList.toggle('on', i === cap);
      c.classList.toggle('done', i < cap);
    });
  const moveFinger = (selector) => {
    const target = selector && screen.querySelector(selector);
    if (!target) {
      finger.classList.remove('show');
      return null;
    }
    const box = screen.getBoundingClientRect();
    const r = target.getBoundingClientRect();
    finger.style.transform = `translate(${r.left - box.left + r.width / 2}px, ${r.top - box.top + r.height / 2}px)`;
    finger.classList.add('show');
    return target;
  };

  // 執行一步：手指移過去、點下去、畫面變化
  async function doStep(step, animate) {
    highlight(step.cap);
    const target = moveFinger(step.at);
    if (animate && target) await sleep(550);
    if (target) {
      finger.classList.add('tap');
      target.classList.add('pressed');
    }
    step.do(screen);
    if (animate) await sleep(200);
    finger.classList.remove('tap');
    target?.classList.remove('pressed');
  }

  async function loop(id) {
    while (id === run && card.isConnected) {
      reset();
      await sleep(700);
      for (const step of demo.steps) {
        if (id !== run || !card.isConnected) return;
        await doStep(step, true);
        await sleep(step.wait ?? 500);
      }
      caps.forEach((c) => c.classList.add('done'));
      finger.classList.remove('show'); // 示範結束，手指離開畫面
      await sleep(1200);
    }
  }

  function play() {
    playing = true;
    playBtn.textContent = '暫停';
    run += 1;
    loop(run);
  }
  function pause() {
    playing = false;
    playBtn.textContent = '播放';
    run += 1;
  }

  reset();
  if (reduced) {
    // 不自動播放：一步一步看
    playBtn.textContent = '下一步';
    playBtn.addEventListener('click', async () => {
      if (stepIndex >= demo.steps.length) {
        reset();
        return;
      }
      await doStep(demo.steps[stepIndex], false);
      stepIndex += 1;
      if (stepIndex >= demo.steps.length) playBtn.textContent = '重新開始';
    });
    return { start() {}, stop() {} };
  }
  playBtn.addEventListener('click', () => (playing ? pause() : play()));
  return {
    start: () => !playing && play(),
    stop: () => playing && pause(),
  };
}

export async function render(el) {
  el.innerHTML = `
    ${subHeader('使用教學')}
    <a class="card link-card" href="#intro"><span>▶️ 先看 30 秒認識記帳本</span><span aria-hidden="true">›</span></a>
    <p class="hint">看看常用的操作怎麼做。示範會自動播放，可以暫停。</p>
    <div class="demos">
      ${DEMOS.map(
        (d, i) => `
        <section class="card demo" data-demo-i="${i}">
          <h2>${d.title}</h2>
          <div class="demo-body">
            <div class="demo-phone" aria-hidden="true">
              <div class="demo-screen"></div>
              <div class="demo-finger"></div>
            </div>
            <ol class="demo-steps">${d.captions.map((c) => `<li>${c}</li>`).join('')}</ol>
          </div>
          <button class="btn small" type="button" data-demo="play">播放</button>
        </section>`,
      ).join('')}
    </div>
    <p class="hint">更多說明：<a href="#applepay">刷卡自動記帳</a>頁面最下面有 iPhone 設定圖解。</p>`;

  el.querySelector('[data-act="back"]').addEventListener('click', () => goBack('#prefs'));

  const reduced = matchMedia('(prefers-reduced-motion: reduce)').matches;
  const players = [...el.querySelectorAll('.demo')].map((card, i) => mountDemo(card, DEMOS[i], reduced));

  // 只播放畫面上看得到的示範
  return () => {
    if (reduced || !('IntersectionObserver' in window)) {
      if (!reduced) players.forEach((p) => p.start());
      return;
    }
    const io = new IntersectionObserver((entries) => {
      if (!el.isConnected) {
        io.disconnect();
        return;
      }
      for (const e of entries) {
        const p = players[Number(e.target.dataset.demoI)];
        if (e.isIntersecting) p.start();
        else p.stop();
      }
    }, { threshold: 0.4 });
    el.querySelectorAll('.demo').forEach((card) => io.observe(card));
  };
}
