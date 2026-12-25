(function () {
  "use strict";

  const $ = (selector) => document.querySelector(selector);
  const $$ = (selector) => Array.from(document.querySelectorAll(selector));
  const cases = window.SELECTION_CASES;

  let uploadedRows = null;
  let uploadedName = "上传数据";
  let latestResult = null;
  let recalcTimer = null;

  const cleanupTerms = {
    electronic: ["electric", "automatic", "rechargeable", "battery", "smart", "camera", "充电", "电动", "电池"],
    bulky: ["furniture", "floor cleaner", "vacuum", "mop bucket", "浴缸", "泳池", "大件"]
  };

  function quantile(sorted, q) {
    if (!sorted.length) return 0;
    if (sorted.length === 1) return sorted[0];
    const pos = (sorted.length - 1) * q;
    const lo = Math.floor(pos);
    const hi = Math.ceil(pos);
    if (lo === hi) return sorted[lo];
    return sorted[lo] + (sorted[hi] - sorted[lo]) * (pos - lo);
  }

  function median(values) {
    const sorted = values.filter(Number.isFinite).sort((a, b) => a - b);
    return quantile(sorted, 0.5);
  }

  function band(value, bands, fallback = 1) {
    for (const entry of bands) {
      if ("min" in entry && value >= entry.min) return entry.score;
      if ("max" in entry && value <= entry.max) return entry.score;
    }
    return fallback;
  }

  function fbaFee(price) {
    if (price <= 12) return 3.5;
    if (price <= 25) return 4.5;
    if (price <= 40) return 5.5;
    return 7;
  }

  function parseNumber(value) {
    if (typeof value === "number") return Number.isFinite(value) ? value : null;
    if (!value) return null;
    const cleaned = String(value).replace(/[$,%\s,]/g, "");
    const parsed = Number(cleaned);
    return Number.isFinite(parsed) ? parsed : null;
  }

  function parseCsv(text) {
    const rows = [];
    let row = [];
    let cell = "";
    let quoted = false;
    const source = text.replace(/^\uFEFF/, "");
    for (let i = 0; i < source.length; i += 1) {
      const char = source[i];
      const next = source[i + 1];
      if (char === '"' && quoted && next === '"') {
        cell += '"';
        i += 1;
      } else if (char === '"') {
        quoted = !quoted;
      } else if (char === "," && !quoted) {
        row.push(cell);
        cell = "";
      } else if ((char === "\n" || char === "\r") && !quoted) {
        if (char === "\r" && next === "\n") i += 1;
        row.push(cell);
        if (row.some((item) => item.trim() !== "")) rows.push(row);
        row = [];
        cell = "";
      } else {
        cell += char;
      }
    }
    row.push(cell);
    if (row.some((item) => item.trim() !== "")) rows.push(row);

    if (rows.length < 2) throw new Error("CSV 中没有可读取的数据行。");
    const headers = rows[0].map((item) => item.trim());
    return rows.slice(1).map((values) => Object.fromEntries(
      headers.map((header, index) => [header, (values[index] || "").trim()])
    ));
  }

  function normalizeRows(rawRows) {
    return rawRows.map((row) => ({
      category: row.category || [row.species, row.subcat].filter(Boolean).join(" ").trim(),
      title: row.title || row.leaf_name || "",
      asin: row.asin || row.sku || "",
      price_usd: parseNumber(row.price_usd ?? row.price),
      month_sold_est: parseNumber(row.month_sold_est),
      review_num: parseNumber(row.review_num ?? row.reviews),
      month_sales_est_usd: parseNumber(row.month_sales_est_usd),
      rating: parseNumber(row.rating ?? row.goods_score),
      listed_date: row.listed_date || row.on_sale_time || "",
      leaf_name: row.leaf_name || "",
      final_keep: row.final_keep,
      logistics_score: parseNumber(row.logistics_score),
      supply_score: parseNumber(row.supply_score),
      purchase_cost_usd: parseNumber(row.purchase_cost_usd)
    })).filter((row) =>
      row.category &&
      row.price_usd !== null &&
      row.month_sold_est !== null &&
      row.review_num !== null &&
      row.month_sales_est_usd !== null
    );
  }

  function cleanRows(rows) {
    const hasFinalKeep = rows.some((row) => row.final_keep !== undefined && row.final_keep !== "");
    if (hasFinalKeep) {
      return {
        kept: rows.filter((row) => String(row.final_keep).toLowerCase() === "true"),
        dropped: rows.filter((row) => String(row.final_keep).toLowerCase() !== "true"),
        mode: "沿用数据中的 final_keep 标记"
      };
    }

    const kept = [];
    const dropped = [];
    rows.forEach((row) => {
      const text = `${row.category} ${row.title} ${row.leaf_name}`.toLowerCase();
      const electronic = cleanupTerms.electronic.find((term) => text.includes(term));
      const bulky = cleanupTerms.bulky.find((term) => text.includes(term));
      if (electronic || bulky) {
        dropped.push(row);
      } else {
        kept.push(row);
      }
    });
    return { kept, dropped, mode: "按通用关键词清洗" };
  }

  function readWeights() {
    const weights = {};
    $$("input[data-weight]").forEach((input) => {
      weights[input.dataset.weight] = Number(input.value);
    });
    return weights;
  }

  function normalizeWeights(weights) {
    const total = Object.values(weights).reduce((sum, value) => sum + value, 0);
    if (!total) return { demand: 1, competition: 0, margin: 0, differentiation: 0, logistics: 0, supply: 0 };
    return Object.fromEntries(Object.entries(weights).map(([key, value]) => [key, value / total]));
  }

  function analyze(rawInput, caseConfig, params) {
    const rows = normalizeRows(rawInput);
    const cleaned = cleanRows(rows);
    const kept = cleaned.kept;
    const groups = new Map();
    kept.forEach((row) => {
      if (!groups.has(row.category)) groups.set(row.category, []);
      groups.get(row.category).push(row);
    });

    const normalizedWeights = normalizeWeights(params.weights);
    const overhead = 0.08 + 0.15 + 0.12 + 0.03;
    const categories = [];

    groups.forEach((items, category) => {
      const prices = items.map((row) => row.price_usd).sort((a, b) => a - b);
      const solds = items.map((row) => row.month_sold_est);
      const reviews = items.map((row) => row.review_num);
      const sales = items.map((row) => row.month_sales_est_usd);
      const totalSales = sales.reduce((sum, value) => sum + value, 0);
      const totalSold = solds.reduce((sum, value) => sum + value, 0);
      const meanPrice = prices.reduce((sum, value) => sum + value, 0) / prices.length;
      const variance = prices.reduce((sum, value) => sum + Math.pow(value - meanPrice, 2), 0) / prices.length;
      const cv = meanPrice ? Math.sqrt(variance) / meanPrice : 0;
      const entryPrice = quantile(prices, 0.75);
      const medSold = median(solds);
      const medReviews = median(reviews);
      const headShare = totalSales ? Math.max(...sales) / totalSales : 1;
      const costValues = items.map((row) => row.purchase_cost_usd).filter(Number.isFinite);
      const purchaseCost = costValues.length
        ? median(costValues)
        : (caseConfig.realCost?.[category] ?? entryPrice * 0.25);
      const netMargin = entryPrice
        ? (entryPrice - purchaseCost - entryPrice * overhead - fbaFee(entryPrice)) / entryPrice
        : 0;

      let logistics;
      if (caseConfig.logistics === "global5") {
        logistics = 5;
      } else {
        const scores = items.map((row) => row.logistics_score).filter(Number.isFinite);
        logistics = scores.length ? Math.round(median(scores)) : (caseConfig.logistics === "global3" ? 3 : 3);
      }
      let supply;
      if (caseConfig.supply === "global3") {
        supply = 3;
      } else {
        const scores = items.map((row) => row.supply_score).filter(Number.isFinite);
        supply = scores.length ? Math.round(median(scores)) : 3;
      }

      const dimensions = {
        demand: band(medSold, [{ min: 200, score: 5 }, { min: 100, score: 4 }, { min: 50, score: 3 }, { min: 20, score: 2 }]),
        competition: Math.min(
          band(medReviews, [{ max: 500, score: 5 }, { max: 2000, score: 4 }, { max: 3000, score: 3 }, { max: 10000, score: 2 }]),
          band(headShare, [{ max: 0.3, score: 5 }, { max: 0.5, score: 4 }, { max: 0.7, score: 3 }, { max: 0.85, score: 2 }])
        ),
        margin: band(netMargin, [{ min: 0.25, score: 5 }, { min: 0.2, score: 4 }, { min: 0.15, score: 3 }, { min: 0.1, score: 2 }]),
        differentiation: band(cv, [{ min: 0.45, score: 5 }, { min: 0.3, score: 4 }, { min: 0.15, score: 3 }], 2),
        logistics,
        supply
      };
      const weighted = Object.entries(normalizedWeights)
        .reduce((sum, [key, weight]) => sum + dimensions[key] * weight, 0);
      const lowDimensions = Object.entries(dimensions).filter(([, value]) => value < params.veto);
      categories.push({
        category,
        n: items.length,
        entryPrice,
        medPrice: median(prices),
        medSold,
        medReviews,
        headShare,
        cv,
        netMargin,
        capacityPass: totalSold * params.share >= params.targetSales,
        dimensions,
        weighted,
        lowDimensions,
        vetoed: lowDimensions.length > 0
      });
    });

    categories.sort((a, b) => {
      if (a.vetoed !== b.vetoed) return a.vetoed ? 1 : -1;
      return b.weighted - a.weighted;
    });
    let rank = 0;
    categories.forEach((item) => {
      if (!item.vetoed) {
        rank += 1;
        item.rank = rank;
      } else {
        item.rank = null;
      }
    });

    return {
      rawCount: rows.length,
      keptCount: kept.length,
      droppedCount: cleaned.dropped.length,
      cleanMode: cleaned.mode,
      categories,
      winner: categories.find((item) => !item.vetoed) || null
    };
  }

  function currency(value) {
    return `$${value.toFixed(2)}`;
  }

  function percent(value) {
    return `${(value * 100).toFixed(1)}%`;
  }

  function renderResult(result, caseConfig) {
    latestResult = result;
    $("#metricRaw").textContent = `${result.rawCount} 条`;
    $("#metricKept").textContent = `${result.keptCount} 条`;
    $("#metricCategories").textContent = `${result.categories.length} 类`;
    $("#metricWinner").textContent = result.winner ? displayCategory(result.winner.category) : "无候选";
    $("#caseSource").textContent = caseConfig.source;
    $("#caseName").textContent = caseConfig.name;
    $("#caseSubtitle").textContent = caseConfig.subtitle;
    $("#funnel").innerHTML = [
      `原始 ${result.rawCount}`,
      `清洗后 ${result.keptCount}`,
      `类目 ${result.categories.length}`,
      `通过 ${result.categories.filter((item) => !item.vetoed).length}`
    ].map((text) => `<span>${escapeHtml(text)}</span>`).join("");

    const body = result.categories.map((item) => {
      const rank = item.rank ? String(item.rank) : "—";
      const status = item.vetoed
        ? `<span class="badge veto">否决：${item.lowDimensions.map(([key]) => dimensionName(key)).join("、")}</span>`
        : `<span class="badge pass">${item.capacityPass ? "容量过线" : "容量偏低"}</span>`;
      return `<tr class="${!item.vetoed && item.rank === 1 ? "winner" : ""}">
        <td>${rank}</td>
        <td>${escapeHtml(displayCategory(item.category))}</td>
        <td>${item.weighted.toFixed(2)}</td>
        <td>${currency(item.entryPrice)}</td>
        <td>${percent(item.netMargin)}</td>
        <td>${Math.round(item.medReviews).toLocaleString("zh-CN")}</td>
        <td>${status}</td>
      </tr>`;
    }).join("");
    $("#rankingBody").innerHTML = body;

    const winner = result.winner;
    if (!winner) {
      $("#explanation").innerHTML = "<p>当前规则下没有类目通过全部条件。可以降低否决线或调整清洗规则后重算。</p>";
      return;
    }
    const sortedDims = Object.entries(winner.dimensions).sort((a, b) => b[1] - a[1]);
    const strongest = sortedDims.slice(0, 3).map(([key, value]) => `${dimensionName(key)} ${value} 分`).join("、");
    const weakest = sortedDims[sortedDims.length - 1];
    const cards = result.categories
      .filter((item) => !item.vetoed)
      .slice(0, 4)
      .map((item) => {
        const rows = Object.entries(item.dimensions).map(([key, value]) => `
          <div class="score-row">
            <span>${dimensionName(key)}</span>
            <div class="bar"><i style="width:${value * 20}%"></i></div>
            <strong>${value}</strong>
          </div>`).join("");
        return `<div class="score-card"><h4>${escapeHtml(displayCategory(item.category))}</h4>${rows}</div>`;
      }).join("");

    $("#explanation").innerHTML = `
      <p><strong>${escapeHtml(displayCategory(winner.category))}</strong> 当前排名第一，加权得分 ${winner.weighted.toFixed(2)}。主要优势为${escapeHtml(strongest)}；相对较弱的是${escapeHtml(dimensionName(weakest[0]))} ${weakest[1]} 分。</p>
      <p>清洗方式：${escapeHtml(result.cleanMode)}。净毛利按 38% 综合费率和 FBA 档费计算；采购成本优先使用数据中的实价，没有实价时按售价的 25% 估算。</p>
      <div class="score-grid">${cards}</div>`;

    const vetoCount = result.categories.filter((item) => item.vetoed).length;
    const suggestions = [
      `核实 ${escapeHtml(displayCategory(winner.category))} 的采购价、体积重量、认证和供应商交期。`,
      "补充至少 20 条同类竞品数据，并重新检查排名是否稳定。",
      "确认利润和供应链后，再进入营销尽调与小规模测试。",
    ];
    $("#decisionBox").innerHTML = `
      <div>
        <span class="mini-label">下一步建议</span>
        <h3>${escapeHtml(displayCategory(winner.category))} 可以进入验证，但还不能直接备货</h3>
      </div>
      <ol>${suggestions.map((item) => `<li>${item}</li>`).join("")}</ol>
      <p class="decision-note">当前共有 ${vetoCount} 个类目触发短板否决；容量判断使用 ${Math.round(Number($("#share").value) * 100)}% 份额和 ${Number($("#targetSales").value)} 件月销目标。</p>`;
  }

  function escapeHtml(value) {
    return String(value)
      .replaceAll("&", "&amp;")
      .replaceAll("<", "&lt;")
      .replaceAll(">", "&gt;")
      .replaceAll('"', "&quot;")
      .replaceAll("'", "&#039;");
  }

  function dimensionName(key) {
    return {
      demand: "需求规模",
      competition: "竞争强度",
      margin: "毛利空间",
      differentiation: "差异化空间",
      logistics: "物流合规",
      supply: "供应链可控"
    }[key] || key;
  }

  function displayCategory(key) {
    return {
      "cat collars": "猫项圈",
      "cat feeding": "猫喂食",
      "cat grooming": "猫美容",
      "cat toys": "猫玩具",
      "dog collars": "狗项圈",
      "dog feeding": "狗喂食",
      "dog grooming": "狗美容",
      "dog toys": "狗玩具",
      "disposable face towels": "一次性洁面巾",
      "washing machine cleaner tablets": "洗衣机清洁块",
      "Dog poop bags": "狗拾便袋",
      "Pee pads": "宠物尿垫",
      "Pet wipes": "宠物湿巾",
      "Stain and odor remover": "除渍除味剂",
      "Dog shampoo": "狗洗发水",
      "Cat shampoo": "猫洗发水",
      "Dog slow feeder": "狗慢食碗",
      "Cat slow feeder": "猫慢食碗"
    }[key] || key;
  }

  function currentCase() {
    const key = $("#dataset").value;
    if (key === "upload") {
      if (!uploadedRows) throw new Error("请先上传 CSV 文件。");
      return {
        source: "用户上传数据",
        name: uploadedName,
        subtitle: `共读取 ${uploadedRows.length} 条商品记录。`,
        rows: uploadedRows,
        realCost: {},
        logistics: "row",
        supply: "row"
      };
    }
    return cases[key];
  }

  function runAnalysis() {
    const status = $("#runStatus");
    try {
      const caseConfig = currentCase();
      const weights = readWeights();
      const params = {
        weights,
        targetSales: Number($("#targetSales").value),
        share: Number($("#share").value),
        veto: Number($("#veto").value)
      };
      const result = analyze(caseConfig.rows, caseConfig, params);
      renderResult(result, caseConfig);
      status.textContent = `结果已更新：${result.keptCount} 条有效商品。`;
    } catch (error) {
      status.textContent = error.message;
    }
  }

  function scheduleAnalysis() {
    window.clearTimeout(recalcTimer);
    $("#runStatus").textContent = "参数已变化，正在重新计算...";
    recalcTimer = window.setTimeout(runAnalysis, 120);
  }

  function downloadResults() {
    if (!latestResult) return;
    const header = ["排名", "类目", "加权得分", "样本数", "切入价USD", "净毛利率", "评论中位数", "状态"];
    const rows = latestResult.categories.map((item) => [
      item.rank || "",
      displayCategory(item.category),
      item.weighted.toFixed(3),
      item.n,
      item.entryPrice.toFixed(2),
      (item.netMargin * 100).toFixed(1) + "%",
      Math.round(item.medReviews),
      item.vetoed ? "否决:" + item.lowDimensions.map(([key]) => dimensionName(key)).join("/") : "通过"
    ]);
    const csv = "\uFEFF" + [header, ...rows]
      .map((row) => row.map((cell) => `"${String(cell).replaceAll('"', '""')}"`).join(","))
      .join("\r\n");
    const blob = new Blob([csv], { type: "text/csv;charset=utf-8" });
    const url = URL.createObjectURL(blob);
    const anchor = document.createElement("a");
    anchor.href = url;
    anchor.download = "选品排名结果.csv";
    anchor.click();
    URL.revokeObjectURL(url);
  }

  function syncWeights() {
    const weights = readWeights();
    const total = Object.values(weights).reduce((sum, value) => sum + value, 0);
    $$(".weight-row").forEach((row) => {
      row.querySelector("output").textContent = row.querySelector("input").value;
    });
    $("#weightTotal").textContent = String(total);
  }

  function updateLabels() {
    $("#targetSalesValue").textContent = `${$("#targetSales").value} 件`;
    syncWeights();
    $("#uploadField").hidden = $("#dataset").value !== "upload";
  }

  $("#dataset").addEventListener("change", () => {
    updateLabels();
    if ($("#dataset").value !== "upload") runAnalysis();
  });

  $("#csvFile").addEventListener("change", async (event) => {
    const file = event.target.files[0];
    if (!file) return;
    try {
      const text = await file.text();
      const parsed = parseCsv(text);
      uploadedRows = normalizeRows(parsed);
      if (!uploadedRows.length) {
        throw new Error("没有识别到必填列或有效数字，请检查 CSV 表头。");
      }
      uploadedName = file.name.replace(/\.[^.]+$/, "");
      $("#runStatus").textContent = `已读取 ${uploadedRows.length} 条记录，点击“重新计算”。`;
    } catch (error) {
      uploadedRows = null;
      $("#runStatus").textContent = error.message;
    }
  });

  $$("input[type='range']").forEach((input) => {
    input.addEventListener("input", () => {
      updateLabels();
      scheduleAnalysis();
    });
  });
  $("#share").addEventListener("change", scheduleAnalysis);
  $("#veto").addEventListener("change", scheduleAnalysis);
  $("#runButton").addEventListener("click", runAnalysis);
  $("#downloadButton").addEventListener("click", downloadResults);

  const requestedCase = new URLSearchParams(window.location.search).get("case");
  if (requestedCase && cases[requestedCase]) {
    $("#dataset").value = requestedCase;
  }
  updateLabels();
  runAnalysis();

  const viewButtons = Array.from(document.querySelectorAll("[data-view-target]"));
  const appViews = Array.from(document.querySelectorAll(".app-view"));
  const setView = (target) => {
    appViews.forEach((view) => view.classList.toggle("active", view.id === `view-${target}`));
    viewButtons.forEach((button) => button.classList.toggle("active", button.dataset.viewTarget === target));
    window.scrollTo({ top: 0, behavior: "smooth" });
  };
  viewButtons.forEach((button) => button.addEventListener("click", () => setView(button.dataset.viewTarget)));
  document.querySelectorAll("[data-view-link]").forEach((link) => {
    link.addEventListener("click", (event) => {
      event.preventDefault();
      setView(link.dataset.viewLink);
    });
  });
  const requestedView = new URLSearchParams(window.location.search).get("view");
  if (requestedView === "about" || requestedView === "files") setView(requestedView);

})();
