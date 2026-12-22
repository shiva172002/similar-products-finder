import { escapeHTML as esc, money } from "./components.js";

export const count = value => value == null ? "—" : value.toLocaleString("en-IN", {maximumFractionDigits: 1});
export const percent = value => value == null ? "—" : count(value) + "%";
export const currency = value => value == null ? "—" : money(value);
export const date = value => value ? new Date(value + "T00:00:00").toLocaleDateString("en-GB", {
  day: "numeric", month: "short", year: "numeric",
}) : "—";
export const short = name => name.replace(/ Customers$/, "");
const motion = name => `<span data-motion="${name}"></span>`;
const demoOrder = ["high-value", "at-risk", "new", "loyal", "potential-loyal", "inactive"];
const chartOrder = ["high-value", "loyal", "potential-loyal", "new", "at-risk", "inactive"];
const position = (order, id) => order.includes(id) ? order.indexOf(id) : order.length;
export const ordered = segments => [...segments].sort((a,b) =>
  position(chartOrder, a.segment_id) - position(chartOrder, b.segment_id));

export function color(id) {
  const base = chartOrder.find(key => id === key || id.startsWith(key + "-"));
  const colors = { "high-value":"#14956a", loyal:"#4175d6", new:"#0fa7b1", "potential-loyal":"#7963ce",
    "at-risk":"#e28a33", inactive:"#8491a3", "no-history":"#82909a", unclassified:"#927054" };
  if (colors[base || id]) return colors[base || id];
  const hue = [...id].reduce((sum, char) => (sum * 31 + char.charCodeAt(0)) % 360, 0);
  return `hsl(${hue}, 53%, 49%)`;
}
const dot = id => `<span class="dot" style="background:${color(id)}"></span>`;
export const badge = item => `<span class="segment-badge" style="--tint:${color(item.segment_id)}">
  ${dot(item.segment_id)}${esc(short(item.segment))}</span>`;
const link = (item, label) => `<button class="text-link" data-segment="${esc(item.segment_id)}">${label}</button>`;
export const title = (heading, text) => `<div class="block-title"><h2>${heading}</h2><p>${text}</p></div>`;
export const chart = (id, label) => `<div class="plot"><canvas id="${id}" role="img" aria-label="${esc(label)}"></canvas></div>`;
export const loading = (text = "Loading analytics…") => `<div class="empty waiting" role="status">${motion("segments")}${text}</div>`;
export const failure = (error, action = "reload") => `<div class="empty" role="alert"><p>${esc(error.message)}</p>
  <button class="secondary" data-task="${action}">Try again</button></div>`;
const list = texts => `<ul class="insight-list">${texts.map(t => `<li>${esc(t)}</li>`).join("")}</ul>`;

// Use the same table structure for comparisons, customers and orders.
// At narrow widths the data-label attributes become row labels.
export function table(labels, rows, caption) {
  return `<table class="data-table" aria-label="${esc(caption)}"><thead><tr>
    ${labels.map(l => `<th scope="col">${esc(l)}</th>`).join("")}</tr></thead><tbody>
    ${rows.map(row => `<tr>${row.map((cell,i) => `<td data-label="${esc(labels[i])}">${cell}</td>`).join("")}</tr>`).join("")}
    </tbody></table>`;
}

function kpis(summary) {
  const find = id => summary.segments.find(s => s.segment_id === id);
  const cards = [
    ["groups", "Total customers", count(summary.total_customers), "all"],
    ["revenue", "Total revenue", currency(summary.total_revenue)],
    ["spending", "Avg. customer spending", currency(summary.average_customer_spending)],
    ["orders", "Avg. order value", currency(summary.average_order_value)],
    ["high-value", "High-value customers", count(find("high-value")?.customer_count), find("high-value")?.segment_id],
    ["at-risk", "At-risk customers", count(find("at-risk")?.customer_count), find("at-risk")?.segment_id],
    ["new", "New customers", count(find("new")?.customer_count), find("new")?.segment_id],
    ["segments", "Customer segments", count(summary.total_segments), "profiles"],
  ];
  return `<div class="kpis box">${cards.map(([name, label, value, target]) => {
    const tag = target ? "button" : "div";
    const action = target ? `data-kpi="${esc(target)}"` : "";
    const tone = chartOrder.includes(name) ? color(name) : "var(--accent)";
    return `<${tag} class="kpi" ${action} style="--tone:${tone}"><span class="metric-icon" data-motion="${name}"></span>
      <span class="metric-label">${label}</span><strong>${value}</strong></${tag}>`;
  }).join("")}</div>`;
}

