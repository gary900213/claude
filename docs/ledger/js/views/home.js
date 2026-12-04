// 首頁：本月收支摘要＋最近紀錄。
import { countTransactions, listByMonth, listRecent } from '../services/ledger.js';
import { backupDue, exportJSON, snoozeBackup } from '../services/backup.js';
import { bindInstall, installCard } from './install.js';
import { PREVIEW } from '../config.js';
import { listCategories } from '../services/categories.js';
import { getBudgets } from '../services/budget.js';
import { budgetStatus } from '../domain/budget.js';
import { formatAmount, formatMonth, monthOf, todayStr } from '../domain/format.js';
import { groupByDate, spentOn, summarize } from '../domain/stats.js';
import { accountMap, budgetCard, catMap, emptyState, esc, groupedList, summaryCards, toast } from './components.js';
import { currentBalances } from '../services/accounts.js';
import { creditReminders, netWorth } from '../domain/accounts.js';
import { setPrefill } from './edit.js';
import { formatSigned } from '../domain/format.js';

export async function render(el) {
  const today = todayStr();
  const month = monthOf(today);
  const [monthTxs, recent, cats, budgets, count, { accounts, balances }] = await Promise.all([
    listByMonth(month),
    listRecent(20),
    listCategories({ includeHidden: true }),
    getBudgets(),
    countTransactions(),
    currentBalances(),
  ]);
  const backup = await backupDue(count);
  const reminders = creditReminders(accounts, balances, today);

  el.innerHTML = `
    <header class="page-head home-head">
      <h1>${formatMonth(month)}</h1>
      ${(() => {
        const spent = spentOn(monthTxs, today);
        return spent
          ? `<span class="today-spent">今天花了 <b class="expense">${formatAmount(spent)}</b></span>`
          : '<span class="today-spent muted">今天還沒有支出</span>';
      })()}
    </header>
    ${installCard()}
    ${summaryCards(summarize(monthTxs))}
    ${
      backup
        ? `<section class="card notice-card" data-backup>
            <p>💾 ${backup.days === null ? '你還沒有備份過' : `上次備份是 ${backup.days} 天前`}。資料只存在這支手機，換手機或清除瀏覽器資料就會不見。</p>
            <div class="btn-row">
              <button class="btn primary" type="button" data-backup-act="now">立即備份</button>
              <button class="btn" type="button" data-backup-act="later">稍後</button>
            </div>
          </section>`
        : ''
    }
    ${
      budgets.length
        ? budgetCard(budgetStatus(monthTxs, budgets, cats, month, today))
        : recent.length
          ? '<a class="card link-card" href="#budget"><span>🎯 設定每月預算，隨時知道還能花多少</span><span aria-hidden="true">›</span></a>'
          : ''
    }
    ${count ? reminderCards(reminders) : ''}
    ${count ? accountsCard(accounts, balances) : ''}
    <section class="card">
      <div class="section-head">
        <h2>最近紀錄</h2>
        ${recent.length ? '<a href="#list">看全部 ›</a>' : ''}
      </div>
      ${recent.length ? groupedList(groupByDate(recent), catMap(cats), { accounts: accountMap(accounts) }) : PREVIEW ? emptyState('還沒有任何紀錄，按右下角的「＋」記第一筆吧') : FIRST_STEPS}
    </section>`;

  bindInstall(el);
  // 繳卡費：開好一筆「銀行 → 信用卡」的轉帳，金額是目前欠款
  el.querySelectorAll('[data-pay]').forEach((btn) =>
    btn.addEventListener('click', () => {
      const r = reminders[Number(btn.dataset.pay)];
      const from = accounts.find((a) => !a.hidden && a.kind === 'bank') ?? accounts.find((a) => !a.hidden && a.kind !== 'credit');
      setPrefill({ type: 'transfer', amount: r.amount, accountId: from?.id, toAccountId: r.account.id, note: '繳卡費' });
      location.hash = '#add';
    }),
  );
  el.querySelector('[data-backup]')?.addEventListener('click', async (e) => {
    const act = e.target.closest('[data-backup-act]')?.dataset.backupAct;
    if (!act) return;
    try {
      if (act === 'now') {
        await exportJSON();
        toast('已匯出備份，記得存到雲端硬碟或傳給自己');
      } else {
        await snoozeBackup();
      }
      el.querySelector('[data-backup]').remove();
    } catch (err) {
      toast(err.message);
    }
  });
}

const FIRST_STEPS = `
  <div class="first-steps">
    <p><b>歡迎使用記帳本！</b>三個步驟開始：</p>
    <ol>
      <li>按右下角的「<b>＋</b>」記第一筆，金額可以直接算加減，例如 120+35。</li>
      <li>到「設定 → <a href="#budget">每月預算</a>」設定預算，首頁會告訴你每天還能花多少。</li>
      <li>想要刷卡後自動記帳，到「設定 → <a href="#applepay">刷卡自動記帳</a>」照著設定一次。</li>
    </ol>
    <p><a href="#intro">▶️ 30 秒認識記帳本</a>　<a href="#tutorial">🎬 看操作示範 ›</a></p>
    <p class="muted">資料只存在這支手機，別人看不到。記得偶爾到「設定」匯出備份。</p>
  </div>`;

/** 帳戶餘額卡片：每個帳戶目前有多少，信用卡顯示欠款；點帳戶看它的明細 */
function accountsCard(accounts, balances) {
  const shown = accounts.filter((a) => !a.hidden || balances.get(a.id));
  if (shown.length < 2) return '';
  return `
    <section class="card">
      <div class="section-head"><h2>帳戶</h2><a href="#accounts">管理 ›</a></div>
      <ul class="acc-list">
        ${shown
          .map((a) => {
            const b = balances.get(a.id) ?? 0;
            const debt = a.kind === 'credit' && b < 0;
            return `<li><a href="#accounts-${encodeURIComponent(a.id)}">
              <span>${esc(a.icon)} ${esc(a.name)}</span>
              <b class="${b < 0 ? 'expense' : ''}">${debt ? `欠 ${formatAmount(-b)}` : formatSigned(b)}</b></a></li>`;
          })
          .join('')}
      </ul>
      <p class="acc-net"><span>淨資產</span><b>${formatSigned(netWorth(balances))}</b></p>
    </section>`;
}

/** 信用卡繳費提醒（繳款日前 5 天內、有欠款） */
function reminderCards(reminders) {
  return reminders
    .map(
      (r, i) => `
    <section class="card notice-card reminder">
      <p>${esc(r.account.icon)} <b>${esc(r.account.name)}</b> ${r.dueDate.slice(5).replace('-', '/')} 要繳 <b class="expense">${formatAmount(r.amount)}</b>
        <small>（${r.daysLeft === 0 ? '今天' : `還有 ${r.daysLeft} 天`}）</small></p>
      <div class="btn-row"><button class="btn primary" type="button" data-pay="${i}">記一筆繳費</button></div>
    </section>`,
    )
    .join('');
}
