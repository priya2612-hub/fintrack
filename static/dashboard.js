const API = { summary: "/api/summary", expenses: "/api/expenses", budget: "/api/budget" };
const $ = (id) => document.getElementById(id);
const inr = (n) => "₹" + Number(n || 0).toLocaleString("en-IN", { maximumFractionDigits: 0 });
const CAT_COLORS = { Food: "#3b82f6", Rent: "#f97316", Travel: "#10b981", Shopping: "#f5a623", Bills: "#ec6fa0", Other: "#8b5cf6" };
const colorOf = (c) => CAT_COLORS[c] || "#8b5cf6";
const thisMonth = () => new Date().toISOString().slice(0, 7);

Chart.defaults.color = "#9a9aa3";
Chart.defaults.borderColor = "#2c2c30";

let month = thisMonth();
let pieChart = null, barChart = null;
let allRows = [], showAll = false, lastSummary = null;

function shiftMonth(m, delta) {
  const [y, mo] = m.split("-").map(Number);
  const d = new Date(y, mo - 1 + delta, 1);
  return d.getFullYear() + "-" + String(d.getMonth() + 1).padStart(2, "0");
}

function predictNext(values) {
  const n = values.length;
  if (n === 0) return 0;
  if (n === 1) return values[0];
  const mx = (n - 1) / 2;
  const my = values.reduce((a, b) => a + b, 0) / n;
  let num = 0, den = 0;
  values.forEach((y, x) => { num += (x - mx) * (y - my); den += (x - mx) ** 2; });
  const slope = num / den;
  return Math.max(my + slope * (n - mx), 0);
}

async function api(url, options = {}) {
  const res = await fetch(url, { headers: { "Content-Type": "application/json" }, ...options });
  const data = await res.json().catch(() => ({}));
  if (!res.ok) throw new Error(data.error || "Request failed");
  return data;
}

async function load() {
  const label = new Date(month + "-01").toLocaleString("en-IN", { month: "short" });
  $("monthLabel").textContent = ", " + label;
  $("thisMonthBtn").classList.toggle("selected", month === thisMonth());
  $("lastMonthBtn").classList.toggle("selected", month === shiftMonth(thisMonth(), -1));
  try {
    const [summary, expenses] = await Promise.all([
      api(API.summary + "?month=" + month),
      api(API.expenses + "?month=" + month),
    ]);
    lastSummary = summary;
    renderSummary(summary);
    renderPie(summary.by_category || {});
    renderTrend(summary.trend || []);
    allRows = Array.isArray(expenses) ? expenses : expenses.expenses || [];
    renderList();
  } catch (e) {
    showWarning("Could not load data: " + e.message);
  }
}

function renderSummary(s) {
  $("sTotal").textContent = inr(s.total);
  $("sPerDay").textContent = inr(s.per_day);
  $("sCount").textContent = s.count ?? 0;
  $("sHighest").textContent = inr(s.highest);
  $("sForecast").textContent = inr(s.forecast);
  const budget = Number(s.budget || 0);
  if (budget > 0) {
    const pct = Math.round((s.total / budget) * 100);
    $("bText").textContent = "Budget " + inr(budget);
    $("bPercent").textContent = pct + "%";
    $("bFill").style.width = Math.min(pct, 100) + "%";
    $("bFill").classList.toggle("over", pct > 100);
    if (pct > 100) showWarning("You are over budget by " + inr(s.total - budget) + ".");
    else if (s.forecast > budget) showWarning("Forecast " + inr(s.forecast) + " may exceed your budget of " + inr(budget) + ".");
    else hideWarning();
  } else {
    $("bText").textContent = "No budget set";
    $("bPercent").textContent = "";
    $("bFill").style.width = "0";
    hideWarning();
  }
}

function renderPie(byCat) {
  const cats = Object.keys(byCat);
  const values = Object.values(byCat);
  const total = values.reduce((a, b) => a + b, 0) || 1;
  const names = cats.map((c, i) => c + " " + Math.round((values[i] / total) * 100) + "%");
  if (pieChart) pieChart.destroy();
  pieChart = new Chart($("pieChart"), {
    type: "pie",
    data: { labels: names, datasets: [{ data: values, backgroundColor: cats.map(colorOf), borderColor: "#1b1b1e", borderWidth: 2 }] },
    options: {
      maintainAspectRatio: false,
      plugins: { legend: { position: "right", labels: { usePointStyle: true, pointStyle: "rect", boxWidth: 10, padding: 10 } } },
    },
  });
}

