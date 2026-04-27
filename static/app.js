const state = {
  token: localStorage.getItem("token") || "",
  user: JSON.parse(localStorage.getItem("user") || "null"),
  selectedFundIds: new Set(),
  fundCache: new Map(),
  currentFundId: null,
  currentPage: 1,
  pageSize: 20,
  totalPages: 1,
};

const palette = [
  "#0f62fe",
  "#d7263d",
  "#ff8800",
  "#106f4c",
  "#7a3cff",
  "#008b8b",
  "#464646",
];

async function api(path, options = {}) {
  const headers = {
    "Content-Type": "application/json",
    ...(options.headers || {}),
  };
  if (state.token) {
    headers.Authorization = `Bearer ${state.token}`;
  }
  const response = await fetch(path, { ...options, headers });
  let payload = {};
  try {
    payload = await response.json();
  } catch (_) {
    payload = {};
  }
  if (!response.ok) {
    throw new Error(payload.msg||payload.message || "请求失败");
  }
  return payload;
}

// 控制弹窗打开
function openModal(id) {
  const modal = document.getElementById(id);
  if (modal) {
    modal.classList.add('active');
    document.body.style.overflow = 'hidden'; // 开启弹窗时禁止底层页面滚动
  }
}

// 控制弹窗关闭
function closeModal(id) {
  const modal = document.getElementById(id);
  if (modal) {
    modal.classList.remove('active');
    document.body.style.overflow = ''; // 关闭弹窗时恢复滚动
  }
}

function setAuthMessage(text, isError = false) {
  const el = document.getElementById("authMessage");
  el.textContent = text;
  el.style.color = isError ? "#b42318" : "#5e6f8f";
}

// 核心：控制页面显示逻辑
function updateUserUI() {
  const authPage = document.getElementById("authPage");
  const mainApp = document.getElementById("mainApp");
  const userLabel = document.getElementById("currentUser");

  if (!state.user) {
    // 未登录状态
    authPage.style.display = "flex";
    mainApp.style.display = "none";
  } else {
    // 已登录状态
    authPage.style.display = "none";
    mainApp.style.display = "block"; // 确保这里是 block
    userLabel.textContent = `${state.user.username}（${state.user.role}）`;

    // 权限控制
    if (state.user.role === "admin") {
      document.getElementById("adminPanel")?.classList.remove("hidden");
      loadAdminPanelData();
    } else {
      document.getElementById("adminPanel")?.classList.add("hidden");
    }

    // 自动加载首屏数据
    loadMeta();
    loadFunds(1);
  }
}

function formatPct(value) {
  if (value === null || value === undefined) return "--";
  const cls = Number(value) >= 0 ? "up" : "down";
  return `<span class="${cls}">${Number(value).toFixed(2)}%</span>`;
}

async function loadMeta() {
  try {
    // 1. 从后端获取所有的种类和主题数据
    const meta = await api("/api/funds/meta");

    const typeSelect = document.getElementById("typeFilter");
    const themeSelect = document.getElementById("themeFilter");

    // 2. 【关键步骤】每次加载前，先清空下拉框，只保留“全部”这一个基础选项
    typeSelect.innerHTML = '<option value="">全部</option>';
    themeSelect.innerHTML = '<option value="">全部</option>';

    // 3. 【核心修复】利用 JavaScript 的 Set 对象进行强力去重！
    // 无论后端传来多少个重复的"混合型"，Set 都会自动把它们合并成1个
    const uniqueTypes = [...new Set(meta.types)];
    const uniqueThemes = [...new Set(meta.themes)];

    // 4. 将去重后的干净数据，依次添加到下拉框中
    uniqueTypes.forEach(type => {
      if (type) { // 防止出现空字符串选项
        const option = document.createElement("option");
        option.value = type;
        option.textContent = type;
        typeSelect.appendChild(option);
      }
    });

    uniqueThemes.forEach(theme => {
      if (theme) {
        const option = document.createElement("option");
        option.value = theme;
        option.textContent = theme;
        themeSelect.appendChild(option);
      }
    });

  } catch (error) {
    console.error("加载筛选项失败:", error.message);
  }
}

