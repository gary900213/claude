import { evalAmount } from './amount.js';

// 輸入驗證。全部是純函式；驗證失敗時回傳每個欄位的錯誤訊息。

export const MAX_AMOUNT = 999_999_999;
export const MAX_NOTE = 100;
export const MAX_CATEGORY_NAME = 8;
export const TYPES = ['expense', 'income'];
export const BUDGET_TOTAL_ID = 'total';

export class ValidationError extends Error {
  constructor(errors) {
    super(Object.values(errors)[0] || '資料格式錯誤');
    this.errors = errors;
  }
}

export function isValidDate(s) {
  if (typeof s !== 'string' || !/^\d{4}-\d{2}-\d{2}$/.test(s)) return false;
  const [y, m, d] = s.split('-').map(Number);
  const dt = new Date(y, m - 1, d);
  return dt.getFullYear() === y && dt.getMonth() === m - 1 && dt.getDate() === d;
}

/** "1,200" → 1200；也接受記帳鍵盤的加減算式 "120+35"；格式不對回傳 NaN */
export function parseAmount(v) {
  if (typeof v === 'number') return v;
  return evalAmount(v);
}

/** 計算字數，emoji 組合字算一個 */
export function charCount(s) {
  if (typeof Intl !== 'undefined' && Intl.Segmenter) {
    return [...new Intl.Segmenter('zh-Hant', { granularity: 'grapheme' }).segment(s)].length;
  }
  return [...s].length;
}

/** 紀錄的類型：支出、收入、轉帳（帳戶之間移動，不算收入也不算支出） */
export const TX_TYPES = ['expense', 'income', 'transfer'];

/**
 * accounts：目前的帳戶清單。傳 null 時不檢查帳戶（舊資料、單元測試）。
 * 支出／收入：要有類別，帳戶可省略（舊紀錄沒有帳戶，視為現金）。
 * 轉帳：不用類別，要有轉出 accountId 和轉入 toAccountId，而且不能是同一個帳戶。
 */
export function validateTransaction(input, categories, accounts = null) {
  const errors = {};
  const { type, categoryId, date } = input;

  if (!TX_TYPES.includes(type)) errors.type = '請選擇支出、收入或轉帳';

  const amount = parseAmount(input.amount);
  if (!Number.isInteger(amount) || amount <= 0) errors.amount = '請輸入大於 0 的整數金額';
  else if (amount > MAX_AMOUNT) errors.amount = '金額太大了';

  const accountOk = (id) => !accounts || accounts.some((a) => a.id === id);
  const accountId = input.accountId || null;

  if (type === 'transfer') {
    if (!accountId || !accountOk(accountId)) errors.accountId = '請選擇轉出的帳戶';
    if (!input.toAccountId || !accountOk(input.toAccountId)) errors.toAccountId = '請選擇轉入的帳戶';
    else if (input.toAccountId === accountId) errors.toAccountId = '轉出和轉入不能是同一個帳戶';
  } else {
    const cat = categories.find((c) => c.id === categoryId);
    if (!cat) errors.categoryId = '請選擇類別';
    else if (cat.type !== type) errors.categoryId = '類別和收支類型不符';
    if (accountId && !accountOk(accountId)) errors.accountId = '請選擇帳戶';
  }

  if (!isValidDate(date)) errors.date = '請選擇正確的日期';

  const note = String(input.note ?? '').trim();
  if (charCount(note) > MAX_NOTE) errors.note = `備註最多 ${MAX_NOTE} 個字`;

  const ok = Object.keys(errors).length === 0;
  if (!ok) return { ok, errors, value: null };
  if (type === 'transfer') {
    return { ok, errors, value: { type, amount, accountId, toAccountId: input.toAccountId, date, note } };
  }
  return { ok, errors, value: { type, amount, categoryId, date, note, ...(accountId ? { accountId } : {}) } };
}

export const ACCOUNT_KINDS = ['cash', 'bank', 'credit'];

