import { analytics } from "./segmentation-api.js";
import { forecastReply } from "./forecast-chat.js";
import { churnReply } from "./churn-chat.js";
import { escapeHTML as esc, money } from "./components.js";
import { count, percent } from "./segmentation-views.js";

const profile = c => `<a href="#customer/${c.customer_id}">${esc(c.customer_name)} · ${c.customer_id}</a>`;
const show = g => `<button class="chat-link" data-segment="${esc(g.segment_id)}">View ${esc(g.segment)}</button>`;
const links = items => `<div class="customer-reply">${items.join("")}</div>`;

// Return null when the catalog's original product intent handler should run.
export async function customerReply(input) {
  const query = input.toLowerCase().replaceAll("-", " ").replace(/\s+/g, " ");
  const id = input.toUpperCase().match(/\bCUST\d{4,}\b/)?.[0];
  const forecast = await forecastReply(query);
  if (forecast) return forecast;
  const churn = await churnReply(query,id);
  if (churn) return churn;
  if (id) {
    try {
      const c = await analytics.segment(id);
      const score = c.rfm_scores;
      return `${esc(c.segment)} · ${esc(c.customer_name)}. ` + (score ?
        `RFM code ${score.rfm_code} (${score.total_score}/15). Last purchase ${c.rfm.recency} days ago,
        ${c.rfm.frequency} orders, ${money(c.rfm.monetary)} net spending.` :
        "There are no qualifying purchases to score.") + links([profile(c)]);
    } catch (error) {
      if (error.message.includes("not found")) return "That customer ID is missing from the synthetic dataset.";
      throw error;
    }
  }
  if (/k\s?means|clustering/.test(query)) {
    const m = await analytics.metrics();
    return `K-Means groups buyers by distance to a cluster centre using scaled recency, order count and spending. ${esc(m.selection_reason)}` +
      links(['<a href="#ml">Inspect model metrics</a>']);
  }
  if (/recency/.test(query) && !/\d+ days/.test(query)) {
    const s = await analytics.summary();
    return `Recency is the number of days from the most recent qualifying purchase to ${s.reference_date}. A smaller number means a more recent order.`;
  }
  const days = query.match(/(\d+)\s*days?/);
  if (days && /purchas|inactive|recency|customer/.test(query)) {
    const min_recency = Number(days[1]);
    const page = await analytics.customers({min_recency,page_size:3,sort:"recency_desc"});
    return `${count(page.total)} buyers last purchased at least ${min_recency} days ago.` +
      links([...page.customers.map(profile),`<button class="chat-link" data-inactive-days="${min_recency}">View matching customers</button>`]);
  }
  if (!/customer|segment|revenue|re\s?engage|loyal|at risk|high value|inactive|rfm|\bcust\d/.test(query)) return null;
  const s = await analytics.summary();
  if (/revenue|highest spend/.test(query)) {
    const highest = [...s.segments].sort((a,b) => b.total_revenue - a.total_revenue)[0];
    if (!highest) return "There are no classified buyers yet.";
    return `${esc(highest.segment)} lead with ${money(highest.total_revenue)} in revenue (${percent(highest.revenue_percentage)}).` + links([show(highest)]);
  }
  if (/re\s?engage|win back/.test(query)) {
    const groups = s.segments.filter(g => ["at-risk","inactive","lapsed"].includes(g.segment_id));
    if (!groups.length) return "No lapsed group was identified in this snapshot.";
    return groups.map(g => `${esc(g.segment)} last purchased an average of ${count(g.average_recency)} days ago.`).join(" ") + links(groups.map(show));
  }
  const group = [...s.segments].sort((a,b) => b.segment_id.length - a.segment_id.length)
    .find(g => query.includes(g.segment_id.replaceAll("-", " ")));
  if (group) {
    const data = await analytics.customers({segment:group.segment_id,page_size:3,sort:"monetary_desc"});
    return `${esc(group.segment)} · ${count(data.total)} buyers (${percent(group.customer_percentage)}).` +
      links([...data.customers.map(profile),show(group)]);
  }
  return "Try a customer ID, a segment name, or a question about K-Means." +
    links(['<a href="#explorer">Open Customer Explorer</a>']);
}
