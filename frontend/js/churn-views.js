import {escapeHTML as esc} from "./components.js";
import {count,currency,date,table,title,chart,short} from "./segmentation-views.js";
import {colors} from "./churn-charts.js";

export const pct=x=>x==null?"—":(100*x).toFixed(2)+"%";
const bands=["Low Risk","Medium Risk","High Risk","Very High Risk"];
const tone=r=>colors[bands.indexOf(r.risk_category)]||"#87918e";
export const box=(heading,body,extra="")=>`<section class="box padded"><div class="box-top"><h2>${heading}</h2>${extra}</div>${body}</section>`;
const link=r=>`<a href="#customer/${r.customer_id}">${esc(r.customer_name)}<small>${r.customer_id}</small></a>`;
const badge=r=>`<span class="segment-badge" style="--tint:${tone(r)}"><i class="dot" style="background:${tone(r)}"></i>${r.risk_category||r.status}</span>`;
const bar=r=>r.risk_category?`<span class="prob">${pct(r.churn_probability)}<i style="width:${r.churn_percentage}%;background:${tone(r)}"></i></span>`:"—";
const facts=values=>`<div class="values">${values.map(([name,value])=>`<div><small>${name}</small><strong>${value}</strong></div>`).join("")}</div>`;
const bullets=items=>`<ul class="points">${items.map(s=>`<li>${esc(s)}</li>`).join("")}</ul>`;
const kpi=(icon,label,value,attrs="",color="var(--accent)")=>`<${attrs?"button":"div"} class="kpi" ${attrs}>
  <span class="metric-icon" style="--tone:${color}" data-motion="${icon}"></span><span class="metric-label">${label}</span><strong>${value}</strong></${attrs?"button":"div"}>`;

export function overview(s){
  const n=s.eligible_customers;
  const entries=Object.entries(s.risk_distribution);
  const legend=entries.map(([name,num],i)=>`<button class="legend-row" data-risk="${name}">
    <i class="dot" style="background:${colors[i]}"></i><span>${name}</span><b>${count(num)}</b><small>${n?(100*num/n).toFixed(1)+"%":"—"}</small></button>`).join("");
  return `<section class="box kpis">
    ${kpi("risk","Eligible customers",count(n),'data-status="Eligible"')}
    ${kpi("churn","Average probability",pct(s.average_churn_probability))}
    ${kpi("behaviour","Expected churn count",count(s.expected_churn_count))}
    ${kpi("retain","High-value at risk",count(s.high_value_at_risk),'data-valuable="1"')}
    ${entries.map(([name,num],i)=>kpi("band"+i,name,count(num),'data-risk="'+name+'"',colors[i])).join("")}
    </section>
    <div class="pair distribution">
    ${box("Churn risk distribution",`<div class="ring-layout"><div class="ring">${chart("bands","Eligible customers by risk")}<div><strong>${count(n)}</strong>Eligible</div></div><div class="chart-list">${legend}</div></div>`,'<a class="text-link" href="#risk">View customers →</a>')}
    ${box("Average risk by segment",chart("segments","Eligible segment means"),'<span class="unit">Eligible buyers only</span>')}
    </div>
    <p class="unit">Of ${count(s.total_customers)} accounts, ${count(s.already_inactive)} were already inactive, ${s.no_purchase_history} had no purchases and ${s.insufficient_history} lacked history. Only eligible accounts contribute to the expected count, the sum of estimated probabilities.</p>
    <div class="pair">
    ${box("Purchase behaviour",chart("relations","Customer risk against the selected measure"),'<select id="dimension" aria-label="Compare probability with"><option value="monetary">Net spend (₹)</option><option value="recency">Days since purchase</option><option value="frequency">Order count</option></select>')}
    ${box("Observed churn",chart("trend","Observed churn by historical reference date")+'<p class="unit">Historical outcomes by reference date. Gaps between splits exclude overlapping prediction windows.</p>','<span class="unit">Historical snapshots</span>')}
    </div>${priority(s)}`;
}