function summaryTable(summary) {
  const rows = ordered(summary.segments).map(s => [badge(s), count(s.customer_count), percent(s.customer_percentage),
    count(s.average_recency) + " days", count(s.average_frequency), money(s.average_monetary),
    money(s.total_revenue), percent(s.revenue_percentage), link(s,"View customers")]);
  return `<section class="box"><div class="box-top"><h2>Segment summary</h2></div>
    ${table(["Segment","Customers","Share","Avg. recency","Avg. orders","Avg. spending","Revenue","Revenue share","Explore"],rows,"Cluster averages and totals")}
    <div class="box-note">Customer shares use classified buyers. Average customer spending above includes every account.
    ${link({segment_id:"no-history"},count(summary.no_purchase_history) + " without qualifying purchases")}
    ${summary.unclassified_customers ? link({segment_id:"unclassified"}, count(summary.unclassified_customers) + " unclassified buyers") : ""}</div></section>`;
}

export function overview(s,m) {
  if (!s.segments.length) return kpis(s) + `<div class="box padded">${title("No clusters available",esc(m.selection_reason))}
    <a class="text-link" href="#explorer">Browse customers</a></div>`;
  const legend = ordered(s.segments).map(item => `<button class="legend-row" data-segment="${esc(item.segment_id)}">
    ${dot(item.segment_id)}<span>${esc(short(item.segment))}</span><b>${count(item.customer_count)}</b>
    <small>${percent(item.customer_percentage)}</small></button>`);
  return kpis(s) + `<div class="pair distribution">
    <section class="box padded">
      <div class="box-top"><h2>Customer distribution</h2><a class="text-link" href="#segments">View segments</a></div>
      <div class="ring-layout">
        <div class="ring">${chart("distribution","Customer share by segment")}
          <div><strong>${count(s.classified_customers)}</strong>Classified</div>
        </div>
        <div class="chart-list">${legend.join("")}</div>
      </div>
    </section>
    <section class="box padded">
      <div class="box-top"><h2>Revenue by segment</h2><span class="unit">Net revenue · INR</span></div>
      ${chart("revenue","Rupees earned per customer segment")}
    </section>
  </div>${summaryTable(s)}
  <div class="box padded callout"><span data-motion="clusters"></span>
  <div><h3>Explore the model</h3><p>See how K-Means grouped ${count(s.classified_customers)} buyers using recency, frequency and spending.</p></div>
  <a class="secondary" href="#ml">ML Insights</a></div>`;
}

export function explorer(s, filters) {
  const segments = [...ordered(s.segments), {segment_id:"no-history",segment:"No Purchase History"}];
  if (s.unclassified_customers) segments.push({segment_id:"unclassified",segment:"Unclassified"});
  const option = (key,name,selected) => `<option value="${esc(key)}" ${key === selected ? "selected" : ""}>${esc(name)}</option>`;
  const sorts = [["customer_id_asc","Customer ID"],["customer_name_asc","Name A–Z"],["monetary_desc","Highest spending"],
    ["monetary_asc","Lowest spending"],["frequency_desc","Most orders"],["frequency_asc","Fewest orders"],
    ["recency_asc","Most recent"],["recency_desc","Longest inactive"]];
  const range = (field, label) => `<fieldset><legend>${label}</legend>${["min","max"].map((bound,i) => {
    const name = bound + "_" + field;
    return `<input type="number" name="${name}" placeholder="${i ? "Max" : "Min"}" min="0"
      step="${field === "spending" ? "0.01" : 1}" aria-label="${i ? "Maximum" : "Minimum"} ${label}" value="${esc(filters[name] ?? "")}">`;
  }).join("")}</fieldset>`;
  const expanded = Object.keys(filters).some(key => /^(min|max)_/.test(key) && filters[key] !== "");
  return `<section class="box">
    <div class="box-top"><h2>Customer Explorer <span id="result-count" aria-live="polite"></span></h2>
    <button class="text-link" data-task="clear">Clear filters</button></div>
    <form id="customer-filters">
      <div class="field-row">
        <label class="find-customer">${motion("search")}<input type="search" placeholder="Customer name or ID"
          maxlength="80" name="search" aria-label="Customer name or ID" value="${esc(filters.search ?? "")}"></label>
        <select name="segment" aria-label="Customer segment"><option value="">All segments</option>
          ${segments.map(t => option(t.segment_id,t.segment,filters.segment)).join("")}</select>
        <select name="sort" aria-label="Customer sort order">${sorts.map(([id,label]) => option(id,label,filters.sort)).join("")}</select>
        <button class="secondary" data-task="ranges" type="button" aria-controls="ranges" aria-expanded="${expanded}">${motion("sliders")} Filters</button>
      </div>
      <div id="ranges" ${expanded ? "" : "hidden"}>
        ${range("spending","Spending (₹)")}${range("frequency","Orders") }${range("recency","Inactivity (days)")}
        <button class="primary">Apply filters</button>
      </div>
    </form>
    <div id="people"></div>
  </section>`;
}

