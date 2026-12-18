import { api } from "./api.js";
import { analytics, exportCustomers } from "./segmentation-api.js";
import * as ui from "./segmentation-views.js";
import * as plots from "./segmentation-charts.js";
import * as products from "./components.js";
import { animateIcons } from "/assets/motion-icons/segmentation.js";
import { initChat } from "./chat.js";
import { customerReply } from "./segmentation-chat.js";

const $ = selector => document.querySelector(selector);
const workspace = $("#workspace");
const panel = $("#panel");
const summaryButton = $("#refresh");
const exportButton = $("#export");
let summary, metrics, chartData, currentCustomer;
let filters = {};
let page = 1;
let loading = false;
let routeVersion = 0;
let listVersion = 0;
let orderVersion = 0;
let dialogVersion = 0;
let searchTimer, noticeTimer;
const section = () => location.hash.slice(1) || "overview";

function notice(message) {
  clearTimeout(noticeTimer);
  $("#notice").textContent = message;
  noticeTimer = setTimeout(() => $("#notice").textContent = "", 3100);
}

function go(hash) {
  if (section() === hash) render();
  else location.hash = hash;
}

function explore(params) {
  filters = params;
  page = 1;
  go("explorer");
}

async function load(refresh = false) {
  // Keep the last complete snapshot until summary, model metrics, and chart data
  // have all loaded successfully.
  if (loading) return;
  loading = true;
  summaryButton.disabled = exportButton.disabled = true;
  $("#dash-alert").hidden = true;
  summaryButton.classList.add("refreshing");
  summaryButton.lastChild.textContent = refresh ? "Refreshing…" : "Loading…";
  // Keep the previous dashboard usable if a manual refresh fails.
  if (!summary) workspace.innerHTML = ui.loading();
  animateIcons(document);
  try {
    const next = await (refresh ? analytics.refresh() : analytics.summary());
    const [model, charts] = await Promise.all([analytics.metrics(), analytics.charts()]);
    summary = next;
    metrics = model;
    chartData = charts;
    $("#reference").textContent = "Reference date · " + ui.date(summary.reference_date);
    $("#reference").title = "Analysis starts " + ui.date(summary.start_date);
    $("#trained").textContent = "Updated " + new Date(summary.last_updated).toLocaleString("en-GB", {
      day:"numeric", month:"short", year:"numeric", hour:"2-digit", minute:"2-digit", second:"2-digit",
    });
    if (refresh) notice("Analytics refreshed");
    await render(false);
  } catch (error) {
    const box = $("#dash-alert");
    box.innerHTML = `${products.escapeHTML(error.message)} <button class="text-link" data-task="reload">Retry</button>`;
    box.hidden = false;
    if (!summary) workspace.innerHTML = '<p>Analytics are unavailable. You can still <a class="text-link" href="/">browse products</a>.</p>';
  } finally {
    loading = false;
    summaryButton.disabled = false;
    exportButton.disabled = !summary;
    summaryButton.classList.remove("refreshing");
    summaryButton.lastChild.textContent = "Refresh analytics";
  }
}

function redraw() {
  plots.clearCharts();
  if (!summary) return;
  if ($("#distribution")) plots.overviewCharts(summary, id => explore({segment:id}));
  if ($("#scatter")) plots.scatter(summary, chartData.points, id => go("customer/" + id));
  if ($("#recency")) plots.distributions(chartData.distributions);
  if ($("#elbow")) plots.modelCharts(metrics);
  if ($("#monthly")) plots.monthly(currentCustomer.monthly_history);
}