export function rows(data,priority=false){
  if(!data.length) return '<p class="padded">No matching customers. Try a different range or clear the filters.</p>';
  return table(["Customer","Segment","Last purchase",...(priority?[]:["Recency","Orders"]),"Net spend",...(priority?[]:["Avg. order"]),"Probability","Risk",...(priority?["Suggested action"]:[]),"Analysis"],
    data.map(r=>[link(r),esc(short(r.customer_segment)),date(r.last_purchase_date),...(priority?[]:[r.recency==null?"—":r.recency+" days",r.frequency]),
      currency(r.monetary),...(priority?[]:[currency(r.average_order_value)]),bar(r),badge(r),...(priority?[esc(r.action)]:[]),`<a href="#customer/${r.customer_id}">View →</a>`]),"Customer risk");
}

export function priority(s){
  return `<section class="box"><div class="box-top"><h2>Priority retention customers</h2><span class="exposure" data-motion="exposure">${currency(s.historical_exposure)} historical exposure</span></div>
    ${rows(s.priority,true)}<p class="box-note">Top eight by spending across High and Very High Risk. Exposure sums all past net spending in those bands. Future revenue loss is uncertain.</p></section>`;
}

export function explorer(groups,filters){
  const select=(name,label,options)=>`<label>${label}<select name="${name}">${options.map(([v,s])=>`<option value="${esc(v)}" ${filters[name]===v?"selected":""}>${esc(s)}</option>`).join("")}</select></label>`;
  const list=items=>items.map(v=>[v,v]);
  return `<section class="box"><div class="box-top"><h2>Customer Risk <span id="result-count"></span></h2><button class="text-link" data-clear>Clear filters</button></div>
  <form id="filters" class="fields padded"><label>Name or ID<input name="search" type="search" maxlength="80" placeholder="Search customers" value="${esc(filters.search||"")}"></label>
  ${select("segment","RFM segment",[["","All segments"],...groups.map(g=>[g.id,short(g.name)])])}
  ${select("risk","Risk category",[["","All bands"],...list(bands)])}
  ${select("status","Eligibility",[["","All accounts"],...list(["Eligible","Already Inactive","No Purchase History","Insufficient History"])])}
  ${select("sort","Sort by",[["churn_probability","Highest risk"],["monetary","Highest spend"],["recency","Longest inactive"],["frequency","Most orders"]])}
  ${[["spending","Spending (₹)"],["recency","Inactivity (days)"],["probability","Probability (%)"]].map(([name,label])=>`<fieldset><legend>${label}</legend>${["min","max"].map(bound=>{
    const key=bound+"_"+name;
    return `<input type="number" name="${key}" placeholder="${bound}" aria-label="${bound} ${label}" min="0" ${name==="probability"?'max="100"':""} step="${name==="recency"?"1":"any"}" value="${filters[key]==null?"":Number(filters[key])*(name==="probability"?100:1)}">`}).join("")}</fieldset>`).join("")}
    <label class="check"><input type="checkbox" name="declining" value="true" ${filters.declining?"checked":""}> Declining orders</label>
    <button class="secondary">Apply filters</button></form>
    <div id="matches" aria-live="polite"></div></section>`;
}

export function retention(s){
  return title("Retention Insights","These marketing suggestions use business rules. No messages or campaigns are sent.")+
    `<div class="three">${[["High-value · high risk","Offer a personal benefit and request feedback.","high-value"],["Loyal · medium risk","Reward repeat orders and time reminders to purchase gaps.","loyal"],["New · high risk","Help with onboarding and test a second-purchase incentive.","new"],["Low risk","Offer discovery and referral opportunities."],["Already inactive","Ask about barriers to returning before offering a comeback benefit."],["Declining orders","Compare consecutive 30-day windows and review replenishment timing."]].map(([name,body,id],i)=>box(name,`<p>${body}</p><button class="text-link jump" data-strategy="${i}">Find customers →</button>`)).join("")}</div>`+priority(s);
}