function pagination(data, type) {
  if (data.pages <= 1) return "";
  return `<nav class="pager" aria-label="${type} pagination"><button class="secondary" data-${type}="${data.page-1}"
    ${data.page === 1 ? "disabled" : ""}>Previous</button>
    <span>Page ${data.page} of ${data.pages}</span>
    <button class="secondary" data-${type}="${data.page+1}" ${data.page === data.pages ? "disabled" : ""}>Next</button></nav>`;
}

export function customerRows(data) {
  if (!data.total) return `<div class="empty"><h3>No matching customers</h3><p>Try a different name or widen the filters.</p>
    <button class="secondary" data-task="clear">Clear filters</button></div>`;
  const rows = data.customers.map(c => [
    `<a href="#customer/${c.customer_id}">${esc(c.customer_name)}</a><small>${c.customer_id}</small>`,
    esc(c.city),date(c.last_purchase_date), c.rfm ? count(c.rfm.recency) + " days" : "—",
    count(c.rfm?.frequency), currency(c.rfm?.monetary), c.rfm_scores ? c.rfm_scores.total_score + "/15" : "—",
    badge(c), `<a href="#customer/${c.customer_id}" class="text-link" aria-label="View details for ${esc(c.customer_name)}">View details</a>`]);
  return table(["Customer","City","Last purchase","Recency","Orders","Spending","RFM","Segment","Profile"],rows,"Customer list") + pagination(data,"people");
}

export function detail(c) {
  const values = [["Registered",date(c.registration_date)], ["Customer tenure",count(c.customer_tenure) + " days"],
    ["First purchase",date(c.first_purchase_date)],["Last purchase",date(c.last_purchase_date)],
    ["Avg. order value",currency(c.average_order_value)],["All orders",count(c.total_orders)]];
  const indicators = c.rfm ? [
    ["Recency", count(c.rfm.recency) + " days", c.rfm_scores.recency_score,"Days since the last purchase. Fewer days earn a higher score."],
    ["Frequency", count(c.rfm.frequency) + " orders", c.rfm_scores.frequency_score,"Each qualifying order counts once, even with several items."],
    ["Monetary", money(c.rfm.monetary), c.rfm_scores.monetary_score,"Net spending after discounts and refunds."],
  ] : [];
    return `<div class="box-top"><a class="text-link" href="#explorer">← Customer Explorer</a>
    <a class="text-link" href="/churn-prediction#customer/${c.customer_id}">View churn analysis →</a></div>
  <section class="box padded">
    <div class="profile"><span class="avatar" data-motion="profile"></span>
      <div><h2>${esc(c.customer_name)}</h2><p>${c.customer_id} · ${esc(c.city)}, ${esc(c.state)}</p></div>
      ${badge(c)}${c.cluster_id != null ? `<span>Cluster ${c.cluster_id}</span>` : ""}
    </div>
    <dl class="facts">${values.map(([key,v]) => `<div><dt>${key}</dt><dd>${v}</dd></div>`).join("")}</dl>
  </section>
  ${c.rfm ? `<section class="box padded">
    <div class="box-top"><h2>RFM breakdown</h2><strong>Code ${esc(c.rfm_scores.rfm_code)} · ${c.rfm_scores.total_score}/15</strong></div>
    <div class="three">${indicators.map(([label,value,score,why]) => `<div class="indicator">
      <h3>${label}</h3><strong>${value}</strong><b>${score}/5</b>
      <div class="ticks">${[1,2,3,4,5].map(i => `<i class="${i <= score ? "on" : ""}"></i>`).join("")}</div><p>${why}</p></div>`).join("")}</div>
  </section>` : ""}
  <div class="pair"><section class="box padded"><h2>Why this classification?</h2><p>${esc(c.explanation)}</p>${list(c.insights)}</section>
    <section class="box padded"><h2>Suggested actions</h2>${list(c.marketing_recommendations)}<p>Suggestions only. No messages are sent.</p></section></div>
  ${c.rfm ? `<section class="box padded"><div class="box-top"><h2>Purchase behaviour</h2><span class="unit">Monthly net spending and orders</span></div>
    ${chart("monthly","Monthly customer spending and frequency")}</section>` : ""}
  <section class="box"><div class="box-top"><h2>Purchase history</h2><span class="unit">Amounts reflect discounts and refunds</span></div><div id="orders"></div></section>`;
}

