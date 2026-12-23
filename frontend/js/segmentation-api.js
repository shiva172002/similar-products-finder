import { request } from "./api.js";

export const analytics = {
  summary: () => request("/segments/summary"),
  charts: () => request("/segments/analytics"),
  metrics: () => request("/segments/model-metrics"),
  refresh: () => request("/segments/refresh", {}, {
    method: "POST", headers: { "X-Requested-With": "XMLHttpRequest" },
  }),
  customers: filters => request("/customers", filters),
  detail: id => request(`/customers/${encodeURIComponent(id)}`),
  segment: id => request(`/customers/${encodeURIComponent(id)}/segment`),
  orders: (id, page) => request(`/customers/${encodeURIComponent(id)}/transactions`, { page, page_size: 8 }),
};

/**
 * Fetch every matching customer page before creating the downloadable CSV;
 * the current screen page is not the whole filtered result.
 */
export async function exportCustomers(filters) {
  const rows = [["Customer ID", "Name", "City", "State", "Registered", "Segment", "Cluster",
    "First purchase", "Last purchase", "Recency (days)", "Frequency", "Monetary (INR)",
    "Average order value (INR)", "RFM code", "RFM score"]];
  let page = 1;
  while (true) {
    const data = await analytics.customers({ ...filters, page, page_size: 200 });
    for (const c of data.customers) {
      rows.push([c.customer_id, c.customer_name, c.city, c.state, c.registration_date,
        c.segment, c.cluster_id, c.first_purchase_date, c.last_purchase_date, c.rfm?.recency,
        c.rfm?.frequency, c.rfm?.monetary, c.average_order_value, c.rfm_scores?.rfm_code,
        c.rfm_scores?.total_score]);
    }
    if (page >= data.pages) break;
    page++;
  }
  // Quote commas and guard spreadsheet applications against formula-like names.
  function field(value) {
    let text = String(value ?? "");
    if (/^[\s]*[=+@-]/.test(text)) text = "'" + text;
    return '"' + text.replaceAll('"', '""') + '"';
  }
  const csv = rows.map(row => row.map(field).join(",")).join("\r\n");
  const url = URL.createObjectURL(new Blob(["\ufeff", csv], { type: "text/csv;charset=utf-8" }));
  const anchor = document.createElement("a");
  anchor.href = url;
  anchor.download = "customer-segments.csv";
  anchor.click();
  setTimeout(() => URL.revokeObjectURL(url), 1000);
  return rows.length - 1;
}
