// Small inline SVGs share the surrounding text colour.
const shapes = {
  search: '<circle cx="10.5" cy="10.5" r="7.4"/><path d="m16 16 5 5"/>',
  grid: '<rect x="3" y="3" width="7" height="7" rx="1.5"/><rect x="14" y="3" width="7" height="7" rx="1.5"/><rect x="3" y="14" width="7" height="7" rx="1.5"/><rect x="14" y="14" width="7" height="7" rx="1.5"/>',
  list: '<path d="M3 5h2m-2 7h2m-2 7h2M9 5h12M9 12h12M9 19h12"/>',
  filter: '<path d="M3 6h4m4 0h10M3 12h10m4 0h4M3 18h4m4 0h10"/><circle cx="9" cy="6" r="2"/><circle cx="15" cy="12" r="2"/><circle cx="9" cy="18" r="2"/>',
  menu: '<path d="M3 5h18M3 12h18M3 19h18"/>',
  moon: '<path d="M20.8 13.6A9 9 0 1 1 10.4 3.2a7 7 0 0 0 10.4 10.4z"/>',
  sun: '<circle cx="12" cy="12" r="4"/><path d="M12 2v2m0 16v2M2 12h2m16 0h2M5 5l1 1m12 12 1 1M5 19l1-1M18 6l1-1"/>',
  sparkles: '<rect x="8" y="8" width="12" height="12" rx="2"/><path d="M4 16V6a2 2 0 0 1 2-2h10"/>',
  similar: '<rect x="8" y="8" width="12" height="12" rx="2"/><path d="M4 16V6a2 2 0 0 1 2-2h10"/>',
  info: '<circle cx="12" cy="12" r="9"/><path d="M12 16v-4m0-4h.01"/>',
  play: '<circle cx="12" cy="12" r="9.5"/><path d="m10 8.5 5.5 3.5-5.5 3.5z" fill="currentColor"/>',
  box: '<path d="m12 2 9 5v10l-9 5-9-5V7zM3 7l9 5 9-5m-9 5v10M7.5 4.5l9 5V13"/>',
  tag: '<path d="M3 4a1 1 0 0 1 1-1h8l9 9a2 2 0 0 1 0 2.8l-6.2 6.2a2 2 0 0 1-2.8 0l-9-9z"/><circle cx="8" cy="8" r="1.3"/>',
  rupee: '<path d="M5 4h14M5 9h14M6 4h3.5a5 5 0 0 1 0 10H6l9 7"/>',
  right: '<path d="M4 12h16m-7-7 7 7-7 7"/>',
  left: '<path d="M20 12H4m7 7-7-7 7-7"/>',
  down: '<path d="m6 9 6 6 6-6"/>',
  external: '<path d="M5 19 19 5M7 5h12v12"/>',
  close: '<path d="m6 6 12 12M6 18 18 6"/>',
  minus: '<path d="M5 12h14"/>',
  trash: '<path d="M3 6h18M9 6V3h6v3M5 6l1 15h12l1-15M10 10v7m4-7v7"/>',
  send: '<path d="M3 4l18 8-18 8 3-8zM6 12h15"/>',
  chat: '<path d="M21 11.6a9 9 0 0 1-9.3 9.2 10 10 0 0 1-4.1-1L3 21l1.2-4.5A9.1 9.1 0 1 1 21 11.6Z"/><path d="M8 12h.2m3.7 0h.2m3.7 0h.2" stroke-width="2.6"/>',
  compare: '<path d="M4 7h16l-4-4m4 14H4l4 4"/>',
  check: '<path d="m4 12 5 5L20 6"/>',
  star: '<path d="m12 2 3.1 6.4 7 1-5 5 1.2 7L12 18l-6.3 3.4 1.2-7-5-5 7-1z"/>',
};

export function icon(name) {
  return `<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.85"
    stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">${shapes[name]}</svg>`;
}