export function orderRows(data) {
  if (!data.transactions.length) return '<div class="empty">No orders in this analysis period.</div>';
  const rows = data.transactions.map(t => [esc(t.order_id),esc(t.product_name),date(t.order_date),t.quantity,
    money(t.total_amount),money(t.refund_amount),money(t.net_amount),esc(t.order_status),
    t.qualifying ? `<button class="text-link" data-similar="${t.product_id}">Find Similar Products</button>` : "—"]);
  return table(["Order","Product","Date","Qty","Amount","Refund","Net","Status","Discover"],rows,"Order history") + pagination(data,"orders");
}

export function profiles(s) {
  return `<section class="box padded">
    <div class="box-top"><h2>Customer clusters</h2>
      <select id="axes" aria-label="Scatter plot axes">
        <option value="recency,frequency">Recency × Frequency</option>
        <option value="frequency,monetary">Frequency × Monetary</option>
        <option value="recency,monetary">Recency × Monetary</option>
      </select>
    </div>
    <p>Each dot represents one buyer. Diamonds mark cluster centres transformed back to the original units. These are two-dimensional views of the same three-feature model.</p>
    <div class="visibility">${ordered(s.segments).map(g =>
      `<button data-toggle="${esc(g.segment_id)}" aria-pressed="true">${dot(g.segment_id)}${esc(short(g.segment))}</button>`).join("")}</div>
    ${chart("scatter","Customer RFM values and K-Means cluster centres")}
  </section>
  <div class="pair">${ordered(s.segments).map(g => `<article class="box padded">
    <div class="box-top">${badge(g)}${link(g,"View customers")}</div><p>${esc(g.explanation)}</p>
    ${list(g.marketing_recommendations)}</article>`).join("")}</div>`;
}

export function rfmView(metrics) {
  const topics = [
    ["recency","Recency","Days since the last qualifying purchase. A more recent purchase earns a higher score."],
    ["frequency","Frequency","Distinct qualifying orders in the window. Several items on one order count once."],
    ["monetary","Monetary","Net rupees across qualifying orders after subtracting refunds once."],
  ];
  const rows = metrics.samples.map(sample => [`<a class="text-link" href="#customer/${sample.customer_id}">${sample.customer_id}</a>`,
    ...sample.raw.map((v,i) => i === 2 ? money(v) : count(v)), ...sample.scaled.map(v => v.toFixed(3))]);
  return `<div class="three">${topics.map(([key,label,meaning]) => `<section class="box padded"><h2>${label}</h2>
    <p>${meaning}</p>${chart(key, label + " distribution in customers")}</section>`).join("")}</div>
    <div class="box padded"><h2>How scores work</h2>
      <p>Each feature gets a score from 1 to 5 based on its percentile among buyers. Tied values share a score.
      The three digits form an RFM code and add up to a score out of 15. K-Means uses the scaled measurements directly.</p></div>
    <section class="box"><div class="box-top"><h2>Before and after scaling</h2><span class="unit">NumPy · log1p and Z-score</span></div>
    ${table(["Customer","Days","Orders","Net spending","R scaled","F scaled","M scaled"],rows,"Feature transformations")}
    <div class="box-note">Compress large values with log(1 + x), subtract the feature mean and divide by its standard deviation. This keeps rupee amounts from overwhelming order counts.</div></section>`;
}

