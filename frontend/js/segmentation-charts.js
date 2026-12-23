import { count, currency, color, ordered, short, percent } from "./segmentation-views.js";

const charts = new Map();
const css = name => getComputedStyle(document.documentElement).getPropertyValue("--" + name).trim();
const compact = new Intl.NumberFormat("en-IN", { notation: "compact", maximumFractionDigits: 1 });
const rupees = value => "₹" + compact.format(value);
const reduced = matchMedia("(prefers-reduced-motion: reduce)");

export function clearCharts() {
  charts.forEach(chart => chart.destroy());
  charts.clear();
}

export function draw(id, type, data, options = {}, plugins = []) {
  // Replace an earlier chart on this canvas so route changes never stack charts.
  const canvas = document.getElementById(id);
  if (!canvas) return;
  charts.get(id)?.destroy();
  if (!window.Chart) {
    canvas.parentElement.textContent = "Chart.js could not load. Reload the page to retry.";
    return;
  }
  const { plugins: overrides, ...settings } = options;
  Chart.defaults.color = css("secondary");
  Chart.defaults.font.family = "Inter, Segoe UI, sans-serif";
  Chart.defaults.font.size = 11;
  const chart = new Chart(canvas, {
    type, data, plugins,
    options: {
      responsive: true, maintainAspectRatio: false,
      animation: reduced.matches ? false : { duration: 430 },
      plugins: {
        legend: { display: false },
        tooltip: { padding: 11, cornerRadius: 7, displayColors: false },
        ...overrides,
      },
      ...settings,
    },
  });
  charts.set(id, chart);
  return chart;
}

export function axis(title = "") {
  return {
    border: { display: false }, grid: { color: css("line"), drawTicks: false },
    ticks: { padding: 8, maxTicksLimit: 6, precision: 0 },
    title: { display: !!title, text: title, font: { weight: 550, size: 12 } },
    beginAtZero: true,
  };
}
const categoryAxis = () => ({
  border: { display: false }, grid: { display: false },
  ticks: { padding: 7, maxRotation: 0, autoSkip: false },
});

export function overviewCharts(summary, onChoose) {
  const segments = ordered(summary.segments);
  const labels = segments.map(s => short(s.segment));
  const colors = segments.map(s => color(s.segment_id));
  const interactions = {
    onClick(_, hits) { if (hits.length) onChoose(segments[hits[0].index].segment_id); },
    onHover(e, hits) { e.native.target.style.cursor = hits.length ? "pointer" : "default"; },
  };
  draw("distribution","doughnut", {
    labels,
    datasets: [{ data: segments.map(s => s.customer_count), backgroundColor: colors,
      borderColor: css("panel"), borderWidth: 3, hoverOffset: 5, borderRadius: 3 }],
  }, {
    ...interactions, cutout: "71%", layout: {padding: 5},
    plugins: { tooltip: { callbacks: { label: ({dataIndex:i}) =>
      `${count(segments[i].customer_count)} buyers · ${percent(segments[i].customer_percentage)}` } } },
  });
  const x = axis();
  x.ticks.callback = rupees;
  x.ticks.maxTicksLimit = 4;
  const y = categoryAxis();
  y.ticks.color = css("ink");
  // Place values after the bars so even very small segments remain readable.
  const amounts = {
    id: "amounts",
    afterDatasetsDraw(chart) {
      const ctx = chart.ctx;
      ctx.save();
      ctx.font = "550 11px Inter, sans-serif";
      ctx.textBaseline = "middle";
      ctx.fillStyle = css("ink");
      chart.getDatasetMeta(0).data.forEach((bar,i) => {
        ctx.fillText(rupees(segments[i].total_revenue), bar.x + 6, bar.y);
      });
      ctx.restore();
    },
  };
  draw("revenue","bar", {
    labels, datasets: [{ data: segments.map(s => s.total_revenue), backgroundColor: colors,
      borderRadius: 4, borderSkipped: false, maxBarThickness: 24, barPercentage: .82 }],
  }, {
    ...interactions, indexAxis:"y", scales:{ x,y }, layout:{padding:{right:62}},
    plugins:{ tooltip:{ callbacks:{label: ({dataIndex:i}) => {
      const s = segments[i];
      return [`${currency(s.total_revenue)} · ${percent(s.revenue_percentage)}`,
        `${count(s.customer_count)} customers`, `Average spend ${currency(s.average_monetary)}`];
    } } } },
  }, [amounts]);
}

const titles = { recency:"Recency (days)", frequency:"Frequency (orders)", monetary:"Monetary (₹)" };
const features = Object.keys(titles);

