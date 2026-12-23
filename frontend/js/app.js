import { api } from "./api.js";
import { initChat } from "./chat.js";
import * as ui from "./components.js";

const $ = selector => document.querySelector(selector);
const all = selector => [...document.querySelectorAll(selector)];
const { icon, escapeHTML: esc, photo, money } = ui;
const drawer = $("#drawer");
const panel = $("#panel");
const filters = $("#filters");
const query = { page: 1, page_size: 12, sort: "featured", search: "", category: "", brand: "", min_price: "", max_price: "" };
let examples = [];
let products = [];
let selection = [];
let noticeTimer;

document.addEventListener("error", event => {
  const img = event.target;
  if (img instanceof HTMLImageElement && !img.dataset.failed) {
    img.dataset.failed = "true";
    img.src = "/assets/images/fallback.svg";
  }
}, true);

function notice(text) {
  clearTimeout(noticeTimer);
  $("#notice").textContent = text;
  noticeTimer = setTimeout(() => $("#notice").textContent = "", 2300);
}

function failure(error) {
  return `<div class="empty" role="alert"><p>${esc(error.message)}</p>
    <button class="secondary" data-retry>Try again</button></div>`;
}

function options(labels, first) {
  return [new Option(first, ""), ...labels.map(label => new Option(label, label))];
}

async function init() {
  $("#alert").hidden = true;
  try {
    await api.health();
    const [stats, categories, brands, showcase] = await Promise.all([
      api.stats(), api.categories(), api.brands(), api.showcase(),
    ]);
    $("#stats").innerHTML = ui.stats(stats);
    $("#category").replaceChildren(...options(categories, "All Categories"));
    $("#category-pills").innerHTML = ["", ...categories].map(cat =>
      `<button type="button" data-cat-pill="${esc(cat)}" aria-pressed="${query.category === cat}">${cat ? esc(cat) : "All"}</button>`
    ).join("");
    filters.elements.category.replaceChildren(...options(categories, "All Categories"));
    filters.elements.brand.replaceChildren(...options(brands, "All Brands"));
    examples = showcase.demos;
    $("#examples").innerHTML = examples.map(ui.example).join("");
    $("#preview").innerHTML = ui.preview(await api.similar(showcase.hero.product_id, 3));
  } catch (error) {
    $("#alert").innerHTML = `${esc(error.message)} <button>Retry</button>`;
    $("#alert").hidden = false;
    $("#alert button").onclick = init;
  }
  loadCatalog();
}

function showFilters() {
  const fields = ["search", "category", "brand", "min_price", "max_price"].filter(key => query[key] !== "");
  $("#filter-count").textContent = fields.length || "";
  $("#category").value = query.category;
  $("#sort").value = query.sort;
  all("[data-cat-pill]").forEach(btn => btn.setAttribute("aria-pressed", btn.dataset.catPill === query.category));
  const labels = { min_price: "From ₹", max_price: "Up to ₹" };
  $("#applied").innerHTML = fields.map(key =>
    `<button class="tag" data-remove="${key}">${labels[key] || ""}${esc(query[key])} ${icon("close")}</button>`
  ).join("") + (fields.length ? '<button data-action="clear">Clear filters</button>' : "");
}

// A slow network response must never overwrite a newer filter or search.
let catalogVersion = 0;
async function loadCatalog() {
  const version = ++catalogVersion;
  const grid = $("#catalog");
  showFilters();
  grid.setAttribute("aria-busy", "true");
  grid.innerHTML = '<div class="skeleton"></div>'.repeat(4);
  $("#pages").replaceChildren();
  try {
    const data = await api.products(query);
    if (version !== catalogVersion) return;
    products = data.products;
    $("#count").textContent = `${data.total} product${data.total === 1 ? "" : "s"}`;
    grid.innerHTML = products.map(p => ui.card(p)).join("") ||
      `<div class="empty"><img class="empty-illustration" src="/assets/illustrations/empty-search.svg" alt="" width="140" height="96">
       <h3>No products found</h3>
       <p>Try a different keyword or remove some filters.</p><button class="secondary" data-action="clear">Clear filters</button></div>`;
    $("#pages").innerHTML = ui.pages(data.page, data.pages);
    syncSelection();
  } catch (error) {
    if (version !== catalogVersion) return;
    $("#count").textContent = "";
    grid.innerHTML = failure(error);
    $("#catalog [data-retry]").onclick = loadCatalog;
  } finally {
    if (version === catalogVersion) grid.removeAttribute("aria-busy");
  }
}

function update(changes) {
  Object.assign(query, { page: 1 }, changes);
  loadCatalog();
}

