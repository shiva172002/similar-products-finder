import {request} from "./api.js";
import {escapeHTML as esc} from "./components.js";
import {count} from "./segmentation-views.js";

export async function forecastReply(query){
  if(!/forecast|demand|lstm|rmse|mape/.test(query))return null;
  const days=Number(query.match(/(\d+)\s*days?/)?.[1]||7);
  if(![7,14,30].includes(days)) return "Choose 7, 14 or 30 days.";
  const link=(href,label)=>`<div class="customer-reply"><a href="/sales-forecasting${href}">${label}</a></div>`;
  if(/rmse|mape|accuracy|lstm/.test(query)){
    const report=await request("/forecast/model-metrics");
    const m=report.test.product[days].LSTM;
    return `The LSTM reads ${report.lookback} historical steps. For ${days}-day forecasts, product RMSE was ${m.rmse.toFixed(2)} units and MAPE was ${count(m.mape)}% on synthetic hold-out data. MAPE excludes zero sales.`+link("#model","View performance");
  }
  const data=await request("/forecast/summary",{horizon_days:days});
  const id=query.match(/product\s*(?:id\s*)?#?(\d+)/)?.[1];
  const p=/highest|top product/.test(query)?data.products.reduce((a,b)=>a.predicted>b.predicted?a:b):
    data.products.find(x=>String(x.product_id)===id||query.includes(x.product_name.toLowerCase()));
  const c=data.categories.find(x=>query.includes(x.toLowerCase()));
  if(!c&&!p)return "Which product ID or category should I forecast? Include 7, 14 or 30 days."+link("","Explore demand");
  const qty=p?p.predicted:data.products.filter(x=>x.category===c).reduce((a,b)=>a+b.predicted,0);
  return `${esc(p?.product_name||c)} · ${count(qty)} estimated units over ${days} days from synthetic sales.`+
    link("?horizon="+days+"&"+(p?"product_id="+p.product_id:"category="+encodeURIComponent(c)),"View forecast");
}