/** 帳戶：名稱、圖示、種類、期初餘額（可以是負的，例如信用卡已經有欠款） */
export function validateAccount(input, accounts, selfId = null) {
  const errors = {};
  const name = String(input.name ?? '').trim();
  const icon = String(input.icon ?? '').trim();
  if (!name) errors.name = '請輸入名稱';
  else if (charCount(name) > MAX_CATEGORY_NAME) errors.name = `名稱最多 ${MAX_CATEGORY_NAME} 個字`;
  else if (accounts.some((a) => a.id !== selfId && a.name === name)) errors.name = '已經有同名的帳戶';
  if (!icon) errors.icon = '請選一個圖示';
  else if (charCount(icon) > 2) errors.icon = '圖示請用 1 個 emoji';
  if (!ACCOUNT_KINDS.includes(input.kind)) errors.kind = '請選擇帳戶種類';
  const raw = String(input.opening ?? '').replace(/[,\s]/g, '');
  const opening = raw === '' ? 0 : /^-?\d+$/.test(raw) ? Number(raw) : NaN;
  if (!Number.isInteger(opening) || Math.abs(opening) > MAX_AMOUNT) errors.opening = '期初餘額請輸入整數';
  // 信用卡可以設每月繳款日（1～31，空白 = 不設定）
  let dueDay = null;
  if (input.kind === 'credit' && input.dueDay !== undefined && input.dueDay !== null && input.dueDay !== '') {
    dueDay = Number(input.dueDay);
    if (!Number.isInteger(dueDay) || dueDay < 1 || dueDay > 31) errors.dueDay = '請選擇每月幾號繳款';
  }
  const ok = Object.keys(errors).length === 0;
  return {
    ok,
    errors,
    value: ok ? { name, icon, kind: input.kind, opening, ...(dueDay ? { dueDay } : {}) } : null,
  };
}

export function validateCategory(input, categories, selfId = null) {
  const errors = {};
  const name = String(input.name ?? '').trim();
  const icon = String(input.icon ?? '').trim();

  if (!TYPES.includes(input.type)) errors.type = '類型錯誤';
  if (!name) errors.name = '請輸入名稱';
  else if (charCount(name) > MAX_CATEGORY_NAME) errors.name = `名稱最多 ${MAX_CATEGORY_NAME} 個字`;
  else if (categories.some((c) => c.id !== selfId && c.type === input.type && c.name === name)) {
    errors.name = '已經有同名的類別';
  }

  if (!icon) errors.icon = '請選一個圖示';
  else if (charCount(icon) > 2) errors.icon = '圖示請用 1 個 emoji';

  const ok = Object.keys(errors).length === 0;
  return { ok, errors, value: ok ? { type: input.type, name, icon } : null };
}

/** 固定收支規則：金額、類別、備註沿用紀錄的檢查，另外檢查日期與開始月份 */
export function validateRecurring(input, categories, accounts = null) {
  if (input.type === 'transfer') return { ok: false, errors: { type: '固定收支只能是支出或收入' }, value: null };
  const base = validateTransaction({ ...input, date: '2000-01-01' }, categories, accounts);
  const errors = { ...base.errors };
  const weekly = input.freq === 'weekly';
  let schedule;
  if (weekly) {
    const weekday = Number(input.weekday);
    if (!Number.isInteger(weekday) || weekday < 0 || weekday > 6) errors.weekday = '請選擇每週星期幾';
    if (!isValidDate(input.startDate)) errors.startDate = '請選擇開始日期';
    schedule = { freq: 'weekly', weekday, startDate: input.startDate };
  } else {
    const day = Number(input.day);
    if (!Number.isInteger(day) || day < 1 || day > 31) errors.day = '請選擇每月幾號';
    if (!isMonth(input.startMonth)) errors.startMonth = '請選擇開始月份';
    schedule = { freq: 'monthly', day, startMonth: input.startMonth };
  }
  const ok = Object.keys(errors).length === 0;
  if (!ok) return { ok, errors, value: null };
  const { type, amount, categoryId, note, accountId } = base.value;
  return {
    ok,
    errors,
    value: { type, amount, categoryId, note, ...(accountId ? { accountId } : {}), ...schedule, active: input.active !== false },
  };
}

/** 預算金額：空白或 0 代表不設定 */
export function parseBudgetAmount(v) {
  if (v === '' || v == null) return { ok: true, amount: 0 };
  const amount = parseAmount(v);
  if (!Number.isInteger(amount) || amount < 0) return { ok: false, error: '請輸入整數金額' };
  if (amount > MAX_AMOUNT) return { ok: false, error: '金額太大了' };
  return { ok: true, amount };
}

const isMonth = (s) => typeof s === 'string' && /^\d{4}-(0[1-9]|1[0-2])$/.test(s);