function openFilters() {
  for (const field of filters.querySelectorAll("[name]")) field.value = query[field.name];
  filters.elements.max_price.setCustomValidity("");
  drawer.showModal();
}
filters.oninput = () => filters.elements.max_price.setCustomValidity("");
filters.onsubmit = event => {
  event.preventDefault();
  const values = Object.fromEntries(new FormData(filters));
  if (values.max_price && Number(values.min_price) > Number(values.max_price)) {
    filters.elements.max_price.setCustomValidity("Enter a maximum at least as high as the minimum.");
    filters.reportValidity();
    return;
  }
  drawer.close();
  update(values);
};
$("#category").onchange = event => update({ category: event.target.value });
$("#sort").onchange = event => update({ sort: event.target.value });

let suggestionVersion = 0;
let debounce;
function dismissSuggestions() {
  suggestionVersion++;
  all(".suggestions").forEach(box => box.hidden = true);
}
function setSearch(value) {
  query.search = value;
  all(".search input").forEach(input => input.value = value);
}
function clearFilters() {
  if (drawer.open) drawer.close();
  clearTimeout(debounce);
  setSearch("");
  update({ brand: "", category: "", min_price: "", max_price: "", sort: "featured" });
}

for (const form of all(".search")) {
  const input = form.querySelector("input");
  const box = form.querySelector(".suggestions");
  input.oninput = () => {
    dismissSuggestions();
    const version = suggestionVersion;
    const value = input.value;
    all(".search input").forEach(other => { if (other !== input) other.value = value; });
    query.search = value.trim();
    clearTimeout(debounce);
    catalogVersion++;
    debounce = setTimeout(async () => {
      update({});
      if (!query.search || version !== suggestionVersion) return;
      try {
        const data = await api.search(query.search);
        if (version !== suggestionVersion) return;
        box.innerHTML = data.products.map(p => `<button type="button" data-detail="${p.product_id}">
          ${photo(p)} ${esc(p.product_name)} <small>${money(p.price)}</small></button>`).join("") || "<p>No matching products</p>";
        box.hidden = false;
      } catch (error) {
        if (version === suggestionVersion) notice(error.message);
      }
    }, 240);
  };
  form.onkeydown = event => {
    const items = [input, ...box.querySelectorAll("button")];
    if (!box.hidden && ["ArrowDown", "ArrowUp"].includes(event.key)) {
      event.preventDefault();
      const delta = event.key === "ArrowDown" ? 1 : -1;
      items[(items.indexOf(event.target) + delta + items.length) % items.length].focus();
    }
  };
  form.onfocusout = event => {
    if (!form.contains(event.relatedTarget)) dismissSuggestions();
  };
  form.onsubmit = event => {
    event.preventDefault();
    clearTimeout(debounce);
    dismissSuggestions();
    closeMenus();
    update({ search: input.value.trim() });
    $("#explore").scrollIntoView();
  };
}

// A small navigation stack lets users return to a previous ranking from details.
const history = [];
let panelVersion = 0;
function openPanel(title, kind, render, replace = false) {
  const version = ++panelVersion;
  if (!panel.open) {
    history.length = 0;
    panel.showModal();
  }
  if (replace) history.pop();
  history.push({ title, kind, render });
  $("#back").hidden = history.length < 2;
  $("#panel-title").textContent = title;
  panel.className = kind;
  const content = $("#content");
  content.innerHTML = '<div role="status" class="empty"><i class="spinner"></i>Loading…</div>';
  panel.scrollTop = 0;
  $("#panel [data-action=close]").focus({ preventScroll: true });
  Promise.resolve().then(render).then(html => {
    if (version !== panelVersion) return;
    content.innerHTML = html;
    const feedback = content.querySelector("[data-feedback]");
    if (feedback) import("./review-product.js").then(m => m.fillFeedback(feedback));
  }).catch(error => {
    if (version !== panelVersion) return;
    content.innerHTML = failure(error);
    content.querySelector("[data-retry]").onclick = () => openPanel(title, kind, render, true);
  });
}
panel.onclose = () => {
  panelVersion++;
  history.length = 0;
  $("#content").replaceChildren();
};
$("#back").onclick = () => {
  history.pop();
  const last = history.at(-1);
  if (last) openPanel(last.title, last.kind, last.render, true);
};
for (const dialog of [panel, drawer]) {
  dialog.addEventListener("click", event => {
    if (event.target !== dialog) return;
    const rect = dialog.getBoundingClientRect();
    if (event.clientX < rect.left || event.clientX > rect.right || event.clientY < rect.top || event.clientY > rect.bottom) dialog.close();
  });
}

function details(id) {
  openPanel("Product Details", "details", async () => ui.detail(await api.product(id)));
}
function similar(id, n = 5, replace = false) {
  openPanel("Similar Products", "results", async () => ui.results(await api.similar(id, n), n), replace);
}
function demo() {
  openPanel("Try Demo", "demo", async () => {
    if (!examples.length) examples = (await api.showcase()).demos;
    return `<p>Pick a product to see its top five matches.</p>
      <div id="examples-popup">${examples.map(ui.example).join("")}</div>`;
  });
}