export function scatter(summary, points, onBuyer) {
  // Each segment gets customer points and a separately toggleable cluster centre.
  const [x, y] = document.getElementById("axes").value.split(",");
  const groups = ordered(summary.segments);
  const datasets = [];
  for (const g of groups) {
    const tint = color(g.segment_id);
    const common = { label: g.segment, segmentId:g.segment_id,
      hidden:document.querySelector(`[data-toggle="${CSS.escape(g.segment_id)}"]`)?.getAttribute("aria-pressed") === "false" };
    datasets.push({
      ...common, order:1, pointRadius:3.5, pointHoverRadius:6, backgroundColor:tint,
      borderWidth:0, pointStyle:"circle",
      data:points.filter(p => p.cluster_id === g.cluster_id).map(p => ({ x:p[x], y:p[y], ...p })),
    });
    const [recency, frequency, monetary] = g.raw_centroid;
    datasets.push({
      ...common, order:0, pointStyle:"rectRot", pointRadius:9, pointHoverRadius:10,
      borderColor:css("ink"), borderWidth:2, backgroundColor:tint,
      data:[{ x:g.raw_centroid[features.indexOf(x)], y:g.raw_centroid[features.indexOf(y)],
        recency,frequency,monetary }],
    });
  }
  function featureAxis(key) {
    const scale = axis(titles[key]);
    if (key === "monetary") scale.ticks.callback = rupees;
    return scale;
  }
  draw("scatter","scatter",{ datasets },{
    scales:{x:featureAxis(x),y:featureAxis(y)},
    interaction:{ mode:"nearest",intersect:true },
    onClick(_, hits, chart) {
      const hit = hits[0];
      if (!hit) return;
      const id = chart.data.datasets[hit.datasetIndex].data[hit.index].customer_id;
      if (id) onBuyer(id);
    },
    plugins:{tooltip:{displayColors:false, callbacks:{
      title: ([hit]) => hit.raw.customer_id || "Cluster centre",
      label: ({dataset, raw:p}) => [dataset.label, `Recency · ${count(p.recency)} days`,
        `Frequency · ${count(p.frequency)} orders`, `Monetary · ${currency(p.monetary)}`],
    }}},
  });
}

export function toggleGroup(button) {
  const chart = charts.get("scatter");
  if (!chart) return;
  const visible = button.getAttribute("aria-pressed") !== "true";
  button.setAttribute("aria-pressed",visible);
  chart.data.datasets.forEach((set,i) => {
    if (set.segmentId === button.dataset.toggle) chart.setDatasetVisibility(i, visible);
  });
  chart.update();
}

export function distributions(series) {
  for (const [key, values] of Object.entries(series)) {
    const x = axis("Customers");
    draw(key,"bar", {labels:values.map(b => b.label), datasets:[{
      label:"Customers", data:values.map(b => b.count), backgroundColor:css("accent"),
      maxBarThickness:18,borderRadius:4,
    }]}, {indexAxis:"y",scales:{x,y:categoryAxis()}});
  }
}

export function modelCharts(metrics) {
  const rows = metrics.elbow_results;
  for (const [id,key,label] of [["elbow","inertia","Inertia"],["silhouette","silhouette_score","Silhouette"]]) {
    const y = axis();
    y.beginAtZero = false;
    delete y.ticks.precision;
    const x = categoryAxis();
    x.title = { display:true,text:"Number of clusters (K)" };
    draw(id,"line",{labels:rows.map(r => r.k),datasets:[{
      label, data:rows.map(r => r[key]), borderWidth:2.3, borderColor:css("accent"),
      pointBackgroundColor:rows.map(r => r.k === metrics.selected_k ? "#e28a33" : css("accent")),
      pointRadius:rows.map(r => r.k === metrics.selected_k ? 6 : 3), pointHoverRadius:7,
    }]}, {scales:{x,y},interaction:{mode:"index",intersect:false},
      plugins:{tooltip:{callbacks:{title:([hit]) => `K = ${hit.label}${Number(hit.label) === metrics.selected_k ? " (selected)" : ""}`,
        label:hit => [label + " · " + hit.raw.toFixed(4), "Smallest group · " + rows[hit.dataIndex].min_cluster_size]}}}});
  }
}

export function monthly(records) {
  const y = axis("Net spending");
  y.ticks.callback = rupees;
  const orders = axis("Orders");
  orders.position = "right";
  orders.grid.display = false;
  const x = categoryAxis();
  x.ticks = {maxTicksLimit:7,maxRotation:45};
  draw("monthly","bar", {
    labels:records.map(r => new Date(r.month+"-01T00:00:00").toLocaleDateString("en-GB",{month:"short",year:"2-digit"})),
    datasets:[
      {type:"line",label:"Orders",data:records.map(r => r.frequency),yAxisID:"orders",
        pointRadius:3,backgroundColor:"#d38424",borderColor:"#d38424",borderWidth:2},
      {label:"Net spending",data:records.map(r => r.monetary),backgroundColor:css("accent"),
        borderRadius:4,maxBarThickness:30},
    ],
  },{interaction:{mode:"index",intersect:false}, scales:{x,y,orders},plugins:{
    legend:{display:true,position:"bottom",labels:{usePointStyle:true,boxHeight:8}},
    tooltip:{callbacks:{label:hit => hit.dataset.label + " · " + (hit.datasetIndex ? currency(hit.raw) : hit.raw)}},
  }});
}