/**
 * 檢查備份檔內容。成功時回傳整理過的資料（只保留認得的欄位）。
 */
export function validateBackup(data) {
  const fail = (error) => ({ ok: false, error, value: null });

  if (!data || typeof data !== 'object' || data.app !== 'ledger') return fail('這不是記帳本的備份檔');
  if (!Array.isArray(data.categories) || !Array.isArray(data.transactions)) return fail('備份檔缺少資料');

  const categories = [];
  const ids = new Set();
  for (const [i, c] of data.categories.entries()) {
    if (!c || typeof c.id !== 'string' || !c.id || ids.has(c.id)) return fail(`第 ${i + 1} 個類別的 id 有問題`);
    const v = validateCategory(c, categories);
    if (!v.ok) return fail(`類別「${c.name ?? i + 1}」：${Object.values(v.errors)[0]}`);
    ids.add(c.id);
    categories.push({
      id: c.id,
      ...v.value,
      order: Number.isFinite(c.order) ? c.order : i,
      hidden: Boolean(c.hidden),
      builtin: Boolean(c.builtin),
    });
  }

  // v3 起有帳戶；舊備份沒有帳戶時不檢查（匯入後會補上預設帳戶，舊紀錄視為現金）
  let accounts = null;
  if (Array.isArray(data.accounts)) {
    accounts = [];
    for (const [i, a] of data.accounts.entries()) {
      if (!a || typeof a.id !== 'string' || !a.id || accounts.some((x) => x.id === a.id)) {
        return fail(`第 ${i + 1} 個帳戶的 id 有問題`);
      }
      const v = validateAccount(a, accounts);
      if (!v.ok) return fail(`帳戶「${a.name ?? i + 1}」：${Object.values(v.errors)[0]}`);
      accounts.push({ id: a.id, ...v.value, order: Number.isFinite(a.order) ? a.order : i, hidden: Boolean(a.hidden) });
    }
  }

  const transactions = [];
  const txIds = new Set();
  for (const [i, t] of data.transactions.entries()) {
    if (!t || typeof t.id !== 'string' || !t.id || txIds.has(t.id)) return fail(`第 ${i + 1} 筆紀錄的 id 有問題`);
    const v = validateTransaction(t, categories, accounts);
    if (!v.ok) return fail(`第 ${i + 1} 筆紀錄（${t.date ?? '無日期'}）：${Object.values(v.errors)[0]}`);
    txIds.add(t.id);
    const createdAt = Number.isFinite(t.createdAt) ? t.createdAt : 0;
    transactions.push({
      id: t.id,
      ...v.value,
      ...(typeof t.recurringId === 'string' ? { recurringId: t.recurringId } : {}),
      ...(t.source === 'applepay' ? { source: 'applepay' } : {}),
      ...(t.via === 'tap' || t.via === 'notice' ? { via: t.via } : {}),
      ...(t.paired === true ? { paired: true } : {}),
      createdAt,
      updatedAt: Number.isFinite(t.updatedAt) ? t.updatedAt : createdAt,
    });
  }

  const budgets = [];
  for (const b of data.budgets ?? []) {
    const known = b && (b.id === BUDGET_TOTAL_ID || categories.some((c) => c.id === b.id && c.type === 'expense'));
    const r = parseBudgetAmount(b?.amount);
    if (!known || !r.ok) return fail(`預算資料有問題（${b?.id ?? '?'}）`);
    if (r.amount > 0) budgets.push({ id: b.id, amount: r.amount });
  }

  const recurring = [];
  const ruleIds = new Set();
  for (const [i, r] of (data.recurring ?? []).entries()) {
    if (!r || typeof r.id !== 'string' || !r.id || ruleIds.has(r.id)) return fail(`第 ${i + 1} 個固定收支的 id 有問題`);
    const v = validateRecurring(r, categories, accounts);
    if (!v.ok) return fail(`固定收支「${r.note || i + 1}」：${Object.values(v.errors)[0]}`);
    ruleIds.add(r.id);
    const lastOk = v.value.freq === 'weekly' ? isValidDate(r.lastGenerated) : isMonth(r.lastGenerated);
    recurring.push({ id: r.id, ...v.value, lastGenerated: lastOk ? r.lastGenerated : null });
  }

  return { ok: true, error: null, value: { categories, transactions, budgets, recurring, accounts: accounts ?? [] } };
}
