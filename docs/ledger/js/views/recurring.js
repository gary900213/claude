// 固定收支：列表（#recurring）與新增／編輯表單（#recurring-new、#recurring-<id>）。
import { deleteRule, generateDue, getRule, listRules, saveRule } from '../services/recurring.js';
import { listCategories } from '../services/categories.js';
import { listAccounts } from '../services/accounts.js';
import {
  describeRule, dueDates, nextDate, suggestStartDate, suggestStartMonth, WEEKDAY_NAMES,
} from '../domain/recurring.js';
import { addDays, formatAmount, isMonthStr, todayStr, weekdayOf } from '../domain/format.js';
import { isValidDate } from '../domain/validate.js';
import { MAX_NOTE, ValidationError } from '../domain/validate.js';
import { goBack } from '../router.js';
import { catMap, categoryGrid, confirmDialog, emptyState, esc, subHeader, toast } from './components.js';

export const fullscreen = (ctx) => Boolean(ctx.param);

export function render(el, ctx) {
  return ctx.param ? renderForm(el, ctx.param === 'new' ? null : ctx.param) : renderList(el);
}

const slash = (date) => date.replaceAll('-', '/');

async function renderList(el) {
  const today = todayStr();
  const [rules, cats] = await Promise.all([listRules(), listCategories({ includeHidden: true })]);
  const map = catMap(cats);

  const row = (r) => {
    const cat = map.get(r.categoryId);
    const next = nextDate(r, today);
    return `
      <li><a class="tx ${r.active ? '' : 'is-off'}" href="#recurring-${encodeURIComponent(r.id)}">
        <span class="tx-icon" aria-hidden="true">${esc(cat?.icon ?? '❔')}</span>
        <span class="tx-main">
          <span class="tx-cat">${esc(r.note || cat?.name || '未知類別')}</span>
          <span class="tx-note">${describeRule(r)}・${next ? `下次 ${slash(next)}` : '已暫停'}</span>
        </span>
        <span class="tx-amt ${r.type}">${r.type === 'expense' ? '-' : '+'}${formatAmount(r.amount)}</span>
      </a></li>`;
  };

  el.innerHTML = `
    ${subHeader('固定收支')}
    <section class="card">
      ${rules.length ? `<ul class="tx-list">${rules.map(row).join('')}</ul>` : emptyState('還沒有固定收支')}
      <a class="btn block" href="#recurring-new">＋ 新增固定收支</a>
      <p class="hint">像房租、薪水、訂閱費、通勤票這種每月或每週固定的收支，設定好之後，每次打開記帳本時會自動把到期的記進去。自動記入的紀錄會標示「固定」，一樣可以修改或刪除。</p>
    </section>`;
  el.querySelector('[data-act="back"]').addEventListener('click', () => goBack('#prefs'));
}