function selectedTagText() {
  const values = [...state.selectedFundIds]
    .map((id) => state.fundCache.get(id))
    .filter(Boolean)
    .map((f) => `<span class="tag">${f.code} ${f.name}</span>`);
  document.getElementById("selectedFunds").innerHTML =
    values.join("") || '<span class="hint">当前未选择基金</span>';
}

async function loadFunds(page = 1) {
  state.currentPage = page;
  const query = new URLSearchParams({
    type: document.getElementById("typeFilter").value,
    theme: document.getElementById("themeFilter").value,
    perf_field: document.getElementById("perfField").value,
    perf_min: document.getElementById("perfMin").value || "-100",
    keyword: document.getElementById("keywordInput").value.trim(),
    size: state.pageSize,            // 动态读取每页条数
    page: state.currentPage,         // 动态读取当前页码
    sort_by: "performance_1y",
    order: "desc",
  });

  const data = await api(`/api/funds?${query.toString()}`);
  const body = document.getElementById("fundTableBody");
  body.innerHTML = "";

  // 渲染表格数据
  data.items.forEach((fund) => {
    state.fundCache.set(fund.id, fund);
    const checked = state.selectedFundIds.has(fund.id) ? "checked" : "";
    const row = document.createElement("tr");
    row.innerHTML = `
      <td><input type="checkbox" class="compare-check" data-id="${fund.id}" ${checked} /></td>
      <td>${fund.code}</td>
      <td>${fund.name}</td>
      <td>${fund.type}</td>
      <td>${fund.theme}</td>
      <td>${fund.latest_nav.toFixed(4)}</td>
      <td>${fund.latest_valuation.toFixed(4)}</td>
      <td>${formatPct(fund.performance_1y)}</td>
      <td><button class="view-btn" data-id="${fund.id}">详情</button></td>
    `;
    body.appendChild(row);
  });

  // 👇 更新分页 UI 显示
  state.totalPages = data.pages || 1;
  document.getElementById("pageInfo").textContent = `第 ${data.page} / ${data.pages} 页（共 ${data.total} 条）`;
  document.getElementById("prevPageBtn").disabled = data.page <= 1;
  document.getElementById("nextPageBtn").disabled = data.page >= data.pages;

  // 重新绑定按钮事件
  document.querySelectorAll(".compare-check").forEach((el) => {
    // ... 原来的逻辑保持不变，用于对比复选框
    el.addEventListener("change", (event) => {
      const id = Number(event.target.dataset.id);
      if (event.target.checked) {
        if (state.selectedFundIds.size >= 6) {
          event.target.checked = false;
          alert("最多比较6只基金");
          return;
        }
        state.selectedFundIds.add(id);
      } else {
        state.selectedFundIds.delete(id);
      }
      selectedTagText();
    });
  });

  document.querySelectorAll(".view-btn").forEach((el) => {
    el.addEventListener("click", async (event) => {
      const id = Number(event.target.dataset.id);
      await showFundDetail(id);
    });
  });

  selectedTagText();
}

function renderFundDetail(detail) {
  document.getElementById("fundDetailBox").innerHTML = `
    <div class="detail-grid">
      <p><strong>基金代码：</strong>${detail.code}</p>
      <p><strong>基金名称：</strong>${detail.name}</p>
      <p><strong>基金类型：</strong>${detail.type}</p>
      <p><strong>基金主题：</strong>${detail.theme}</p>
      <p><strong>基金公司：</strong>${detail.company}</p>
      <p><strong>最新估值：</strong>${detail.latest_valuation.toFixed(4)}</p>
      <p><strong>最新净值：</strong>${detail.latest_nav.toFixed(4)}</p>
      <p><strong>近1月：</strong>${formatPct(detail.returns["1m"])}</p>
      <p><strong>近3月：</strong>${formatPct(detail.returns["3m"])}</p>
      <p><strong>近6月：</strong>${formatPct(detail.returns["6m"])}</p>
      <p><strong>近1年：</strong>${formatPct(detail.returns["1y"])}</p>
    </div>
  `;
}