// HTML templates contain only static markup, validated numbers and escaped text.
export function escapeHTML(value) {
  return String(value).replaceAll("&", "&amp;").replaceAll("<", "&lt;")
    .replaceAll(">", "&gt;").replaceAll('"', "&quot;").replaceAll("'", "&#39;");
}
const esc = escapeHTML;
const rupees = new Intl.NumberFormat("en-IN", {
  style: "currency", currency: "INR", minimumFractionDigits: 0, maximumFractionDigits: 2,
});
export const money = value => rupees.format(value);
export const photo = p => `<img src="${esc(p.image_url)}" alt="${esc(p.product_name)}">`;
export const rating = p => `<span class="rating" aria-label="${p.rating} out of 5">${icon("star")} ${p.rating.toFixed(1)}</span>`;

function stock(p) {
  const state = p.stock_status === "In stock" ? "" : p.stock_status === "Out of stock" ? "out" : "limited";
  return `<span class="stock ${state}">${esc(p.stock_status)}</span>`;
}

export function stats(data) {
  const items = [
    ["box", "Total Products", data.total_products], ["grid", "Categories", data.total_categories],
    ["tag", "Brands", data.total_brands], ["rupee", "Average Price", money(Math.round(data.average_price))],
  ];
  return items.map(([shape, label, value]) =>
    `<div class="stat"><i>${icon(shape)}</i><p><b>${value}</b>${label}</p></div>`).join("");
}

export function level(value) {
  if (value >= 90) return "excellent";
  if (value >= 75) return "high";
  return value >= 50 ? "medium" : "low";
}

export function preview({ selected_product: p, recommendations }) {
  const tiles = recommendations.map((item, i) =>
    `<button class="tile tile-${i} ${level(item.similarity_percentage)}"
      data-pair="${p.product_id},${item.product_id}" title="Compare with ${esc(item.product_name)}">
      ${photo(item)}<span>${item.similarity_percentage.toFixed(2)}% match</span>
    </button>`);
  return `<button class="feature-photo" data-similar="${p.product_id}" title="Find similar to ${esc(p.product_name)}">
    ${photo(p)}</button>${tiles.join("")}`;
}

export function example(p) {
  return `<button class="example" data-demo="${p.product_id}">${photo(p)}
    <span><small>${esc(p.category)}</small><strong>${esc(p.product_name)}</strong></span>${icon("right")}</button>`;
}

export function track(value) {
  return `<div class="track" aria-hidden="true"><span style="width:${Math.min(value, 100)}%"></span></div>`;
}
export function match(value) {
  return `<div class="match ${level(value)}">${value.toFixed(2)}% similarity ${track(value)}</div>`;
}

function why(p) {
  const delta = p.price_difference;
  return `<small>${delta === 0 ? "Same price" : money(Math.abs(delta)) + (delta > 0 ? " more" : " less")}</small>
    ${match(p.similarity_percentage)}
    <details class="reasons-wrap" open>
      <summary></summary>
      <ul class="reasons">${p.reasons.map(reason => `<li>${esc(reason)}</li>`).join("")}</ul>
    </details>`;
}