async function renderForm(el, id) {
  const today = todayStr();
  const rule = id ? await getRule(id) : null;
  if (id && !rule) {
    el.innerHTML = `${subHeader('固定收支')}${emptyState('找不到這個固定收支，可能已經被刪除')}`;
    el.querySelector('[data-act="back"]').addEventListener('click', () => goBack('#recurring'));
    return;
  }
  const allCats = await listCategories({ includeHidden: true });
  const accounts = await listAccounts({ includeHidden: true });
  // 新的固定收支預設第一個帳戶（通常是現金）；舊規則沒有帳戶也顯示現金
  const defaultAccount = rule ? 'cash' : accounts.find((x) => !x.hidden)?.id;
  const state = { type: rule?.type ?? 'expense', categoryId: rule?.categoryId ?? null };
  const day0 = rule?.day ?? Number(today.slice(8));
  const weekday0 = rule?.weekday ?? weekdayOf(today);
  let freq = rule?.freq === 'weekly' ? 'weekly' : 'monthly';
  let startTouched = Boolean(rule);
  // 建議開始日期從哪天算起：改了既有規則的頻率時從明天算，避免今天又記一次
  let suggestFrom = today;

  el.innerHTML = `
    ${subHeader(rule ? '編輯固定收支' : '新增固定收支')}
    <form class="edit-form" novalidate>
      <div class="segmented" role="radiogroup" aria-label="收支類型">
        <button type="button" role="radio" data-type="expense">支出</button>
        <button type="button" role="radio" data-type="income">收入</button>
      </div>

      <label class="amount-field">
        <span aria-hidden="true">$</span>
        <input name="amount" inputmode="numeric" pattern="[0-9]*" autocomplete="off"
               placeholder="0" aria-label="金額" value="${rule?.amount ?? ''}">
      </label>
      <p class="field-error" data-err="amount"></p>

      <div class="cat-grid" data-cats role="radiogroup" aria-label="類別"></div>
      <p class="field-error" data-err="categoryId"></p>

      <label class="field">
        <span>帳戶</span>
        <select name="account">${accounts
          .filter((a) => !a.hidden || a.id === rule?.accountId)
          .map((a) => `<option value="${esc(a.id)}" ${a.id === (rule?.accountId ?? defaultAccount) ? 'selected' : ''}>${esc(a.icon)} ${esc(a.name)}</option>`)
          .join('')}</select>
      </label>
      <p class="field-error" data-err="accountId"></p>

      <label class="field">
        <span>名稱</span>
        <input name="note" maxlength="${MAX_NOTE}" placeholder="例如：房租、薪水、Netflix" value="${esc(rule?.note ?? '')}">
      </label>
      <p class="field-error" data-err="note"></p>

      <div class="segmented small freq" role="radiogroup" aria-label="多久一次">
        <button type="button" role="radio" data-freq="monthly">每月</button>
        <button type="button" role="radio" data-freq="weekly">每週</button>
      </div>

      <div class="field-row" data-monthly>
        <label class="field">
          <span>每月幾號</span>
          <select name="day">
            ${Array.from({ length: 31 }, (_, i) => i + 1)
              .map((d) => `<option value="${d}" ${d === day0 ? 'selected' : ''}>${d} 日${d >= 29 ? '（沒有這天就用月底）' : ''}</option>`)
              .join('')}
          </select>
        </label>
        <label class="field">
          <span>從哪個月開始</span>
          <input type="month" name="startMonth" value="${rule?.startMonth ?? suggestStartMonth(day0, today)}">
        </label>
      </div>
      <div class="field-row" data-weekly>
        <label class="field">
          <span>每週星期幾</span>
          <select name="weekday">
            ${[1, 2, 3, 4, 5, 6, 0]
              .map((w) => `<option value="${w}" ${w === weekday0 ? 'selected' : ''}>星期${WEEKDAY_NAMES[w]}</option>`)
              .join('')}
          </select>
        </label>
        <label class="field">
          <span>從哪天開始</span>
          <input type="date" name="startDate" value="${rule?.startDate ?? suggestStartDate(weekday0, today)}">
        </label>
      </div>
      <p class="field-error" data-err="day"></p>
      <p class="field-error" data-err="startMonth"></p>
      <p class="field-error" data-err="weekday"></p>
      <p class="field-error" data-err="startDate"></p>

      ${
        rule
          ? `<label class="switch-row"><input type="checkbox" name="active" ${rule.active ? 'checked' : ''}>
               <span>啟用（關掉就暫停自動記入）</span></label>`
          : ''
      }
      <p class="hint" data-preview></p>

      <button class="btn primary block" type="submit">儲存</button>
      ${rule ? '<button class="btn danger block" type="button" data-act="delete">刪除這個固定收支</button>' : ''}
    </form>`;

  const form = el.querySelector('form');
  const grid = el.querySelector('[data-cats]');
  const f = form.elements;

  function paint() {
    form.dataset.type = state.type;
    for (const b of el.querySelectorAll('[data-type]')) b.setAttribute('aria-checked', String(b.dataset.type === state.type));
    const cats = allCats.filter((c) => c.type === state.type && (!c.hidden || c.id === rule?.categoryId));
    if (!cats.some((c) => c.id === state.categoryId)) state.categoryId = cats[0]?.id ?? null;
    grid.innerHTML = categoryGrid(cats, state.categoryId);
  }

  function paintFreq() {
    for (const b of el.querySelectorAll('[data-freq]')) b.setAttribute('aria-checked', String(b.dataset.freq === freq));
    el.querySelector('[data-monthly]').hidden = freq !== 'monthly';
    el.querySelector('[data-weekly]').hidden = freq !== 'weekly';
  }

  function preview() {
    const active = f.active ? f.active.checked : true;
    const p = el.querySelector('[data-preview]');
    let draft;
    if (freq === 'weekly') {
      const weekday = Number(f.weekday.value);
      if (!startTouched) f.startDate.value = suggestStartDate(weekday, suggestFrom);
      const start = f.startDate.value;
      if (!isValidDate(start) || !active) {
        p.textContent = active ? '' : '暫停中，不會自動記入。';
        return;
      }
      // 開始日期、星期都沒改的話，沿用已經產生到哪天
      const same = rule?.freq === 'weekly' && rule.startDate === start && rule.weekday === weekday;
      draft = { freq, weekday, startDate: start, lastGenerated: same ? rule.lastGenerated : null, active: true };
    } else {
      const day = Number(f.day.value);
      if (!startTouched) f.startMonth.value = suggestStartMonth(day, suggestFrom);
      const start = f.startMonth.value;
      if (!isMonthStr(start) || !active) {
        p.textContent = active ? '' : '暫停中，不會自動記入。';
        return;
      }
      // 開始月份沒改的話，沿用已經產生到哪個月
      const same = (rule?.freq ?? 'monthly') === 'monthly' && rule?.startMonth === start;
      draft = { freq, day, startMonth: start, lastGenerated: same ? rule.lastGenerated : null, active: true };
    }
    const due = dueDates(draft, today);
    p.textContent = due.length
      ? `儲存後會馬上記入 ${due.length} 筆（${slash(due[0])}${due.length > 1 ? ` ～ ${slash(due.at(-1))}` : ''}）。`
      : `下次自動記入：${slash(nextDate(draft, today))}`;
  }

  const showErrors = (errors = {}) => {
    for (const p of el.querySelectorAll('[data-err]')) p.textContent = errors[p.dataset.err] ?? '';
  };

  el.addEventListener('click', async (e) => {
    const typeBtn = e.target.closest('[data-type]');
    const catBtn = e.target.closest('[data-cat]');
    const freqBtn = e.target.closest('[data-freq]');
    if (freqBtn && freqBtn.dataset.freq !== freq) {
      freq = freqBtn.dataset.freq;
      if (rule) {
        startTouched = false;
        suggestFrom = addDays(today, 1);
      }
      paintFreq();
      preview();
    } else if (typeBtn && typeBtn.dataset.type !== state.type) {
      state.type = typeBtn.dataset.type;
      paint();
    } else if (catBtn) {
      state.categoryId = catBtn.dataset.cat;
      paint();
      showErrors();
    } else if (e.target.closest('[data-act="back"]')) {
      goBack('#recurring');
    } else if (e.target.closest('[data-act="delete"]')) {
      if (!(await confirmDialog('確定要刪除這個固定收支嗎？\n已經記入的紀錄會保留。', { ok: '刪除', danger: true }))) return;
      await deleteRule(rule.id);
      toast('已刪除');
      goBack('#recurring');
    }
  });

  form.addEventListener('input', (e) => {
    if (e.target === f.amount) {
      const digits = f.amount.value.replace(/\D/g, '').replace(/^0+(?=\d)/, '');
      if (digits !== f.amount.value) f.amount.value = digits;
    }
    if (e.target === f.startMonth || e.target === f.startDate) startTouched = true;
    const p = el.querySelector(`[data-err="${e.target.name}"]`);
    if (p) p.textContent = '';
    preview();
  });
  form.addEventListener('change', preview);

  form.addEventListener('submit', async (e) => {
    e.preventDefault();
    const input = {
      type: state.type,
      amount: f.amount.value,
      categoryId: state.categoryId,
      note: f.note.value,
      accountId: f.account.value,
      freq,
      day: f.day.value,
      startMonth: f.startMonth.value,
      weekday: f.weekday.value,
      startDate: f.startDate.value,
      active: f.active ? f.active.checked : true,
    };
    try {
      await saveRule(rule?.id ?? null, input);
    } catch (err) {
      if (err instanceof ValidationError) showErrors(err.errors);
      else toast(err.message);
      return;
    }
    const n = await generateDue();
    toast(n ? `已儲存，並自動記入 ${n} 筆` : '已儲存');
    goBack('#recurring');
  });

  paint();
  paintFreq();
  preview();
}