function syncSelection() {
  for (const button of all("[data-pick]")) {
    const chosen = selection.some(p => p.product_id === Number(button.dataset.pick));
    button.setAttribute("aria-pressed", chosen);
    button.title = chosen ? "Remove from comparison" : "Add to comparison";
    button.innerHTML = icon(chosen ? "check" : "compare");
  }
  $("#tray").hidden = !selection.length;
  $("#compare-count").hidden = !selection.length;
  $("#compare-count").textContent = selection.length;
  $("#tray").innerHTML = selection.map(p => `<button data-pick-remove="${p.product_id}" aria-label="Remove ${esc(p.product_name)}">
    ${photo(p)}${icon("close")}</button>`).join("") +
    `<span>${selection.length} of 2 selected</span><button class="primary" data-action="compare">Compare</button>
      <button data-action="reset" aria-label="Clear comparison">${icon("trash")}</button>`;
}
function pick(id) {
  if (selection.some(p => p.product_id === id)) {
    selection = selection.filter(p => p.product_id !== id);
  } else if (selection.length === 2) {
    notice("Remove one product to add another.");
    return;
  } else {
    const product = products.find(p => p.product_id === id);
    if (!product) return;
    selection.push(product);
    notice("Added to comparison");
  }
  syncSelection();
}

function comparison(data) {
  const { product_a: a, product_b: b, common_tags, contributions } = data;
  const row = (label, left, right, same = false, header = false) => {
    const cls = header ? "" : same ? "is-same" : "is-diff";
    return `<span class="${cls}">${esc(label)}</span><div class="${cls}">${left}</div><div class="${cls}">${right}</div>`;
  };
  const head = p => `${photo(p)}<button class="name" data-detail="${p.product_id}">${esc(p.product_name)}</button>`;
  const unique = p => p.tags.filter(t => !common_tags.some(c => c.toLowerCase() === t.toLowerCase()));
  const list = tags => esc(tags.join(", ") || "—");
  const fields = new Set([...Object.keys(a.specifications), ...Object.keys(b.specifications)]);
  const specs = [...fields].map(key => {
    const va = a.specifications[key] ?? "—";
    const vb = b.specifications[key] ?? "—";
    return row(key, esc(va), esc(vb), String(va) === String(vb));
  });
  const points = Object.entries(contributions).map(([label, value]) =>
    `<div class="points">${label[0].toUpperCase() + label.slice(1)} ${ui.track(value)}<b>${value.toFixed(2)} pp</b></div>`);
  return `<div class="compare-controls">
      <label class="diff-toggle"><input type="checkbox" id="diff-only"> Show differences only</label>
    </div>
    <div class="compare-table" id="compare-table">
    ${row("Product", head(a), head(b), false, true)}
    ${row("Price", money(a.price), money(b.price), a.price === b.price)}
    ${row("Category", esc(a.category), esc(b.category), a.category === b.category)}
    ${row("Brand", esc(a.brand), esc(b.brand), a.brand === b.brand)}
    ${row("Rating", ui.rating(a), ui.rating(b), a.rating === b.rating)}
    ${row("Unique tags", list(unique(a)), list(unique(b)), false)}
    ${specs.join("")}
    </div>
    <div class="breakdown">
      <strong>Price difference · ${money(data.price_difference)}</strong>
      <p>Shared tags · ${list(common_tags)}</p>
      ${ui.match(data.similarity_percentage)}
      <h3>Score breakdown</h3>${points.join("")}
      <p class="breakdown-note">${icon("info")} <span>Each bar shows percentage points (pp) out of 100. The four contributions add up to the similarity score before rounding.</span></p>
    </div>`;
}

async function getAllProducts() {
  const first = await api.products({ page_size: 200, sort: "name_asc" });
  const items = first.products;
  for (let page = 2; page <= first.pages; page++) {
    const next = await api.products({ page, page_size: 200, sort: "name_asc" });
    items.push(...next.products);
  }
  return items;
}

function compare(ids = selection.map(p => p.product_id), replace = false) {
  openPanel("Compare Products", "compare", async () => {
    const items = await getAllProducts();
    const selects = [0, 1].map(index => {
      const choices = items.map(p => `<option value="${p.product_id}"
        ${p.product_id === ids[index] ? "selected" : ""}
        ${p.product_id === ids[1-index] ? "disabled" : ""}>${esc(p.product_name)}</option>`);
      return `<label>Product ${index+1}<select><option value="">Select a product</option>${choices.join("")}</select></label>`;
    });
    const result = ids[0] && ids[1] ? comparison(await api.compare(...ids)) :
      '<p>Select two products to see their features and similarity score side by side.</p>';
    return `<div class="pickers">${selects.join("")}</div>${result}`;
  }, replace);
}
panel.onchange = event => {
  if (event.target.id === "top-n" && panel.classList.contains("results")) {
    similar($(".source").dataset.source, Number(event.target.value), true);
  } else if (event.target.id === "diff-only") {
    $("#compare-table")?.classList.toggle("only-diffs", event.target.checked);
  } else if (event.target.closest(".pickers")) {
    const ids = all(".pickers select").map(select => Number(select.value));
    compare(ids, true);
  }
};