function renderHistory(history) {
  const body = document.getElementById("historyTableBody");
  body.innerHTML = history.items
    .map(
      (item) => `
      <tr>
        <td>${item.date}</td>
        <td>${Number(item.nav).toFixed(4)}</td>
        <td>${Number(item.acc_nav).toFixed(4)}</td>
        <td>${formatPct(item.daily_return)}</td>
      </tr>
    `
    )
    .join("");
}

function drawLineChart(canvasId, labels, seriesList, options = {}) {
  const canvas = document.getElementById(canvasId);
  const ctx = canvas.getContext("2d");
  const width = canvas.clientWidth;
  const height = 260;
  const dpr = window.devicePixelRatio || 1;
  canvas.width = Math.floor(width * dpr);
  canvas.height = Math.floor(height * dpr);
  ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
  ctx.clearRect(0, 0, width, height);

  const left = 48;
  const right = 20;
  const top = 24;
  const bottom = 34;
  const chartW = width - left - right;
  const chartH = height - top - bottom;

  const values = [];
  seriesList.forEach((series) => {
    series.values.forEach((v) => {
      if (v !== null && v !== undefined) values.push(Number(v));
    });
  });

  if (labels.length < 2 || values.length === 0) {
    ctx.fillStyle = "#5e6f8f";
    ctx.fillText("暂无可绘制数据", 14, 24);
    return;
  }

  let minV = Math.min(...values);
  let maxV = Math.max(...values);
  if (minV === maxV) {
    minV -= 1;
    maxV += 1;
  }
  const pad = (maxV - minV) * 0.15;
  minV -= pad;
  maxV += pad;

  const toX = (idx) => left + (idx / (labels.length - 1)) * chartW;
  const toY = (val) => top + ((maxV - val) / (maxV - minV)) * chartH;

  ctx.strokeStyle = "#dfe7f3";
  ctx.lineWidth = 1;
  for (let i = 0; i <= 5; i += 1) {
    const y = top + (chartH * i) / 5;
    ctx.beginPath();
    ctx.moveTo(left, y);
    ctx.lineTo(left + chartW, y);
    ctx.stroke();
  }

  ctx.fillStyle = "#5e6f8f";
  ctx.font = "12px Segoe UI";
  const unit = options.unit === undefined ? "%" : options.unit;
  const decimals = options.decimals === undefined ? 1 : options.decimals;
  for (let i = 0; i <= 5; i += 1) {
    const value = maxV - ((maxV - minV) * i) / 5;
    const text = unit ? `${value.toFixed(decimals)}${unit}` : value.toFixed(decimals);
    ctx.fillText(text, 4, top + (chartH * i) / 5 + 4);
  }

  const tickCount = Math.min(6, labels.length - 1);
  for (let i = 0; i <= tickCount; i += 1) {
    const idx = Math.floor((labels.length - 1) * (i / tickCount));
    const x = toX(idx);
    const text = labels[idx].slice(5);
    ctx.fillText(text, x - 16, height - 10);
  }

  seriesList.forEach((series, idx) => {
    ctx.strokeStyle = series.color || palette[idx % palette.length];
    ctx.lineWidth = 2;
    ctx.beginPath();
    let started = false;
    series.values.forEach((raw, i) => {
      if (raw === null || raw === undefined) {
        started = false;
        return;
      }
      const x = toX(i);
      const y = toY(Number(raw));
      if (!started) {
        ctx.moveTo(x, y);
        started = true;
      } else {
        ctx.lineTo(x, y);
      }
    });
    ctx.stroke();
  });

  let legendX = left;
  const legendY = 10;
  seriesList.forEach((series, idx) => {
    const color = series.color || palette[idx % palette.length];
    ctx.fillStyle = color;
    ctx.fillRect(legendX, legendY, 12, 8);
    ctx.fillStyle = "#324b76";
    ctx.fillText(series.name, legendX + 16, legendY + 8);
    legendX += 16 + ctx.measureText(series.name).width + 16;
  });
}

