// 設定：類別管理、備份與還原。
import {
  addCategory,
  deleteCategory,
  listCategories,
  moveCategory,
  setHidden,
  updateCategory,
} from '../services/categories.js';
import { getAllTransactions } from '../services/ledger.js';
import { exportCSV, exportJSON, getLastExportAt, importJSON } from '../services/backup.js';
import {
  cloudBackup, cloudBackupEnabled, cloudConnected, getLastCloudBackupAt, listCloudBackups, restoreCloudBackup,
} from '../services/cloud.js';
import { getBudgets } from '../services/budget.js';
import { generateDue, listRules } from '../services/recurring.js';
import { getInbox } from '../services/inbox.js';
import { formatAmount } from '../domain/format.js';
import { APP_VERSION, PREVIEW } from '../config.js';
import { countByCategory } from '../domain/stats.js';
import { ValidationError } from '../domain/validate.js';
import { confirmDialog, emptyState, esc, ICON_CHOICES, toast } from './components.js';


let tab = 'expense';

export async function render(el) {
  el.innerHTML = `
    <header class="page-head"><h1>設定</h1></header>

    <nav class="card menu" aria-label="進階功能">
      <a class="menu-row" href="#tutorial">
        <span class="cat-icon" aria-hidden="true">🎬</span>
        <span class="cat-row-name">使用教學<small>動畫示範常用操作</small></span>
        <span class="chev" aria-hidden="true">›</span>
      </a>
      <a class="menu-row" href="#accounts">
        <span class="cat-icon" aria-hidden="true">👛</span>
        <span class="cat-row-name">帳戶<small>現金、銀行、信用卡的餘額與轉帳</small></span>
        <span class="chev" aria-hidden="true">›</span>
      </a>
      <a class="menu-row" href="#budget">
        <span class="cat-icon" aria-hidden="true">🎯</span>
        <span class="cat-row-name">每月預算<small data-budget-info></small></span>
        <span class="chev" aria-hidden="true">›</span>
      </a>
      <a class="menu-row" href="#applepay">
        <span class="cat-icon" aria-hidden="true">📲</span>
        <span class="cat-row-name">刷卡自動記帳<small data-applepay-info></small></span>
        <span class="chev" aria-hidden="true">›</span>
      </a>
      <a class="menu-row" href="#recurring">
        <span class="cat-icon" aria-hidden="true">🔁</span>
        <span class="cat-row-name">固定收支<small data-recurring-info></small></span>
        <span class="chev" aria-hidden="true">›</span>
      </a>
    </nav>

    <section class="card">
      <div class="section-head"><h2>類別管理</h2></div>
      <div class="segmented small" role="tablist">
        <button type="button" role="tab" data-tab="expense">支出類別</button>
        <button type="button" role="tab" data-tab="income">收入類別</button>
      </div>
      <ul class="cat-rows" data-rows></ul>
      <button class="btn block" type="button" data-act="add">＋ 新增類別</button>
      <p class="hint">有紀錄的類別不能刪除，可以「隱藏」，記帳時就不會出現，舊紀錄不受影響。</p>
    </section>

    <section class="card">
      <div class="section-head"><h2>備份與還原</h2></div>
      <p class="hint" data-backup-info></p>
      <div class="btn-row">
        <button class="btn" type="button" data-act="export-json">匯出備份</button>
        <button class="btn" type="button" data-act="export-csv">匯出 CSV</button>
        <label class="btn">匯入備份<input type="file" accept=".json,application/json" data-act="import" hidden></label>
      </div>
      <p class="hint">資料只存在這個瀏覽器裡，清除瀏覽器資料或換手機前，請先「匯出備份」。CSV 可以用 Excel 開啟。</p>
      <div class="cloud-box" data-cloud></div>
    </section>

    <section class="card about">
      <div class="section-head"><h2>關於這個記帳本</h2></div>
      <ul class="status-list" data-about></ul>
    </section>

    <dialog class="sheet" data-dialog>
      <form method="dialog" novalidate>
        <h2 data-dialog-title></h2>
        <label class="field"><span>名稱</span><input name="name" maxlength="8" autocomplete="off" required></label>
        <p class="field-error" data-err="name"></p>
        <label class="field"><span>圖示</span><input name="icon" class="icon-input" autocomplete="off" required></label>
        <div class="icon-choices">${ICON_CHOICES.map((i) => `<button type="button" data-icon="${i}">${i}</button>`).join('')}</div>
        <p class="field-error" data-err="icon"></p>
        <div class="dialog-extra" data-extra></div>
        <div class="btn-row">
          <button class="btn" value="cancel" formnovalidate>取消</button>
          <button class="btn primary" value="save">儲存</button>
        </div>
      </form>
    </dialog>`;

  const rowsEl = el.querySelector('[data-rows]');
  const dialog = el.querySelector('[data-dialog]');
  const dForm = dialog.querySelector('form');
  let cats = [];
  let counts = new Map();
  let editing = null; // 正在編輯的類別；null = 新增

  async function paintCloud() {
    const box = el.querySelector('[data-cloud]');
    const [enabled, connected, last] = await Promise.all([cloudBackupEnabled(), cloudConnected(), getLastCloudBackupAt()]);
    box.innerHTML = enabled
      ? `<div class="section-head"><h3>☁️ Google 雲端備份</h3></div>
         <p class="hint">每天打開記帳本時自動備份到你的 Google 雲端硬碟「記帳本備份」資料夾，保留最近 30 天。${
           last ? `上次備份：${new Date(last).toLocaleString('zh-TW')}` : '還沒有備份過。'
         }</p>
         <div class="btn-row">
           <button class="btn" type="button" data-act="cloud-backup">立即備份</button>
           <button class="btn" type="button" data-act="cloud-restore">從 Google 還原</button>
         </div>`
      : `<p class="hint">☁️ 想要<b>每天自動備份到 Google 雲端硬碟</b>、換手機也能還原？到「<a href="#applepay">刷卡自動記帳</a>」產生 Google 程式碼時勾選「每天自動備份」。</p>
         ${connected ? '<div class="btn-row"><button class="btn" type="button" data-act="cloud-restore">從 Google 還原</button></div>' : ''}`;
  }

  async function openRestore() {
    let backups;
    try {
      backups = await listCloudBackups();
    } catch (err) {
      toast(err.message);
      return;
    }
    if (!backups?.length) {
      toast('Google 雲端硬碟裡還沒有備份');
      return;
    }
    const d = document.createElement('dialog');
    d.className = 'sheet';
    d.innerHTML = `
      <form method="dialog">
        <h2>從 Google 還原</h2>
        <p class="hint">選一份備份，會<b>取代</b>這支手機上目前的所有資料。</p>
        <ul class="cat-rows">
          ${backups
            .map(
              (b) => `<li class="cat-row"><span class="cat-row-name">${esc(b.name.replace(/^ledger-|\.json$/g, ''))}
                 <small>${Math.max(1, Math.round(b.size / 1024))} KB・${new Date(b.updated).toLocaleString('zh-TW')}</small></span>
                 <button class="btn small" type="button" data-restore="${esc(b.id)}">還原</button></li>`,
            )
            .join('')}
        </ul>
        <div class="btn-row"><button class="btn" value="cancel">取消</button></div>
      </form>`;
    document.body.append(d);
    d.addEventListener('close', () => d.remove());
    d.addEventListener('click', async (e) => {
      const id = e.target.closest('[data-restore]')?.dataset.restore;
      if (!id) return;
      const ok = await confirmDialog('用這份備份取代目前所有的資料嗎？', { ok: '取代並還原', danger: true });
      if (!ok) return;
      d.close();
      await act(async () => {
        const r = await restoreCloudBackup(id);
        await generateDue();
        toast(`已還原 ${r.transactions} 筆紀錄`);
      });
    });
    d.showModal();
  }

  async function refresh() {
    paintCloud();
    const [allCats, txs, lastExport, budgets, rules, inbox] = await Promise.all([
      listCategories({ includeHidden: true }),
      getAllTransactions(),
      getLastExportAt(),
      getBudgets(),
      listRules(),
      getInbox(),
    ]);
    const sources = (inbox.gmailUrl ? 1 : 0) + (inbox.gistId ? 1 : 0);
    el.querySelector('[data-applepay-info]').textContent = !sources
      ? '刷卡後自動記帳（需要設定一次）'
      : (inbox.gmailUrl && inbox.gmailError) || (inbox.gistId && inbox.lastError)
        ? '同步失敗，點進去看原因'
        : '已設定，打開 App 時自動同步';
    const total = budgets.find((b) => b.id === 'total');
    el.querySelector('[data-budget-info]').textContent = total
      ? `每月 ${formatAmount(total.amount)}`
      : budgets.length
        ? `${budgets.length} 個類別有預算`
        : '尚未設定';
    const active = rules.filter((r) => r.active).length;
    el.querySelector('[data-recurring-info]').textContent = rules.length
      ? `${active} 個啟用中${rules.length > active ? `、${rules.length - active} 個暫停` : ''}`
      : '尚未設定';
    cats = allCats;
    counts = countByCategory(txs);
    el.querySelector('[data-backup-info]').textContent =
      `目前共 ${txs.length} 筆紀錄。` +
      (lastExport ? `上次匯出備份：${new Date(lastExport).toLocaleString('zh-TW')}` : '還沒有匯出過備份。');
    paint();
  }

  function paint() {
    for (const b of el.querySelectorAll('[data-tab]')) b.setAttribute('aria-selected', String(b.dataset.tab === tab));
    const list = cats.filter((c) => c.type === tab);
    rowsEl.innerHTML = list.length
      ? list
          .map(
            (c, i) => `
        <li class="cat-row ${c.hidden ? 'is-hidden' : ''}" data-id="${esc(c.id)}">
          <span class="cat-icon" aria-hidden="true">${esc(c.icon)}</span>
          <span class="cat-row-name">${esc(c.name)}
            <small>${counts.get(c.id) ?? 0} 筆${c.hidden ? '・已隱藏' : ''}</small></span>
          <button class="icon-btn" type="button" data-act="up" aria-label="往上移" ${i === 0 ? 'disabled' : ''}>↑</button>
          <button class="icon-btn" type="button" data-act="down" aria-label="往下移" ${i === list.length - 1 ? 'disabled' : ''}>↓</button>
          <button class="btn small" type="button" data-act="edit">編輯</button>
        </li>`,
          )
          .join('')
      : emptyState('沒有類別');
  }

  function openDialog(cat) {
    editing = cat;
    dialog.querySelector('[data-dialog-title]').textContent = cat ? '編輯類別' : `新增${tab === 'expense' ? '支出' : '收入'}類別`;
    dForm.elements.name.value = cat?.name ?? '';
    dForm.elements.icon.value = cat?.icon ?? '';
    for (const p of dialog.querySelectorAll('[data-err]')) p.textContent = '';
    const used = cat ? counts.get(cat.id) ?? 0 : 0;
    dialog.querySelector('[data-extra]').innerHTML = cat
      ? `<button class="btn block" type="button" data-act="toggle-hidden">${cat.hidden ? '取消隱藏' : '隱藏這個類別'}</button>
         ${used ? '' : '<button class="btn danger block" type="button" data-act="delete">刪除這個類別</button>'}`
      : '';
    dialog.showModal();
  }

  async function act(fn, okMessage) {
    try {
      await fn();
      if (okMessage) toast(okMessage);
      await refresh();
      return true;
    } catch (err) {
      if (err instanceof ValidationError) {
        for (const p of dialog.querySelectorAll('[data-err]')) p.textContent = err.errors[p.dataset.err] ?? '';
      } else {
        toast(err.message);
      }
      return false;
    }
  }

  el.addEventListener('click', async (e) => {
    const t = e.target.closest('[data-tab],[data-act],[data-icon]');
    if (!t) return;
    if (t.dataset.tab) {
      tab = t.dataset.tab;
      paint();
      return;
    }
    if (t.dataset.icon) {
      dForm.elements.icon.value = t.dataset.icon;
      return;
    }
    const id = t.closest('[data-id]')?.dataset.id;
    switch (t.dataset.act) {
      case 'add':
        openDialog(null);
        break;
      case 'edit':
        openDialog(cats.find((c) => c.id === id));
        break;
      case 'up':
      case 'down':
        await act(() => moveCategory(id, t.dataset.act === 'up' ? -1 : 1));
        break;
      case 'toggle-hidden':
        if (await act(() => setHidden(editing.id, !editing.hidden), editing.hidden ? '已取消隱藏' : '已隱藏')) dialog.close();
        break;
      case 'delete':
        if (!(await confirmDialog(`確定要刪除「${editing.name}」嗎？`, { ok: '刪除', danger: true }))) return;
        if (await act(() => deleteCategory(editing.id), '已刪除')) dialog.close();
        break;
      case 'export-json':
        await act(exportJSON, '已匯出備份');
        break;
      case 'export-csv':
        await act(exportCSV, '已匯出 CSV');
        break;
      case 'cloud-backup':
        t.disabled = true;
        await act(() => cloudBackup({ force: true }), '已備份到 Google 雲端硬碟');
        t.disabled = false;
        break;
      case 'cloud-restore':
        await openRestore();
        break;
    }
  });

  dForm.addEventListener('submit', async (e) => {
    if (e.submitter?.value !== 'save') return; // 取消：讓 dialog 自己關閉
    e.preventDefault();
    const input = { type: tab, name: dForm.elements.name.value, icon: dForm.elements.icon.value };
    const ok = await act(
      () => (editing ? updateCategory(editing.id, input) : addCategory(input)),
      editing ? '已更新類別' : '已新增類別',
    );
    if (ok) dialog.close();
  });

  el.querySelector('[data-act="import"]').addEventListener('change', async (e) => {
    const file = e.target.files[0];
    e.target.value = '';
    if (!file) return;
    const sure = await confirmDialog(
      '匯入會「取代」目前所有的類別、紀錄、預算和固定收支，確定要繼續嗎？\n建議先匯出一份目前的備份。',
      { ok: '取代並匯入', danger: true },
    );
    if (!sure) return;
    await act(async () => {
      const r = await importJSON(await file.text());
      await generateDue();
      toast(`已匯入 ${r.transactions} 筆紀錄、${r.categories} 個類別${r.recurring ? `、${r.recurring} 個固定收支` : ''}`);
    });
  });

  await refresh();
  paintAbout(el.querySelector('[data-about]'));
}

/** 版本、開啟方式、資料會不會被保存：手機上出問題時先看這裡 */
async function paintAbout(list) {
  const standalone = window.navigator.standalone === true || matchMedia('(display-mode: standalone)').matches;
  let persisted = null;
  try {
    persisted = (await navigator.storage?.persisted?.()) ?? null;
  } catch {
    persisted = null;
  }
  const storage = PREVIEW
    ? ['預覽版不保證保存，關掉後可能還原成範例資料', 'error']
    : persisted === true
      ? ['已設為持久保存', 'ok']
      : standalone
        ? ['主畫面 App 會保存資料', 'ok']
        : ['在瀏覽器裡使用，久沒開可能被清除；建議加到主畫面', 'error'];
  const row = (k, v, cls = 'muted') => `<li><span>${k}</span><span class="${cls}">${v}</span></li>`;
  list.innerHTML =
    row('版本', `${APP_VERSION}（${PREVIEW ? '預覽版' : '正式版'}）`) +
    row('開啟方式', standalone ? '主畫面 App' : '瀏覽器') +
    row('資料保存', storage[0], storage[1]);
}