function toggleMenu(button, target, open) {
  $(target).classList.toggle("open", open);
  $(button).setAttribute("aria-expanded", open);
}
function closeMenus() {
  toggleMenu("#menu", "#nav", false);
  toggleMenu("#search-toggle", "#nav-search", false);
}
function focusSearch() {
  closeMenus();
  toggleMenu("#search-toggle", "#nav-search", true);
  $("#nav-search input").focus();
}
function theme(dark) {
  document.documentElement.dataset.theme = dark ? "dark" : "light";
  $("#theme").innerHTML = icon(dark ? "sun" : "moon");
  $("#theme").setAttribute("aria-pressed", dark);
  try { localStorage.setItem("theme", document.documentElement.dataset.theme); } catch {}
}
$("#theme").onclick = () => theme(document.documentElement.dataset.theme !== "dark");
$("#menu").onclick = () => {
  const open = !$("#nav").classList.contains("open");
  closeMenus();
  toggleMenu("#menu", "#nav", open);
};
$("#search-toggle").onclick = () => $("#nav-search").classList.contains("open") ? closeMenus() : focusSearch();

document.addEventListener("keydown", event => {
  if (document.querySelector("dialog[open]")) return;
  if ((event.ctrlKey || event.metaKey) && event.key.toLowerCase() === "k") {
    event.preventDefault();
    focusSearch();
  } else if (event.key === "Escape") {
    dismissSuggestions();
    closeMenus();
  }
});

// Event delegation also handles controls that arrive in a new page of results.
document.addEventListener("click", event => {
  if (!event.target.closest(".search")) dismissSuggestions();
  if (!event.target.closest(".utilities")) closeMenus();
  const button = event.target.closest("button");
  if (!button) return;
  const data = button.dataset;
  if (data.detail) {
    dismissSuggestions();
    closeMenus();
    details(data.detail);
  }
  if (data.similar) similar(data.similar, Number($("#top-n")?.value || 5));
  if (data.demo) similar(data.demo, 5);
  if (data.pair) compare(data.pair.split(",").map(Number));
  if (data.pick || data.pickRemove) pick(Number(data.pick || data.pickRemove));
  if (data.remove) {
    if (data.remove === "search") setSearch("");
    update({ [data.remove]: "" });
  }
  if (data.page) {
    update({ page: Number(data.page) });
    $("#explore").scrollIntoView();
  }
  if ("catPill" in data) update({ category: data.catPill });
  if (data.view) {
    $("#catalog").classList.toggle("list", data.view === "list");
    all("[data-view]").forEach(el => el.setAttribute("aria-pressed", el === button));
  }
  switch (data.action) {
    case "filters": openFilters(); break;
    case "clear": clearFilters(); break;
    case "demo": demo(); break;
    case "compare": compare(); break;
    case "close": button.closest("dialog").close(); break;
    case "reset": selection = []; syncSelection(); break;
  }
});

function activeLink() {
  const current = ["how", "explore"].find(id => $("#" + id).getBoundingClientRect().top < 150) || "home";
  for (const link of all("#nav a")) {
    if (link.hash === "#" + current) link.setAttribute("aria-current", "page");
    else link.removeAttribute("aria-current");
  }
}
window.addEventListener("scroll", activeLink, { passive: true });
function adaptSearch() {
  const compact = window.matchMedia("(max-width: 970px)").matches;
  const short = window.innerWidth < 370 ? "Search..." : "Search products...";
  $("#hero-search input").placeholder = compact ? short : "Search by product, brand, or feature...";
}
window.addEventListener("resize", adaptSearch);
adaptSearch();
all("[data-icon]").forEach(el => el.innerHTML = icon(el.dataset.icon));
$("#workflow").innerHTML = ui.workflow();
theme(document.documentElement.dataset.theme === "dark");
import { animateIcons } from "/assets/motion-icons/segmentation.js";
animateIcons($("#nav"));
const similarQuery = new URLSearchParams(location.search).get("similar");
if (/^\d+$/.test(similarQuery)) similar(similarQuery);
initChat({ compare });
init();

// The analytics page links to the same comparison dialog as the product grid.
const compareQuery = new URLSearchParams(location.search).get("compare");
if (compareQuery === "open") compare();
else if (/^\d+,\d+$/.test(compareQuery)) compare(compareQuery.split(",").map(Number));