function renderTrend(trend) {
  const t = trend.slice(-5);
  const values = t.map((x) => x.total);
  const forecast = predictNext(values);
  const months = t.map((x) => x.month).concat(shiftMonth(month, 1));
  const labels = months.map((m) => new Date(m + "-01").toLocaleString("en-IN", { month: "narrow" }));
  const data = values.concat(forecast);
  const last = data.length - 1;
  if (barChart) barChart.destroy();
  barChart = new Chart($("barChart"), {
    type: "bar",
    data: {
      labels,
      datasets: [{
        data,
        backgroundColor: data.map((v, i) => (i === last ? "rgba(59,130,246,0.12)" : "#3b82f6")),
        borderColor: "#3b82f6",
        borderWidth: data.map((v, i) => (i === last ? 1.5 : 0)),
        borderDash: (ctx) => (ctx.dataIndex === last ? [4, 3] : []),
        borderRadius: 4,
      }],
    },
    options: {
      maintainAspectRatio: false,
      plugins: {
        legend: { display: false },
        tooltip: { callbacks: { label: (c) => (c.dataIndex === last ? "Forecast " : "") + inr(c.parsed.y) } },
      },
      scales: { y: { display: false, beginAtZero: true }, x: { grid: { display: false } } },
    },
  });
}

function renderList() {
  const box = $("expenseList");
  box.innerHTML = "";
  $("emptyMsg").classList.toggle("hidden", allRows.length > 0);
  $("viewAll").classList.toggle("hidden", allRows.length <= 4);
  $("viewAll").textContent = showAll ? "Show less" : "View all";
  const rows = showAll ? allRows : allRows.slice(0, 4);
  rows.forEach((r) => {
    const item = document.createElement("div");
    item.className = "item";
    const dot = document.createElement("span");
    dot.className = "dot";
    dot.style.background = colorOf(r.category);
    const name = document.createElement("div");
    name.className = "name";
    name.textContent = r.note || r.category;
    const cat = document.createElement("div");
    cat.className = "cat";
    cat.textContent = r.category;
    const day = document.createElement("div");
    day.className = "date";
    day.textContent = new Date(r.date + "T00:00:00").toLocaleString("en-IN", { day: "numeric", month: "short" });
    const amt = document.createElement("div");
    amt.className = "amt";
    amt.textContent = inr(r.amount);
    const acts = document.createElement("div");
    acts.className = "acts";
    const edit = document.createElement("button");
    edit.textContent = "Edit";
    edit.onclick = () => openDialog(r);
    const del = document.createElement("button");
    del.className = "del";
    del.textContent = "Delete";
    del.onclick = () => removeExpense(r.id);
    acts.append(edit, del);
    item.append(dot, name, cat, day, amt, acts);
    box.appendChild(item);
  });
}

function showWarning(msg) { const w = $("warning"); w.textContent = msg; w.classList.remove("hidden"); }
function hideWarning() { $("warning").classList.add("hidden"); }

function openDialog(expense = null) {
  $("formError").classList.add("hidden");
  $("dialogTitle").textContent = expense ? "Edit expense" : "Add expense";
  $("expenseId").value = expense ? expense.id : "";
  $("amount").value = expense ? expense.amount : "";
  $("category").value = expense ? expense.category : $("category").options[0].value;
  $("date").value = expense ? expense.date : new Date().toISOString().slice(0, 10);
  $("note").value = expense ? expense.note || "" : "";
  $("expenseDialog").showModal();
}

$("expenseForm").addEventListener("submit", async (e) => {
  e.preventDefault();
  const id = $("expenseId").value;
  const payload = {
    amount: parseFloat($("amount").value),
    category: $("category").value,
    date: $("date").value,
    note: $("note").value.trim(),
  };
  try {
    await api(id ? API.expenses + "/" + id : API.expenses, { method: id ? "PUT" : "POST", body: JSON.stringify(payload) });
    $("expenseDialog").close();
    month = payload.date.slice(0, 7);
    load();
  } catch (err) {
    $("formError").textContent = err.message;
    $("formError").classList.remove("hidden");
  }
});

async function removeExpense(id) {
  if (!confirm("Delete this expense?")) return;
  try {
    await api(API.expenses + "/" + id, { method: "DELETE" });
    load();
  } catch (e) {
    showWarning(e.message);
  }
}

async function setBudget(e) {
  e.preventDefault();
  const v = prompt("Monthly budget in ₹ (0 to clear):");
  if (v === null) return;
  const amount = parseFloat(v);
  if (isNaN(amount) || amount < 0) return alert("Enter a valid number.");
  try {
    await api(API.budget, { method: "POST", body: JSON.stringify({ month, amount }) });
    load();
  } catch (err) {
    showWarning(err.message);
  }
}

$("addBtn").onclick = () => openDialog();
$("cancelBtn").onclick = () => $("expenseDialog").close();
$("thisMonthBtn").onclick = () => { month = thisMonth(); load(); };
$("lastMonthBtn").onclick = () => { month = shiftMonth(thisMonth(), -1); load(); };
$("navBudget").onclick = setBudget;
$("viewAll").onclick = () => { showAll = !showAll; renderList(); };
$("navExpenses").onclick = (e) => {
  e.preventDefault();
  showAll = true;
  renderList();
  $("recent").scrollIntoView({ behavior: "smooth" });
};
$("navForecast").onclick = (e) => {
  e.preventDefault();
  if (lastSummary) showWarning("Forecast for this month: " + inr(lastSummary.forecast));
};

load();