function drawNavChart(historyItems) {
  const asc = [...historyItems].reverse();
  drawLineChart("navCanvas", asc.map((x) => x.date), [
    {
      name: "单位净值",
      color: "#0f62fe",
      values: asc.map((x) => Number(x.nav)),
    },
    {
      name: "累计净值",
      color: "#ff8800",
      values: asc.map((x) => Number(x.acc_nav)),
    },
  ], { unit: "", decimals: 3 });
}

async function showFundDetail(fundId) {
  state.currentFundId = fundId;

  // 1. 先把详情弹窗打开（让用户看到正在加载）
  openModal("detailModal");
  document.getElementById("fundDetailBox").innerHTML = '<p class="hint">正在努力加载数据中...</p>';

  try {
    const [detail, trend, history] = await Promise.all([
      api(`/api/funds/${fundId}`),
      api(`/api/funds/${fundId}/trend?days=365`),
      api(`/api/funds/${fundId}/history?size=60`),
    ]);

    // 2. 渲染文字数据
    renderFundDetail(detail);
    renderHistory(history);

    // 3. 渲染图表（给 100ms 延迟，确保弹窗完全显示后 canvas 才有宽度进行绘图）
    setTimeout(() => {
      drawLineChart("trendCanvas", trend.labels, [
        { name: detail.name, values: trend.series.fund, color: "#0f62fe" },
        { name: "同类平均", values: trend.series.category_avg, color: "#106f4c" },
        { name: "沪深300", values: trend.series.csi300, color: "#d7263d" },
      ]);
      drawNavChart(history.items);
    }, 100);

  } catch (error) {
    closeModal("detailModal"); // 失败时关闭弹窗
    alert("加载详情失败: " + error.message);
  }
}

async function compareFunds() {
  const ids = [...state.selectedFundIds];
  if (ids.length < 2) {
    alert("请至少选择2只基金进行对比");
    return;
  }

  try {
    // 1. 先打开对比弹窗
    openModal("compareModal");

    // 2. 请求对比数据
    const result = await api("/api/funds/compare", {
      method: "POST",
      body: JSON.stringify({ fund_ids: ids, days: 365 }),
    });

    // 3. 渲染对比表格
    document.getElementById("compareTableBody").innerHTML = result.funds
      .map(f => `
        <tr>
          <td>${f.code}</td><td>${f.name}</td><td>${f.type}</td><td>${f.theme}</td><td>${f.company}</td>
          <td>${formatPct(f.performance_1m)}</td><td>${formatPct(f.performance_3m)}</td>
          <td>${formatPct(f.performance_6m)}</td><td>${formatPct(f.performance_1y)}</td>
        </tr>
      `).join("");

    // 4. 渲染对比图表
    const seriesList = result.series.map((item, idx) => ({
      name: item.fund_name,
      values: item.values,
      color: palette[idx % palette.length],
    }));
    seriesList.push({ name: "沪深300", values: result.csi300, color: "#222" });

    // 延时绘制确保 Canvas 宽度正确
    setTimeout(() => {
      drawLineChart("compareCanvas", result.labels, seriesList);
    }, 150);

  } catch (error) {
    closeModal("compareModal");
    alert(error.message);
  }
}

// 登录函数
async function login(event) {
  event.preventDefault();
  try {
    const data = await api("/api/auth/login", {
      method: "POST",
      body: JSON.stringify({
        username: document.getElementById("loginUsername").value.trim(),
        password: document.getElementById("loginPassword").value,
      }),
    });

    state.token = data.token;
    state.user = data.user;
    localStorage.setItem("token", state.token);
    localStorage.setItem("user", JSON.stringify(state.user));

    setAuthMessage("登录成功，正在进入系统...");

    // 核心切换
    updateUserUI();

  } catch (error) {
    setAuthMessage(error.message, true);
  }
}

async function register(event) {
  event.preventDefault();
  try {
    await api("/api/auth/register", {
      method: "POST",
      body: JSON.stringify({
        username: document.getElementById("registerUsername").value.trim(),
        password: document.getElementById("registerPassword").value,
      }),
    });
    setAuthMessage("注册成功，请登录");
  } catch (error) {
    setAuthMessage(error.message, true);
  }
}

function logout() {
  state.token = "";
  state.user = null;
  localStorage.removeItem("token");
  localStorage.removeItem("user");
  updateUserUI();
  setAuthMessage("已退出登录");
}