export function machine(s, m) {
  const steps = [
    ["orders","Customer transactions","Connect a customer to the purchase lines in the analysis period."],
    ["process","Clean with Pandas","Validate dates, products and amounts. Exclude cancelled and fully refunded purchases."],
    ["rfm","Calculate RFM","Group qualifying lines by customer. Measure days since purchase, count distinct orders and sum net rupees."],
    ["scaling","Transform features","Apply log(1 + x) to soften the effect of unusually large values."],
    ["scaling","Normalize with NumPy","Centre each feature on its mean and scale by its spread. Constant features become zero."],
    ["overview","Choose K",m.selection_reason],
    ["clusters","Fit K-Means","Assign buyers to the nearest centre in scaled RFM space, then recompute centres until stable."],
    ["segments","Name the groups","Use original purchase patterns and tenure to describe each cluster. Cluster numbers have no fixed meaning."],
    ["groups","Interpret behaviour","Compare group averages and revenue shares to suggest customer outreach."],
    ["process","Return data via FastAPI","Serve validated results from the in-memory snapshot without training again."],
    ["overview","Explore the dashboard","Use the charts and tables to inspect a segment, then open one of its customer profiles."],
  ];
  const rows = s.segments.map(g => [g.cluster_id,badge(g),count(g.average_recency),count(g.average_frequency),
    money(g.average_monetary),count(g.customer_count),g.centroid.map(n => n.toFixed(2)).join(" / ")]);
  return `<section class="box padded"><div class="box-top"><h2>K-Means model</h2>
    <span class="unit">Seed 42 · 20 initializations · 300 iterations maximum</span></div>
    <div class="model-values"><span>Selected K <b>${m.selected_k || "—"}</b></span>
      <span>Silhouette <b>${m.silhouette_score?.toFixed(4) ?? "—"}</b></span>
      <span>Inertia <b>${m.inertia?.toFixed(2) ?? "—"}</b></span>
      <span>Elbow K <b>${m.elbow_k ?? "—"}</b></span></div>
    <p>${esc(m.selection_reason)}</p></section>
    <div class="pair"><section class="box padded"><h2>Elbow method</h2><p>Inertia measures squared distances to cluster centres. Look for the bend where improvement slows.</p>
      ${chart("elbow","Inertia by candidate K")}</section>
      <section class="box padded"><h2>Silhouette scores</h2><p>Scores closer to 1 indicate better separation. Near 0, groups overlap. A negative score suggests a closer neighbouring group.</p>
      ${chart("silhouette","Average silhouette for each K")}</section></div>
    <section class="box"><div class="box-top"><h2>Cluster centroids</h2><span class="unit">Group means and model coordinates</span></div>
      ${table(["Cluster","Segment","Avg. days","Avg. orders","Avg. spending","Buyers","Scaled centre R / F / M"],rows,"Cluster centroids")}</section>
    <section class="box padded"><h2>Machine learning workflow</h2>
      <div class="steps">${steps.map(([symbol,label,body],i) => `<details ${i ? "" : "open"}><summary>${motion(symbol)}${i+1}. ${label}</summary><p>${esc(body)}</p></details>`).join("")}</div></section>`;
}

export function demos(summary) {
  const examples = [...summary.demos].sort((a,b) => position(demoOrder,a.segment_id) - position(demoOrder,b.segment_id));
  return title("Try Demo","Meet the buyer nearest each cluster centre in scaled RFM space. Choose a profile to inspect their orders and scores.") +
    `<div class="three">${examples.map(c => `<a class="box padded demo-profile" href="#customer/${c.customer_id}">
      <div class="box-top">${badge(c)}${motion(chartOrder.includes(c.segment_id) ? c.segment_id : "profile")}</div>
      <h3>${esc(c.customer_name)}</h3><p>${c.customer_id} · ${esc(c.city)}</p>
      <dl class="facts"><div><dt>Last order</dt><dd>${count(c.rfm.recency)} days ago</dd></div>
      <div><dt>Orders</dt><dd>${count(c.rfm.frequency)}</dd></div><div><dt>Net spending</dt><dd>${money(c.rfm.monetary)}</dd></div></dl>
      <span class="text-link">View customer profile →</span></a>`).join("") || "<p>No classified customers to demonstrate.</p>"}</div>`;
}