export function card(p, source = null, rank = null) {
  const id = p.product_id;
  const name = esc(p.product_name);
  return `<article class="card">
    <button class="picture" data-detail="${id}" aria-label="View ${name}">${photo(p)}</button>
    ${source ? `<span class="rank">#${rank}</span>` :
      `<button class="check" data-pick="${id}" aria-label="Compare ${name}" aria-pressed="false" title="Add to comparison">${icon("compare")}</button>`}
    <div class="info">
      <div class="meta"><span>${esc(p.brand)} · ${esc(p.category)}</span>${rating(p)}</div>
      <button class="name" data-detail="${id}">${name}</button>
      <div class="meta"><b class="price">${money(p.price)}</b>${stock(p)}</div>
      ${source ? why(p) : ""}
      <div class="card-actions">
        <button class="secondary" data-detail="${id}">Details</button>
        <button class="primary" data-similar="${id}">${icon("similar")} Find Similar</button>
      </div>
      ${source ? `<button class="compare-link" data-pair="${source},${id}">${icon("compare")} Compare with selected</button>` : ""}
    </div>
  </article>`;
}

export function topCount(n) {
  const options = [3,5,10,15,20].map(num => `<option value="${num}" ${n === num ? "selected" : ""}>Top ${num}</option>`);
  return `<label class="top-n">Recommendations<select id="top-n">${options.join("")}</select></label>`;
}

export function detail(p) {
  const specs = Object.entries(p.specifications).map(([k,v]) =>
    `<div><dt>${esc(k)}</dt><dd>${esc(v)}</dd></div>`);
  return `<div class="detail">
    <div class="picture">${photo(p)}</div>
    <article>
      <div class="meta">${esc(p.brand)} · ${esc(p.category)} ${rating(p)}</div>
      <h3>${esc(p.product_name)}</h3>
      <div class="meta"><b class="price">${money(p.price)}</b>${stock(p)}</div>
      <p>${esc(p.description)}</p>
        <dl class="specs">${specs.join("")}</dl>
        <a class="admin-only" href="/sales-forecasting?product_id=${p.product_id}" style="color:var(--accent)">View sales forecast →</a>
      <details data-feedback="${p.product_id}"><summary>Customer Reviews &amp; Sentiment</summary><section>Loading…</section></details>
      <div class="tags">${p.tags.map(t => `<span class="tag">${esc(t)}</span>`).join("")}</div>
      ${topCount(5)}
      <button class="primary" data-similar="${p.product_id}">${icon("similar")} Find Similar Products</button>
    </article></div>`;
}

export function results({ selected_product: p, recommendations }, n) {
  return `<div class="source" data-source="${p.product_id}">${photo(p)}
      <div><small>Selected product</small><h3>${esc(p.product_name)}</h3>${money(p.price)}</div>${topCount(n)}
    </div>
    <p>Closest matches first. Select Compare to see how each attribute affects the score.</p>
    <div class="cards">${recommendations.map((item, i) => card(item, p.product_id, i+1)).join("") || "<p>No other products available.</p>"}</div>`;
}

export function pages(current, total) {
  if (total <= 1) return "";
  const start = Math.max(1, Math.min(current - 2, total - 4));
  const numbers = [];
  for (let n = start; n <= Math.min(start + 4, total); n++) {
    numbers.push(`<button data-page="${n}" aria-label="Page ${n}" ${n === current ? 'aria-current="page"' : ""}>${n}</button>`);
  }
  return `<button aria-label="Previous page" data-page="${current-1}" ${current === 1 ? "disabled" : ""}>${icon("left")}</button>
    ${numbers.join("")}
    <button aria-label="Next page" data-page="${current+1}" ${current === total ? "disabled" : ""}>${icon("right")}</button>`;
}

export function workflow() {
  const steps = [
    ["box","Product dataset","A CSV row stores one product, its description, price, brand and specifications."],
    ["filter","Data preprocessing","Pandas removes duplicates and cleans terms so “Over-ear” and “over ear” match."],
    ["rupee","Feature engineering","Scale the price and spread it over nearby price bands. Close prices overlap."],
    ["grid","One-hot encoding and TF-IDF","Encode category and brand as binary flags. Give distinctive words more weight."],
    ["list","Feature vector creation","Normalize the four groups, scale each by the square root of its weight and join them into one row."],
    ["compare","Cosine similarity","Compare the direction of each product vector with the selected one."],
    ["filter","Ranking","Remove the selected product, then sort by score. The lower product ID wins a tie."],
    ["similar","Top N similar products","Top matches show shared features and price differences."],
  ];
  return steps.map(([shape,title,body]) => `<li><i>${icon(shape)}</i><h3>${title}</h3><p>${body}</p></li>`).join("");
}
