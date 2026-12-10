/* InvestScope historical daily-bar detail panel.
   Loaded after index.html's inline application script so it can use the
   authenticated Supabase client and the existing dashboard helpers. */
(function () {
  const state = { asset: null, rows: [], page: 0, range: "ALL", loading: false };
  const PAGE_SIZE = 50;
  const $history = id => document.getElementById(id);

  function symbolFor(asset) {
    return String(asset.symbol || "").trim().toUpperCase().replace(/\.(SZ|SH)$/, "");
  }
  function num(value, digits = 2) {
    if (value === null || value === undefined || value === "") return "—";
    const n = Number(value);
    return Number.isFinite(n)
      ? n.toLocaleString("zh-CN", { minimumFractionDigits: digits, maximumFractionDigits: digits })
      : "—";
  }
  function dateText(value) {
    return value ? String(value).slice(0, 10) : "—";
  }
  function rowsForRange() {
    if (state.range === "ALL" || !state.rows.length) return state.rows;
    const latest = new Date(state.rows[0].trade_date + "T00:00:00");
    const cutoff = new Date(latest);
    if (state.range === "1M") cutoff.setMonth(cutoff.getMonth() - 1);
    if (state.range === "3M") cutoff.setMonth(cutoff.getMonth() - 3);
    if (state.range === "1Y") cutoff.setFullYear(cutoff.getFullYear() - 1);
    return state.rows.filter(row => new Date(row.trade_date + "T00:00:00") >= cutoff);
  }
  function chart(rows) {
    const series = rows.slice().reverse().filter(row => Number.isFinite(Number(row.close)));
    if (!series.length) return '<div class="empty">暂无可绘制的收盘价数据。</div>';
    const values = series.map(row => Number(row.close));
    const min = Math.min(...values);
    const max = Math.max(...values);
    const span = max - min || Math.max(Math.abs(max) * 0.01, 0.01);
    const left = 66, right = 14, top = 12, bottom = 28;
    const width = 900, height = 230, plotW = width - left - right, plotH = height - top - bottom;
    const points = values.map((value, i) => {
      const x = left + (series.length === 1 ? plotW / 2 : i / (series.length - 1) * plotW);
      const y = top + (max - value) / span * plotH;
      return x.toFixed(1) + "," + y.toFixed(1);
    }).join(" ");
    const labels = [max, (max + min) / 2, min].map((value, i) =>
      '<text x="4" y="' + (top + 8 + i * plotH / 2) + '" fill="#91a3b9" font-size="12">' + num(value, 2) + '</text>'
    ).join("");
    const grid = [0, 0.5, 1].map(f =>
      '<line x1="' + left + '" y1="' + (top + plotH * f) + '" x2="' + (width - right) +
      '" y2="' + (top + plotH * f) + '" stroke="#34445b" stroke-dasharray="4 5"/>'
    ).join("");
    const dates = '<text x="' + left + '" y="' + (height - 5) + '" fill="#91a3b9" font-size="12">' +
      dateText(series[0].trade_date) + '</text><text x="' + (width - right) + '" y="' + (height - 5) +
      '" text-anchor="end" fill="#91a3b9" font-size="12">' + dateText(series[series.length - 1].trade_date) + '</text>';
    return '<svg viewBox="0 0 ' + width + ' ' + height + '" role="img" aria-label="历史收盘价走势图">' +
      grid + labels + '<polyline points="' + points +
      '" fill="none" stroke="#75a9ff" stroke-width="2.4" stroke-linejoin="round" stroke-linecap="round"/>' +
      dates + '</svg>';
  }
  function render() {
    const asset = state.asset;
    if (!asset) return;
    const filtered = rowsForRange();
    const latest = state.rows[0];
    const previous = state.rows[1];
    const latestChange = latest && latest.change_pct != null
      ? Number(latest.change_pct)
      : latest && previous ? (Number(latest.close) / Number(previous.close) - 1) * 100 : null;
    const currency = latest?.currency || (asset.market === "CN" ? "CNY" : "USD");
    const money = value => value == null ? "—" : (currency === "CNY" ? "¥" : "$") + num(value, 4);
    const pct = latestChange == null ? "—" : (latestChange > 0 ? "+" : "") + num(latestChange, 2) + "%";
    const closes = state.rows.map(row => Number(row.close)).filter(Number.isFinite);
    const pageRows = filtered.slice(state.page * PAGE_SIZE, (state.page + 1) * PAGE_SIZE);
    const totalPages = Math.max(1, Math.ceil(filtered.length / PAGE_SIZE));
    const rangeButtons = [["1M", "近1个月"], ["3M", "近3个月"], ["1Y", "近1年"], ["ALL", "全部已收录"]]
      .map(([key, label]) => '<button class="btn ' + (state.range === key ? "active" : "") +
        '" data-history-range="' + key + '">' + label + '</button>').join("");
    const tableRows = pageRows.map(row =>
      '<tr><td>' + dateText(row.trade_date) + '</td><td>' + num(row.open, 4) +
      '</td><td>' + num(row.high, 4) + '</td><td>' + num(row.low, 4) +
      '</td><td><b>' + num(row.close, 4) + '</b></td><td class="' +
      (Number(row.change_pct) > 0 ? "positive" : Number(row.change_pct) < 0 ? "negative" : "") +
      '">' + (row.change_pct == null ? "—" : (Number(row.change_pct) > 0 ? "+" : "") + num(row.change_pct, 2) + "%") +
      '</td><td>' + num(row.volume, 0) + '</td><td>' + num(row.amount, 2) + '</td></tr>'
    ).join("");

    $history("historyTitle").textContent = asset.name + " · " + asset.symbol;
    $history("historySubtitle").textContent = "历史日线 · 数据来源：" + (latest?.source || "云端行情数据库");
    const status = state.loading
      ? "正在从云端读取已收录日线…"
      : state.rows.length
        ? "已收录 " + state.rows.length.toLocaleString() + " 条日线 · 数据覆盖 " +
          dateText(state.rows[state.rows.length - 1].trade_date) + " 至 " + dateText(latest.trade_date) +
          (state.rows.some((row, i) => i > 0 && Date.parse(state.rows[i - 1].trade_date) - Date.parse(row.trade_date) > 90 * 86400000)
            ? " · 存在超过90天未收录的区间（可能包括停牌）" : "")
        : "暂无历史日线数据";
    $history("historyBody").innerHTML =
      '<div class="history-metrics">' +
        '<div class="history-metric"><span>最新收盘价</span><b>' + money(latest?.close) + '</b></div>' +
        '<div class="history-metric"><span>最新交易日涨跌幅</span><b class="' +
          (latestChange > 0 ? "positive" : latestChange < 0 ? "negative" : "") + '">' + pct + '</b></div>' +
        '<div class="history-metric"><span>历史最高收盘价</span><b>' + money(closes.length ? Math.max(...closes) : null) + '</b></div>' +
        '<div class="history-metric"><span>历史最低收盘价</span><b>' + money(closes.length ? Math.min(...closes) : null) + '</b></div>' +
      '</div>' +
      '<div class="history-chart"><div class="panelhead"><b>收盘价走势</b><span class="muted">' +
        filtered.length.toLocaleString() + ' 个交易日</span></div>' + chart(filtered) + '</div>' +
      '<div class="history-toolbar">' + rangeButtons + '</div>' +
      '<div class="history-status">' + status + '</div>' +
      '<div class="tablewrap"><table class="history-table"><thead><tr>' +
        '<th>交易日期</th><th>开盘</th><th>最高</th><th>最低</th><th>收盘</th><th>涨跌幅</th><th>成交量</th><th>成交额</th>' +
      '</tr></thead><tbody>' + (tableRows || '<tr><td colspan="8" class="empty">当前区间没有历史数据</td></tr>') +
      '</tbody></table></div>' +
      '<div class="history-pagination"><span class="muted">第 ' +
        (filtered.length ? state.page + 1 : 0) + ' / ' + (filtered.length ? totalPages : 0) +
        ' 页 · 每页 ' + PAGE_SIZE + ' 条</span><div class="actions">' +
        '<button class="btn" data-history-page="-1" ' + (state.page <= 0 ? "disabled" : "") + '>上一页</button>' +
        '<button class="btn" data-history-page="1" ' + (state.page >= totalPages - 1 ? "disabled" : "") + '>下一页</button>' +
      '</div></div>';
  }
  async function openHistory(id) {
    const asset = data.assets.find(item => item.id === id);
    if (!asset) return;
    if (!supabaseClient) return toast("请先登录后查看云端历史行情。");
    const symbol = symbolFor(asset);
    if (!symbol || symbol === "待补充" || symbol === "待添加具体股票") {
      return toast("请先为该观察项添加具体股票或基金代码。");
    }
    state.asset = asset;
    state.rows = [];
    state.page = 0;
    state.range = "ALL";
    state.loading = true;
    $history("historyModal").classList.add("show");
    $history("historyModal").setAttribute("aria-hidden", "false");
    render();
    try {
      const all = [];
      const chunkSize = 1000;
      // Supabase/PostgREST commonly caps a response at 1,000 rows.
      // Fetch in ranges until every available daily bar has been read.
      for (let offset = 0; offset < 50000; offset += chunkSize) {
        const { data: batch, error } = await supabaseClient
          .from("market_prices")
          .select("symbol,trade_date,price_kind,open,high,low,close,volume,amount,change_pct,currency,source,fetched_at")
          .eq("symbol", symbol)
          .order("trade_date", { ascending: false })
          .range(offset, offset + chunkSize - 1);
        if (error) throw error;
        if (!batch || !batch.length) break;
        all.push(...batch);
        if (batch.length < chunkSize) break;
      }
      state.rows = all;
      state.loading = false;
      state.page = 0;
      render();
      if (!all.length) toast("数据库中暂时没有 " + symbol + " 的历史行情。");
    } catch (error) {
      state.loading = false;
      $history("historyBody").innerHTML = '<div class="notice">读取历史行情失败：' +
        escapeHtml(error.message || String(error)) + '</div>';
    }
  }

  $history("closeHistory").addEventListener("click", () => {
    $history("historyModal").classList.remove("show");
    $history("historyModal").setAttribute("aria-hidden", "true");
  });
  $history("historyModal").addEventListener("click", event => {
    if (event.target === $history("historyModal")) $history("closeHistory").click();
  });
  $history("historyBody").addEventListener("click", event => {
    const range = event.target.closest("[data-history-range]");
    if (range) {
      state.range = range.dataset.historyRange;
      state.page = 0;
      render();
      return;
    }
    const page = event.target.closest("[data-history-page]");
    if (page && !page.disabled) {
      const pages = Math.max(1, Math.ceil(rowsForRange().length / PAGE_SIZE));
      state.page = Math.max(0, Math.min(pages - 1, state.page + Number(page.dataset.historyPage)));
      render();
    }
  });
  document.addEventListener("click", event => {
    const button = event.target.closest("[data-detail]");
    if (button) openHistory(button.dataset.detail);
  });
})();