export function prediction(r){
  const p=r.churn_probability;
  return `<div class="pair">${box(r.hypothetical?"Hypothetical estimate":"Churn estimate",`<div class="estimate">
    ${p==null?"":`<div class="gauge" style="--score:${r.churn_percentage}%;--tone:${tone(r)}"><strong>${pct(p)}</strong></div>`}
    <div>${badge(r)}<p>${p==null?"A qualifying purchase in the previous 60 days and a complete data window are required.":`Estimated probability of no qualifying purchase in the next ${r.prediction_horizon_days} days.`}</p></div></div>
    ${bullets(r.behavioural_insights||[])}`)}
    ${box("Retention suggestions",bullets(r.retention_recommendations)+'<p class="unit">Rule-based suggestions only. Changing an input does not establish that an action will prevent churn.</p>', '<span data-motion="retain"></span>')}</div>
    ${p==null?"":box("What moves this estimate?",`<div class="pair"><div>${chart("sensitivity","Change from replacing one input with its median")}</div>
    <div><p>Each bar shows the original estimate minus the estimate with one input replaced by its training median. Positive values raise estimated risk relative to that comparison. These differences are neither additive nor causal.</p>
    ${bullets(r.sensitivity.slice(0,3).map(i=>i.description+" · "+count(i.value)+" vs median "+count(i.median)+" ("+i.delta_pp.toFixed(2)+" pp)"))}</div></div>`,'<span data-motion="importance"></span>')}`;
}

export function detail(r,orders,similar){
  const c=r.profile;
  return `<a href="#risk" class="text-link">← Customer Risk</a>
    ${box(esc(c.customer_name)+" · "+r.customer_id,facts([["Registered",date(c.registration_date)],["First purchase",date(c.first_purchase_date)],["Last purchase",date(c.last_purchase_date)],["Orders placed",c.total_orders],["Avg. order",currency(c.average_order_value)],["R · Recency",r.recency==null?"—":r.recency+" days"],["F · Purchases",r.frequency],["M · Spend",currency(r.monetary)],["RFM code",c.rfm_scores?.rfm_code||"—"],["Segment",esc(short(c.segment))]])+
    '<p class="unit">RFM describes the full customer history. The network uses recent activity over 180 days, including recency and order frequency, plus account tenure. The segment guides outreach.</p>',
    `<a class="text-link" href="/customer-segmentation#customer/${c.customer_id}">View RFM profile →</a>`)}
    ${prediction(r)}
    ${box("Monthly purchase activity",chart("months","Monthly qualifying purchases"),'<select id="measure" aria-label="Monthly measure"><option value="frequency">Purchase count</option><option value="monetary">Net spending (₹)</option><option value="avg">Average order (₹)</option></select>')}
    ${box("Purchase timeline",orders.length?`<ol class="timeline">${orders.map(o=>`<li><strong>${date(o.order_date)} · ${currency(o.amount)}</strong><p>${esc(o.products.join(", "))}</p><small>${esc([...o.statuses].join(", "))} ${o.gap==null?"":" · "+o.gap+" days since previous purchase"}</small></li>`).join("")}</ol>`:"No orders on record.")}
    ${similar?box("Related products",`<p>Based on the latest purchase of ${esc(similar.selected_product.product_name)}</p><div class="three jump">${similar.recommendations.map(item=>`<a class="suggestion" href="/?similar=${item.product_id}"><img src="${esc(item.image_url)}" alt=""><span>${esc(item.product_name)}<small>${currency(item.price)} · ${item.similarity_percentage}% similar</small></span></a>`).join("")}</div>`,`<a class="text-link" href="/?similar=${r.product_id}">Similar Products Finder →</a>`):""}`;
}
