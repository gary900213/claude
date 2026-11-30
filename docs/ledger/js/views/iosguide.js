// 刷卡自動記帳頁最下面的「iPhone 設定圖解」：流程圖 + 逐步的畫面示意。
// 畫面用 HTML 畫成示意圖（不是截圖），深色模式、手機寬度都能看。

const phone = (step, title, body, caption) => `
  <figure class="ios-step">
    <div class="ios-phone" aria-hidden="true">
      <div class="ios-status"><span>9:41</span><span>●●●</span></div>
      <div class="ios-title">${title}</div>
      <div class="ios-body">${body}</div>
    </div>
    <figcaption><b class="ios-num">${step}</b>${caption}</figcaption>
  </figure>`;

const row = (text, { hot = false, right = '›', icon = '' } = {}) =>
  `<div class="ios-row${hot ? ' hot' : ''}">${icon ? `<span class="ios-ico">${icon}</span>` : ''}<span>${text}</span><span class="ios-right">${right}</span></div>`;

const field = (k, v, hot = false) =>
  `<div class="ios-field${hot ? ' hot' : ''}"><span class="ios-k">${k}</span><span class="ios-v">${v}</span></div>`;

export function iosGuideHtml() {
  return `
    <section class="card ios-guide" aria-labelledby="ios-guide-title">
      <div class="section-head"><h2 id="ios-guide-title">iPhone 設定圖解</h2></div>

      <ol class="ios-flow" aria-label="資料怎麼流動">
        <li><span class="ios-flow-ico">💳</span><b>Apple Pay 感應</b><small>在店裡刷手機</small></li>
        <li><span class="ios-flow-ico">⚡</span><b>iPhone 捷徑</b><small>「交易」自動化立刻執行</small></li>
        <li><span class="ios-flow-ico">☁️</span><b>你的 Google 收件匣</b><small>先暫存金額和商店</small></li>
        <li><span class="ios-flow-ico">📒</span><b>記帳本</b><small>打開時自動記帳、分類</small></li>
      </ol>

      <p class="hint">下面是設定捷徑的步驟，紅框是要點的地方。畫面是示意圖，實際文字可能依 iOS 版本略有不同。</p>

      <div class="ios-steps">
        ${phone(1, '捷徑',
          `<div class="ios-plus hot">＋</div>
           <div class="ios-empty">還沒有自動化</div>
           <div class="ios-tabs"><span>捷徑</span><span class="hot">自動化</span><span>資料庫</span></div>`,
          '打開「<b>捷徑</b>」App，點下方「<b>自動化</b>」，再點右上角「<b>＋</b>」。')}
        ${phone(2, '新增自動化',
          row('時間', { icon: '⏰' }) + row('電子郵件', { icon: '✉️' }) + row('訊息', { icon: '💬' }) +
            row('交易', { icon: '💳', hot: true }) + row('NFC', { icon: '📶' }),
          '往下找到「<b>交易</b>」並點選。')}
        ${phone(3, '交易',
          `<div class="ios-label">卡片</div>
           ${row('你的信用卡', { right: '✓', hot: true })}
           <div class="ios-label">執行時</div>
           ${row('執行前先確認', { right: '' })}
           ${row('立即執行', { right: '✓', hot: true })}
           <div class="ios-next">下一步</div>`,
          '勾選要記帳的<b>卡片</b>，選「<b>立即執行</b>」，按「下一步」→「<b>新增空白捷徑</b>」。')}
        ${phone(4, '新增動作',
          `<div class="ios-search">🔍 取得 URL 內容</div>
           ${row('取得 URL 內容', { icon: '🌐', hot: true, right: '' })}`,
          '搜尋並加入動作「<b>取得 URL 內容</b>」。')}
        ${phone(5, '取得 URL 內容',
          field('URL', '<span data-guide-url>你的網址</span>', true) +
            field('方法', 'POST', true) +
            field('要求本文', 'JSON', true) +
            field('amount', '捷徑輸入 › 金額', true) +
            field('merchant', '捷徑輸入 › 商家', true),
          '網址貼上上面複製的網址；點動作展開，方法選 <b>POST</b>、要求本文選 <b>JSON</b>，新增兩個文字欄位：<b>amount</b> 選「金額」、<b>merchant</b> 選「商家」。')}
        ${phone(6, '記帳本',
          `<div class="ios-toast">刷卡自動記帳：記入 1 筆</div>
           ${row('餐飲　全家便利商店', { icon: '🍱', right: '-$85' })}`,
          '完成！之後用 Apple Pay 感應付款，打開記帳本就自動記好了。')}
      </div>
    </section>`;
}

/** 把示意圖裡的網址換成使用者自己的（還沒設定時顯示提示） */
export function fillGuideUrl(el, url) {
  const span = el.querySelector('[data-guide-url]');
  if (span) span.textContent = url ? `${url.slice(0, 42)}…` : '設定好收件匣後會顯示';
}