async function render(scroll = true) {
  // Route changes invalidate pending detail/list requests so stale responses
  // cannot replace the view the user has navigated to.
  if (!summary) return;
  const version = ++routeVersion;
  orderVersion++;
  listVersion++;
  clearTimeout(searchTimer);
  plots.clearCharts();
  const tab = section();
  if (scroll) window.scrollTo({top:0,behavior:"instant"});
  const isDetail = tab.startsWith("customer/");
  document.querySelectorAll(".subnav a").forEach(link => {
    const current = link.hash === "#" + (isDetail ? "explorer" : tab);
    if (current) link.setAttribute("aria-current", "page");
    else link.removeAttribute("aria-current");
  });
  exportButton.lastChild.textContent = tab === "explorer" ? "Export filtered CSV" : "Export CSV";
  try {
    if (isDetail) {
      workspace.innerHTML = ui.loading("Loading customer…");
      animateIcons(workspace);
      const c = await analytics.detail(tab.slice(9));
      if (version !== routeVersion) return;
      currentCustomer = c;
      workspace.innerHTML = ui.detail(c);
      loadOrders(1);
    } else if (tab === "explorer") {
      workspace.innerHTML = ui.explorer(summary,filters);
      wireFilters();
      loadPeople();
    } else if (tab === "segments") {
      workspace.innerHTML = summary.total_segments ? ui.profiles(summary) : ui.title("No clusters",products.escapeHTML(metrics.selection_reason));
      if ($("#axes")) $("#axes").onchange = redraw;
    } else if (tab === "rfm") workspace.innerHTML = ui.rfmView(metrics);
    else if (tab === "ml") workspace.innerHTML = ui.machine(summary,metrics);
    else if (tab === "demo") workspace.innerHTML = ui.demos(summary);
    else workspace.innerHTML = ui.overview(summary,metrics);
    animateIcons(workspace);
    redraw();
  } catch (error) {
    if (version === routeVersion) workspace.innerHTML = ui.failure(error,"view");
  }
}
window.addEventListener("hashchange", () => render());

function wireFilters() {
  // Reapply filters on submit/select changes and debounce free-text searches.
  const form = $("#customer-filters");
  const apply = () => {
    clearTimeout(searchTimer);
    if (!form.reportValidity()) return;
    filters = Object.fromEntries(new FormData(form));
    page = 1;
    loadPeople();
  };
  form.onsubmit = event => { event.preventDefault(); apply(); };
  form.onchange = event => { if (event.target.tagName === "SELECT") apply(); };
  form.elements.search.oninput = () => {
    clearTimeout(searchTimer);
    listVersion++;
    searchTimer = setTimeout(apply, 250);
  };
}

async function loadPeople() {
  const version = ++listVersion;
  const box = $("#people");
  box.innerHTML = ui.loading("Finding customers…");
  animateIcons(box);
  $("#result-count").textContent = "";
  try {
    const data = await analytics.customers({...filters,page,page_size:12});
    if (version !== listVersion) return;
    $("#result-count").textContent = ui.count(data.total);
    box.innerHTML = ui.customerRows(data);
  } catch (error) {
    if (version === listVersion) box.innerHTML = ui.failure(error,"people");
  }
}

let orderPage = 1;
async function loadOrders(next) {
  const version = ++orderVersion;
  orderPage = next;
  const box = $("#orders");
  box.innerHTML = ui.loading("Loading orders…");
  animateIcons(box);
  try {
    const data = await analytics.orders(currentCustomer.customer_id,next);
    if (version === orderVersion) box.innerHTML = ui.orderRows(data);
  } catch (error) {
    if (version === orderVersion) box.innerHTML = ui.failure(error,"orders");
  }
}

// Reuse the storefront's product endpoint and card templates inside the profile.
async function showProduct(id, matches, n = 5) {
  const version = ++dialogVersion;
  const box = $("#content");
  if (!panel.open) panel.showModal();
  panel.className = matches ? "results" : "details";
  $("#panel-title").textContent = matches ? "Similar products" : "Product details";
  box.innerHTML = ui.loading();
  animateIcons(box);
  panel.scrollTop = 0;
  try {
    const data = await (matches ? api.similar(id,n) : api.product(id));
    if (version !== dialogVersion) return;
    box.innerHTML = matches ? products.results(data,n) : products.detail(data);
  } catch (error) {
    box.innerHTML = ui.failure(error,"product");
    box.querySelector("button").onclick = () => showProduct(id,matches,n);
  }
}
panel.onchange = e => {
  if (e.target.id === "top-n" && $("#panel .source")) showProduct($("#panel .source").dataset.source,true,Number(e.target.value));
};
panel.onclose = () => { dialogVersion++; $("#content").replaceChildren(); };
document.addEventListener("error", e => {
  if (e.target instanceof HTMLImageElement && !e.target.dataset.fallback) {
    e.target.dataset.fallback = "1";
    e.target.src = "/assets/images/fallback.svg";
  }
},true);

