// 帳戶（#accounts、#accounts-<id>）：帳戶列表與餘額、單一帳戶的明細、新增／編輯帳戶。
import { addAccount, currentBalances, setAccountHidden, updateAccount } from '../services/accounts.js';
import { getAllTransactions } from '../services/ledger.js';
import { listCategories } from '../services/categories.js';
import { KIND_LABEL, netWorth } from '../domain/accounts.js';
import { filterTransactions, groupByDate } from '../domain/stats.js';
import { formatAmount, formatSigned } from '../domain/format.js';
import { ValidationError } from '../domain/validate.js';
import { goBack } from '../router.js';
import { accountMap, catMap, emptyState, esc, groupedList, subHeader, toast } from './components.js';

const ICONS = ['💵', '🏦', '💳', '📮', '🐷', '💰', '📱', '🪙', '💼', '🏧'];
const SHOW_LIMIT = 100;

const balanceText = (a, b) => (a.kind === 'credit' && b < 0 ? `欠 ${formatAmount(-b)}` : formatSigned(b));

export function render(el, ctx) {
  return ctx.param ? renderDetail(el, ctx.param) : renderList(el);
}

async function renderList(el) {
  const { accounts, balances } = await currentBalances();
  el.innerHTML = `
    ${subHeader('帳戶')}
    <section class="card">
      <ul class="cat-rows">
        ${accounts
          .map((a) => {
            const b = balances.get(a.id) ?? 0;
            return `<li class="cat-row ${a.hidden ? 'is-hidden' : ''}">
              <a class="acc-link" href="#accounts-${encodeURIComponent(a.id)}">
                <span class="cat-icon" aria-hidden="true">${esc(a.icon)}</span>
                <span class="cat-row-name">${esc(a.name)}<small>${KIND_LABEL[a.kind]}${a.hidden ? '・已隱藏' : ''}</small></span>
                <b class="${b < 0 ? 'expense' : ''}">${balanceText(a, b)}</b>
                <span class="chev" aria-hidden="true">›</span>
              </a></li>`;
          })
          .join('')}
      </ul>
      <p class="acc-net"><span>淨資產</span><b>${formatSigned(netWorth(balances))}</b></p>
      <div class="btn-row">
        <button class="btn" type="button" data-act="add">＋ 新增帳戶</button>
        <a class="btn primary" href="#add-transfer">記一筆轉帳</a>
      </div>
      <p class="hint">繳信用卡費、提款、存錢都用「轉帳」記：錢從一個帳戶移到另一個，不會算成支出或收入。以前沒有選帳戶的紀錄都算在「現金」。</p>
    </section>`;
  el.querySelector('[data-act="back"]').addEventListener('click', () => goBack('#prefs'));
  el.querySelector('[data-act="add"]').addEventListener('click', async () => {
    if (await accountDialog(null)) renderList(el);
  });
}

async function renderDetail(el, id) {
  const [{ accounts, balances }, txs, cats] = await Promise.all([
    currentBalances(),
    getAllTransactions(),
    listCategories({ includeHidden: true }),
  ]);
  const acc = accounts.find((a) => a.id === id);
  if (!acc) {
    el.innerHTML = `${subHeader('帳戶')}${emptyState('找不到這個帳戶')}`;
    el.querySelector('[data-act="back"]').addEventListener('click', () => goBack('#accounts'));
    return;
  }
  const b = balances.get(id) ?? 0;
  const mine = filterTransactions(txs, { accountId: id });
  const shown = groupByDate(mine).reduce((out, g) => (out.n < SHOW_LIMIT ? { n: out.n + g.items.length, list: [...out.list, g] } : out), { n: 0, list: [] }).list;

  el.innerHTML = `
    ${subHeader(`${acc.icon} ${acc.name}`)}
    <section class="card acc-hero">
      <span>${acc.kind === 'credit' && b < 0 ? '目前欠款' : '目前餘額'}</span>
      <b class="${b < 0 ? 'expense' : ''}">${acc.kind === 'credit' && b < 0 ? formatAmount(-b) : formatSigned(b)}</b>
      <small>期初 ${formatSigned(acc.opening ?? 0)}・共 ${mine.length} 筆${acc.dueDay ? `・每月 ${acc.dueDay} 日繳款` : ''}</small>
      <div class="btn-row">
        <button class="btn" type="button" data-act="edit">編輯</button>
        <button class="btn" type="button" data-act="hide">${acc.hidden ? '取消隱藏' : '隱藏'}</button>
        <a class="btn primary" href="#add-transfer">轉帳</a>
      </div>
    </section>
    ${
      mine.length
        ? `<div class="card">${groupedList(shown, catMap(cats), { showYear: true, accounts: accountMap(accounts) })}</div>
           ${mine.length > SHOW_LIMIT ? `<p class="hint">只顯示最近 ${SHOW_LIMIT} 筆。</p>` : ''}`
        : emptyState('這個帳戶還沒有紀錄')
    }`;
  el.addEventListener('click', async (e) => {
    const act = e.target.closest('[data-act]')?.dataset.act;
    if (act === 'back') goBack('#accounts');
    else if (act === 'edit') {
      if (await accountDialog(acc)) renderDetail(el, id);
    } else if (act === 'hide') {
      try {
        await setAccountHidden(id, !acc.hidden);
        toast(acc.hidden ? '已取消隱藏' : '已隱藏，記帳時不會出現在選單裡');
        renderDetail(el, id);
      } catch (err) {
        toast(err.message);
      }
    }
  });
}

