// 固定收支：每月或每週固定日期自動產生紀錄。純函式。
//
// 規則格式：
// { id, type, amount, categoryId, note, active: true/false,
//   freq: 'monthly' | 'weekly'（舊資料沒有這個欄位，視為 monthly）
//   每月：day: 1~31（該月沒有這天就用月底）、startMonth: 'YYYY-MM'、lastGenerated: 'YYYY-MM' | null
//   每週：weekday: 0~6（0 = 週日）、startDate: 'YYYY-MM-DD'、lastGenerated: 'YYYY-MM-DD' | null }
import { addDays, addMonths, monthOf, monthRange, pad2, weekdayOf } from './format.js';

/** 最多往回補幾個月，避免開始日期設太早時一口氣產生太多筆 */
export const MAX_CATCH_UP = 24;
/** 每週的最多往回補幾週 */
export const MAX_CATCH_UP_WEEKS = 52;

export const WEEKDAY_NAMES = ['日', '一', '二', '三', '四', '五', '六'];

export const isWeekly = (rule) => rule.freq === 'weekly';

/** 某個月的扣款日；31 號在 2 月會變成 2/28（或 2/29） */
export function occurrenceDate(month, day) {
  const lastDay = Number(monthRange(month)[1].slice(8));
  return `${month}-${pad2(Math.min(day, lastDay))}`;
}

/** date 當天或之後，第一個星期 weekday 的日期 */
export function nextWeekday(date, weekday) {
  return addDays(date, (weekday - weekdayOf(date) + 7) % 7);
}

/** 「每月 5 日」「每週五」 */
export const describeRule = (rule) =>
  isWeekly(rule) ? `每週${WEEKDAY_NAMES[rule.weekday]}` : `每月 ${rule.day} 日`;

// ---------- 每月 ----------

/** 下一個要產生的月份（只往回補最近 MAX_CATCH_UP 個月） */
function firstPendingMonth(rule, today) {
  const next = rule.lastGenerated ? addMonths(rule.lastGenerated, 1) : rule.startMonth;
  const earliest = addMonths(monthOf(today), -(MAX_CATCH_UP - 1));
  return next > earliest ? next : earliest;
}

function monthlyDue(rule, today) {
  const out = [];
  const cur = monthOf(today);
  for (let m = firstPendingMonth(rule, today); m <= cur; m = addMonths(m, 1)) {
    const date = occurrenceDate(m, rule.day);
    if (date > today) break;
    out.push(date);
  }
  return out;
}

// ---------- 每週 ----------

/** 下一個要產生的日期（只往回補最近 MAX_CATCH_UP_WEEKS 週） */
function firstPendingWeekDate(rule, today) {
  const next = rule.lastGenerated ? addDays(rule.lastGenerated, 7) : nextWeekday(rule.startDate, rule.weekday);
  const earliest = nextWeekday(addDays(today, -7 * (MAX_CATCH_UP_WEEKS - 1) - 6), rule.weekday);
  return next > earliest ? next : earliest;
}

function weeklyDue(rule, today) {
  const out = [];
  for (let d = firstPendingWeekDate(rule, today); d <= today; d = addDays(d, 7)) out.push(d);
  return out;
}

// ---------- 共用 ----------

/** 到 today（含）為止，還沒產生的日期清單（舊到新） */
export function dueDates(rule, today) {
  if (!rule.active) return [];
  return isWeekly(rule) ? weeklyDue(rule, today) : monthlyDue(rule, today);
}

/** 下一次會記入的日期（停用時為 null） */
export function nextDate(rule, today) {
  if (!rule.active) return null;
  const due = dueDates(rule, today)[0];
  if (due) return due;
  return isWeekly(rule)
    ? firstPendingWeekDate(rule, today)
    : occurrenceDate(firstPendingMonth(rule, today), rule.day);
}

/**
 * 依規則產生紀錄。回傳 { transactions, rule }，rule 是更新過 lastGenerated 的新物件；
 * 沒有要產生的就回傳空陣列和原本的 rule。
 */
export function generateFor(rule, today, { now = Date.now(), uid }) {
  const dates = dueDates(rule, today);
  if (!dates.length) return { transactions: [], rule };
  const transactions = dates.map((date, i) => ({
    id: uid(),
    type: rule.type,
    amount: rule.amount,
    categoryId: rule.categoryId,
    date,
    note: rule.note,
    ...(rule.accountId ? { accountId: rule.accountId } : {}),
    recurringId: rule.id,
    createdAt: now + i,
    updatedAt: now + i,
  }));
  const last = dates.at(-1);
  return { transactions, rule: { ...rule, lastGenerated: isWeekly(rule) ? last : monthOf(last) } };
}

/** 建議的開始月份：這個月的日期已經過了就從下個月開始，避免和手動記過的重複 */
export function suggestStartMonth(day, today) {
  const cur = monthOf(today);
  return occurrenceDate(cur, day) < today ? addMonths(cur, 1) : cur;
}

/** 每週的建議開始日期：今天或之後第一個星期 weekday */
export const suggestStartDate = (weekday, today) => nextWeekday(today, weekday);