summaryButton.onclick = () => load(true);
exportButton.onclick = async () => {
  exportButton.disabled = true;
  try {
    const total = await exportCustomers(section() === "explorer" ? filters : {});
    notice(`Exported ${ui.count(total)} customer records`);
  } catch (error) { notice(error.message + " Select export to retry."); }
  finally { exportButton.disabled = false; }
};

function menus(target = "") {
  for (const [button, zone] of [["#menu","#nav"],["#search-toggle","#nav-search"]]) {
    $(zone).classList.toggle("open",zone === target);
    $(button).setAttribute("aria-expanded", zone === target);
  }
}
function focusSearch() {
  menus("#nav-search");
  $("#nav-search input").focus();
}
$("#menu").onclick = () => menus($("#nav").classList.contains("open") ? "" : "#nav");
$("#search-toggle").onclick = () => $("#nav-search").classList.contains("open") ? menus() : focusSearch();
$("#nav-search").onsubmit = event => {
  event.preventDefault();
  menus();
  explore({search:$("#nav-search input").value.trim()});
};
document.addEventListener("keydown",e => {
  if (panel.open) return;
  if (e.key === "Escape") menus();
  if (e.key.toLowerCase() === "k" && (e.ctrlKey || e.metaKey)) { e.preventDefault(); focusSearch(); }
});
function setTheme(dark) {
  const theme = dark ? "dark" : "light";
  document.documentElement.dataset.theme = theme;
  $("#theme").setAttribute("aria-pressed", dark);
  $("#theme").dataset.motion = dark ? "sun" : "moon";
  try { localStorage.setItem("theme", theme); } catch {}
  animateIcons(document);
  redraw();
}
$("#theme").onclick = () => setTheme(document.documentElement.dataset.theme !== "dark");

// Dashboard controls are regenerated during navigation, so handle their clicks
// at the document level instead of binding a new listener after every render.
document.addEventListener("click", e => {
  if (!e.target.closest(".utilities")) menus();
  const button = e.target.closest("button");
  if (!button) return;
  const data = button.dataset;
  if (data.segment) explore({segment:data.segment});
  if (data.inactiveDays) explore({min_recency:data.inactiveDays});
  if (data.kpi === "profiles") go("segments");
  else if (data.kpi) explore(data.kpi === "all" ? {} : {segment:data.kpi});
  if (data.toggle) plots.toggleGroup(button);
  if (data.people) {
    page = Number(data.people);
    loadPeople();
    $("#customer-filters").scrollIntoView();
  }
  if (data.orders) { loadOrders(Number(data.orders)); $("#orders").parentElement.scrollIntoView(); }
  if ("close" in data) panel.close();
  if (data.detail) showProduct(data.detail,false);
  if (data.similar) showProduct(data.similar,true,Number($("#top-n")?.value || 5));
  if (data.pair) location.href = "/?compare=" + data.pair;
  switch (data.task) {
    case "ranges":
      $("#ranges").hidden = !$("#ranges").hidden;
      button.setAttribute("aria-expanded", !$("#ranges").hidden);
      break;
    case "clear": $("#nav-search input").value = ""; explore({}); break;
    case "people": loadPeople(); break;
    case "orders": loadOrders(orderPage); break;
    case "view": render(); break;
    case "reload": load(true); break;
  }
});

initChat({compare:() => location.href="/?compare=open", customerReply});
setTheme(document.documentElement.dataset.theme === "dark");
load();
