import {get} from "./churn-api.js";
import {escapeHTML as esc} from "./components.js";

const link=(hash,text)=>`<a href="/churn-prediction#${hash}">${esc(text)}</a>`;
const person=c=>link("customer/"+c.customer_id,c.customer_name+" · "+c.customer_id+" · "+(c.risk_category?c.churn_percentage+"% "+c.risk_category:c.status));
const links=items=>'<div class="customer-reply">'+items.join("")+'</div>';

export async function churnReply(q,id){
  if(!/churn|tensorflow|model accuracy|high risk|stop purchasing|declining purchase|retention|how many customers are at risk/.test(q))return null;
  if(id){
    const c=await get("customer/"+id);
    const reason=c.sensitivity[0];
    return links([person(c)])+esc(c.behavioural_insights.join(" "))+
      (reason?` Largest sensitivity · ${esc(reason.description)} (${reason.delta_pp.toFixed(2)} pp versus median).`:"")+
      " Suggested action · "+esc(c.retention_recommendations[0]);
  }
  if(/tensorflow|accuracy/.test(q)){
    const m=await get("model-metrics");
    return `A TensorFlow classifier processes ${m.feature_count} scaled inputs through 64, 32 and 16 ReLU units and a sigmoid output. Held-out accuracy was ${(m.accuracy*100).toFixed(2)}% at a ${(m.threshold*100).toFixed(2)}% threshold. Precision was ${(m.precision*100).toFixed(2)}%.`+links([link("model","Compare baselines")]);
  }
  const s=await get("summary");
  if(/segment|what is|explain/.test(q))return `Segmentation uses K-Means to group buyers by historical RFM. Churn prediction estimates the probability of no qualifying purchase over the next ${s.prediction_horizon_days} days among recently active buyers.`+links([link("learn","How it works")]);
  if(/retention/.test(q))return (s.priority.length?esc(s.priority[0].action)+" ":"")+"Test loyalty benefits for repeat buyers and onboarding for new buyers."+links([link("retention","Retention Insights")]);
  const filters={page_size:4,status:"Eligible"};
  if(/declining/.test(q))filters.declining=true;
  else if(/very high/.test(q))filters.risk="Very High Risk";
  else if(/high risk/.test(q)&&!q.includes("high value"))filters.risk="High Risk";
  else filters.min_probability=s.risk_thresholds[1];
  if(q.includes("high value"))filters.segment="high-value";
  const page=await get("customers",filters);
  return `${page.total} matching customers out of ${s.eligible_customers} eligible. ${filters.declining?"Orders decreased versus the preceding 30 days.":filters.risk||"High or Very High Risk"}.`+links([...page.customers.map(person),link("risk","Explore customer risk")]);
}