async function loadAdminPanelData() {
  if (!state.user || state.user.role !== "admin") return;
  try {
    const [jobs, quotes, news] = await Promise.all([
      api("/api/admin/crawler/jobs?limit=10"),
      api("/api/admin/quotes/latest?limit=10"),
      api("/api/admin/news/latest?limit=10"),
    ]);

    document.getElementById("jobTableBody").innerHTML = jobs.items
      .map(
        (j) => `
        <tr>
          <td>${j.id}</td>
          <td>${j.status}</td>
          <td>${j.message || ""}</td>
          <td>${(j.created_at || "").replace("T", " ").slice(0, 19)}</td>
        </tr>
      `
      )
      .join("");

    document.getElementById("quoteTableBody").innerHTML = quotes.items
      .map(
        (q) => `
        <tr>
          <td>${q.symbol}</td>
          <td>${q.name}</td>
          <td>${Number(q.price).toFixed(2)}</td>
          <td>${formatPct(q.change_pct)}</td>
          <td>${(q.quote_time || "").replace("T", " ").slice(0, 19)}</td>
        </tr>
      `
      )
      .join("");

    document.getElementById("newsList").innerHTML = news.items
      .map(
        (n) =>
          `<li><strong>${n.title}</strong>：${n.summary} <span class="hint">(${n.source})</span></li>`
      )
      .join("");
  } catch (error) {
    document.getElementById("crawlerMessage").textContent = error.message;
  }
}

async function startCrawler() {
  try {
    document.getElementById("crawlerMessage").textContent = "爬虫任务启动中...";
    await api("/api/admin/crawler/start", { method: "POST" });
    document.getElementById("crawlerMessage").textContent = "爬虫已启动，正在刷新数据...";
    setTimeout(loadAdminPanelData, 1600);
  } catch (error) {
    document.getElementById("crawlerMessage").textContent = error.message;
  }
}

// 修改 bindEvents，移除两个同名函数的冲突
function bindEvents() {
    // 1. 登录、注册、退出...
    document.getElementById("loginForm").addEventListener("submit", login);
    document.getElementById("registerForm").addEventListener("submit", register);
    document.getElementById("logoutBtn").addEventListener("click", logout);

    // 2. 核心功能按钮...
    document.getElementById("searchBtn").addEventListener("click", () => loadFunds(1));

    const compareBtn = document.getElementById("compareBtn");
    if (compareBtn) compareBtn.addEventListener("click", compareFunds);

    const startCrawlerBtn = document.getElementById("startCrawlerBtn");
    if (startCrawlerBtn) startCrawlerBtn.addEventListener("click", startCrawler);

    // ==========================================
    // 🌟 3. 这里是所有弹窗的关闭按钮绑定（重点检查这里）
    // ==========================================

    // 关闭基金详情弹窗
    const closeDetailBtn = document.getElementById("closeDetailBtn");
    if (closeDetailBtn) {
        closeDetailBtn.addEventListener("click", () => closeModal("detailModal"));
    }

    // 👇 【关键修复】关闭对比分析弹窗
    const closeCompareBtn = document.getElementById("closeCompareBtn");
    if (closeCompareBtn) {
        closeCompareBtn.addEventListener("click", () => closeModal("compareModal"));
    }
    // ==========================================

    // 4. 分页控制...
    document.getElementById("prevPageBtn").addEventListener("click", () => {
        if (state.currentPage > 1) loadFunds(state.currentPage - 1);
    });
    document.getElementById("nextPageBtn").addEventListener("click", () => {
        if (state.currentPage < state.totalPages) loadFunds(state.currentPage + 1);
    });

    const pageSizeSelect = document.getElementById("pageSizeSelect");
    if (pageSizeSelect) {
        pageSizeSelect.addEventListener("change", (e) => {
            state.pageSize = e.target.value;
            loadFunds(1);
        });
    }
}

async function init() {
  bindEvents();
  updateUserUI();
  await loadMeta();
  await loadFunds(1); // 初始化时加载第一页
}

init().catch((error) => {
  setAuthMessage(error.message, true);
});