/** 新增或編輯帳戶的對話框；存好回傳 true */
function accountDialog(acc) {
  return new Promise((resolve) => {
    const d = document.createElement('dialog');
    d.className = 'sheet';
    d.innerHTML = `
      <form method="dialog" novalidate>
        <h2>${acc ? '編輯帳戶' : '新增帳戶'}</h2>
        <label class="field"><span>名稱</span><input name="name" maxlength="8" autocomplete="off" value="${esc(acc?.name ?? '')}" placeholder="例如：郵局、悠遊卡"></label>
        <p class="field-error" data-err="name"></p>
        <label class="field"><span>圖示</span><input name="icon" class="icon-input" autocomplete="off" value="${esc(acc?.icon ?? '')}"></label>
        <div class="icon-choices">${ICONS.map((i) => `<button type="button" data-icon="${i}">${i}</button>`).join('')}</div>
        <p class="field-error" data-err="icon"></p>
        <label class="field"><span>種類</span>
          <select name="kind">${Object.entries(KIND_LABEL)
            .map(([k, v]) => `<option value="${k}" ${k === (acc?.kind ?? 'bank') ? 'selected' : ''}>${v}</option>`)
            .join('')}</select></label>
        <label class="field" data-due ${(acc?.kind ?? 'bank') === 'credit' ? '' : 'hidden'}><span>每月繳款日（設定後，繳款日前 5 天首頁會提醒）</span>
          <select name="dueDay"><option value="">不提醒</option>${Array.from({ length: 31 }, (_, i) => i + 1)
            .map((d) => `<option value="${d}" ${d === acc?.dueDay ? 'selected' : ''}>${d} 日</option>`)
            .join('')}</select></label>
        <p class="field-error" data-err="dueDay"></p>
        <label class="field"><span>期初餘額（開始記帳時帳戶裡有多少；信用卡欠款填負數）</span>
          <input name="opening" inputmode="text" autocomplete="off" value="${acc?.opening ?? 0}"></label>
        <p class="field-error" data-err="opening"></p>
        <div class="btn-row">
          <button class="btn" value="cancel" formnovalidate>取消</button>
          <button class="btn primary" value="save">儲存</button>
        </div>
      </form>`;
    document.body.append(d);
    const form = d.querySelector('form');
    let saved = false;
    d.addEventListener('click', (e) => {
      const icon = e.target.closest('[data-icon]');
      if (icon) form.elements.icon.value = icon.dataset.icon;
    });
    form.elements.kind.addEventListener('change', () => {
      d.querySelector('[data-due]').hidden = form.elements.kind.value !== 'credit';
    });
    form.addEventListener('submit', async (e) => {
      if (e.submitter?.value !== 'save') return;
      e.preventDefault();
      const input = {
        name: form.elements.name.value,
        icon: form.elements.icon.value,
        kind: form.elements.kind.value,
        opening: form.elements.opening.value,
        dueDay: form.elements.dueDay.value,
      };
      try {
        if (acc) await updateAccount(acc.id, input);
        else await addAccount(input);
        saved = true;
        toast(acc ? '已更新帳戶' : '已新增帳戶');
        d.close();
      } catch (err) {
        const errors = err instanceof ValidationError ? err.errors : { name: err.message };
        for (const p of d.querySelectorAll('[data-err]')) p.textContent = errors[p.dataset.err] ?? '';
      }
    });
    d.addEventListener('close', () => {
      d.remove();
      resolve(saved);
    });
    d.showModal();
  });
}
