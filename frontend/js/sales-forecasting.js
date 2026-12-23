import {request} from "./api.js";
import {escapeHTML as esc} from "./components.js";
import {count,date,chart,table,loading} from "./segmentation-views.js";
import {draw,clearCharts} from "./segmentation-charts.js";
import {animateIcons} from "/assets/motion-icons/segmentation.js";
import {initChat} from "./chat.js";
import {forecastReply} from "./forecast-chat.js";

const $=id=>document.getElementById(id);
const view=()=>location.hash.slice(1)||"forecast";
const green="#218d71",blue="#527cce";
let summary,current,revision=0,paint;
const demoIds=[1,2,3];
const units=n=>count(n)+" units";
const delta=n=>n==null?"No baseline":(n>0?"+":"")+count(n)+"%";
const heading=(label,action="")=>`<div class="box-top"><h2>${label}</h2>${action}</div>`;
const kpis=rows=>`<div class="box kpis">${rows.map(([label,value,icon])=>`<div class="kpi"><span class="metric-icon" data-motion="${icon}"></span><span class="metric-label">${label}</span><strong>${value}</strong></div>`).join("")}</div>`;
function line(id,labels,datasets){
  draw(id,"line",{labels,datasets:datasets.map(([label,data,color,dashed])=>({
    label,data,borderColor:color,backgroundColor:color,borderDash:dashed?[6,4]:[],
    borderWidth:2,pointRadius:labels.length>60?0:2,pointHoverRadius:4
  }))},{interaction:{mode:"index",intersect:false},plugins:{legend:{display:true,position:"bottom",labels:{usePointStyle:true,boxHeight:7}}},
    scales:{x:{grid:{display:false},ticks:{maxRotation:0,maxTicksLimit:innerWidth<600?4:10}},y:{beginAtZero:true}}});
}

function plot(r){
  const past=r.history.slice(-Number($("range").value));
  const values=past.map(o=>o.quantity_sold);
  const empty=past.map(()=>null);
  const predictions=r.forecast.map(o=>o.predicted_quantity);
  const labels=[...past,...r.forecast].map(o=>date(o.date).slice(0,6));
  const series=[["Observed units",values,green],["LSTM forecast",[...empty.slice(1),values.at(-1),...predictions],blue,true]];
  if(r.errors)series.push(["Held-out sales",[...empty.slice(1),values.at(-1),...r.forecast.map(o=>o.actual_quantity)],"#c77e27"]);
  line("sales",labels,series);
}

function examples(){
  const demos=summary.products.filter(p=>demoIds.includes(p.product_id));
  return `<section>${heading("Product examples",'<span class="unit">Previous vs next '+summary.horizon_days+' days</span>')}
    <div class="three">${demos.map(p=>`<button class="box sample-product" data-product="${p.product_id}">
      <img alt="" src="${esc(p.image_url)}"><span><strong>${esc(p.product_name)}</strong><small>${count(p.previous)} → ${units(p.predicted)}</small></span>
    </button>`).join("")}</div></section>`;
}

function inventory(r){
  const fields=[["stock","On hand",0,0],["reserve","Safety stock",0,0],["lead","Lead time (days)",Math.min(5,r.horizon_days),1]];
  return `<section class="box padded">${heading("Inventory simulator")}
    <p>Simulation only. Assumes no incoming stock.</p>
    <form id="inventory">${fields.map(([id,label,v,min])=>`<label>${label}<input id="${id}" type="number" required min="${min}" max="${id==="lead"?r.horizon_days:10000000}" value="${v}"></label>`).join("")}</form>
    <p id="plan" role="status"></p></section>`;
}

function calculate(r){
  if(!$("inventory").checkValidity()){
    $("plan").textContent="Use whole, nonnegative units and a lead time from 1 to "+r.horizon_days+" days.";
    return;
  }
  const stock=+$("stock").value,reserve=+$("reserve").value;
  const lead=r.forecast.slice(0,+$("lead").value).reduce((s,x)=>s+x.predicted_quantity,0);
  const order=Math.max(0,Math.ceil(r.total_predicted_quantity+reserve-stock));
  const coverage=r.average_daily_demand?count(stock/r.average_daily_demand)+" days at the mean rate":"Undefined at zero demand";
  $("plan").textContent=`Reorder point · ${Math.ceil(lead+reserve)} units including safety stock. Coverage · ${coverage}. Suggested purchase · ${order} units for this horizon.`;
}

function result(r){
  const n=r.horizon_days;
  const link=r.product_id?`<a class="text-link" href="/?similar=${r.product_id}">Find similar products →</a>`:"";
  const actual=r.errors?r.forecast.reduce((s,d)=>s+d.actual_quantity,0):null;
  const metrics=r.errors?[["Predicted units",count(r.total_predicted_quantity),"forecast"],["Observed units",count(actual),"orders"],
    ["Daily RMSE",r.errors.rmse.toFixed(2),"evaluation"],["Daily MAE",r.errors.mae.toFixed(2),"analysis"]]:
    [["Previous "+n+" days",units(r.previous_quantity),"orders"],["Next "+n+" days",units(r.total_predicted_quantity),"forecast"],
    ["Daily average",count(r.average_daily_demand),"analysis"],["Projected change",delta(r.demand_change_percentage),"behaviour"]];
  let cumulative=0;
  return kpis(metrics)+`<section class="box padded">
    ${heading(esc(r.product_name||r.category),link)}
    <div class="chart-controls"><p>${r.errors?"Backtest":"Forecast"} · ${date(r.forecast_start_date)} – ${date(r.forecast_end_date)}</p>
    <select id="range" aria-label="History range">${[30,60,90].map(n=>`<option value="${n}">Last ${n} days</option>`).join("")}</select></div>
    ${chart("sales","Daily sales history and predicted units")}
    <p class="unit">${r.errors?"The model had no access to sales after "+date(r.forecast_reference_date)+".":"The dashed line shows estimated sales. Change compares equal periods."}</p>
    </section>`+(view()==="inventory"?inventory(r):view()==="forecast"?examples():"")+
    `<section class="box">${heading("Daily forecast",`<span class="unit">${units(r.total_predicted_quantity)} total</span>`)}
     ${table(["Date","Day","Forecast units","Cumulative units",...(r.errors?["Actual units","Actual − forecast"]:[])],
      r.forecast.map(d=>[date(d.date),new Date(d.date+"T00:00:00").toLocaleDateString("en-GB",{weekday:"short"}),
      count(d.predicted_quantity),count(cumulative+=d.predicted_quantity),...(r.errors?[d.actual_quantity,count(d.actual_quantity-d.predicted_quantity)]:[])]),"Daily demand")}</section>`;
}

function performance(m){
  const h=$("horizon").value;
  const comparison=level=>`<section class="box">${heading(level==="product"?"Product forecasts":"Category forecasts")}
    ${table(["Method","MAE","RMSE","MAPE","WAPE","Bias","Zeros excluded from MAPE"],Object.entries(m.test[level][h]).map(([name,x])=>
    [name,x.mae.toFixed(2),x.rmse.toFixed(2),x.mape==null?"—":x.mape.toFixed(2)+"%",x.wape==null?"—":x.wape.toFixed(2)+"%",x.bias.toFixed(2),x.excluded+" / "+x.observations]),level+" results")}</section>`;
  return `<section class="box padded">${heading("LSTM · "+h+"-day evaluation")}
    <p>Five forecasts on synthetic sales from ${date(m.testing.first_target)} through ${date(m.testing.last_target)}. Each uses the first ${h} days of a separate 30-day block.</p>
    <p>${count(m.training.sequences)} training sequences · ${m.features.length} features · ${m.lookback} steps · Best epoch ${m.best_epoch} of ${m.history.loss.length}.</p>
    <details class="more-info"><summary>How to read the metrics</summary>
      <p>MAE is the average absolute daily error in units. RMSE gives more weight to large errors. MAPE averages absolute percentage errors, skipping zero sales. WAPE divides total absolute error by total sales. Positive bias means overestimation.</p></details></section>
    ${comparison("product")}${comparison("category")}
    <section class="box padded">${heading("Mean squared error by epoch")}${chart("loss","Training and validation loss")}
    <p class="unit">Loss uses scaled quantities. Evaluation tables use original units.</p></section>`;
}

function options(){
  const product=$("kind").value==="product_id";
  $("item-label").textContent=product?"Product":"Category";
  const items=product?summary.products.map(p=>new Option(p.product_id+" · "+p.product_name,p.product_id)):summary.categories.map(c=>new Option(c,c));
  $("item").replaceChildren(...items);
}

async function render(){
  const id=++revision;
  clearCharts();paint=null;current=null;
  $("dash-alert").hidden=true;
  $("export").disabled=$("generate").disabled=true;
  $("workspace").innerHTML=loading("Calculating demand…");
  const h=Number($("horizon").value),model=view()==="model",test=view()==="backtest";
  document.querySelectorAll(".subnav a").forEach(a=>a.hash==="#"+view()?a.setAttribute("aria-current","page"):a.removeAttribute("aria-current"));
  $("item").parentElement.hidden=$("kind").parentElement.hidden=model;
  $("origin-label").hidden=!test;
  $("generate").textContent=model?"View metrics":test?"Run backtest":"Generate forecast";
  try{
    if(summary?.horizon_days!==h){
      const next=await request("/forecast/summary",{horizon_days:h});
      if(id!==revision)return;
      if(!summary){
        summary=next;
        options();
        $("origin").replaceChildren(...[...summary.backtest_dates].reverse().map(d=>new Option(date(d),d)));
        const params=new URLSearchParams(location.search);
        const pid=params.get("product_id");
        if(summary.categories.includes(params.get("category"))){
          $("kind").value="category";options();$("item").value=params.get("category");
        }
        if(pid&&summary.products.some(p=>String(p.product_id)===pid))$("item").value=pid;
      }
      summary=next;
    }
    $("reference").textContent="LSTM ready · Sales through "+date(summary.reference_date)+" · "+summary.products.length+" products · "+summary.categories.length+" categories";
    if(model){
      const m=await request("/forecast/model-metrics");
      if(id!==revision)return;
      $("workspace").innerHTML=performance(m);
      paint=()=>line("loss",m.history.loss.map((_,i)=>i+1),[["Training",m.history.loss,green],["Validation",m.history.val_loss,blue]]);
    }else{
      const payload={horizon_days:h,[$("kind").value]:$("kind").value==="category"?$("item").value:Number($("item").value)};
      const r=test?await request("/forecast/backtest",{...payload,reference_date:$("origin").value}):
        await request("/forecast",{},{method:"POST",headers:{"Content-Type":"application/json"},body:JSON.stringify(payload)});
      if(id!==revision)return;
      current=r;
      $("workspace").innerHTML=result(r);
      $("export").disabled=false;
      $("range").onchange=paint=()=>plot(r);
      if($("inventory")){
        $("inventory").oninput=()=>calculate(r);
        $("inventory").onsubmit=e=>e.preventDefault();
        calculate(r);
      }
    }
    paint();animateIcons($("workspace"));
  }catch(e){
    if(id!==revision)return;
    $("workspace").innerHTML=`<p role="alert">${esc(e.message)} <button class="text-link" id="retry">Retry</button></p>`;
    $("retry").onclick=render;
    $("reference").textContent="Forecast unavailable";
  }finally{if(id===revision)$("generate").disabled=false}
}

$("selection").onsubmit=e=>{e.preventDefault();render()};
$("selection").onchange=e=>{if(e.target===$("kind")&&summary)options();render()};
$("workspace").onclick=e=>{
  const button=e.target.closest("[data-product]");
  if(button)selectProduct(button.dataset.product);
};
function selectProduct(id){
  $("kind").value="product_id";options();$("item").value=id;
  if(view()!=="forecast")location.hash="forecast";else render();
  window.scrollTo(0,0);
}
$("export").onclick=()=>{
  if(!current)return;
  const rows=current.forecast.map(d=>[d.date,d.predicted_quantity,d.actual_quantity??""].join(","));
  const a=document.createElement("a");
  a.href=URL.createObjectURL(new Blob([["date,predicted_quantity,actual_quantity",...rows].join("\r\n")],{type:"text/csv"}));
  a.download="forecast-"+(current.product_id||current.category)+"-"+current.forecast_reference_date+".csv";
  a.click();setTimeout(()=>URL.revokeObjectURL(a.href),1000);
};
function menus(target){
  for(const [button,area] of [["menu","nav"],["search-toggle","nav-search"]]){
    $(area).classList.toggle("open",area===target);
    $(button).setAttribute("aria-expanded",area===target);
  }
}
$("menu").onclick=()=>menus($("nav").classList.contains("open")?null:"nav");
const search=$("nav-search").querySelector("input");
function focusSearch(){menus("nav-search");search.focus()}
$("search-toggle").onclick=()=>$("nav-search").classList.contains("open")?menus():focusSearch();
document.addEventListener("keydown",e=>{
  if(e.key==="Escape")menus();
  if((e.ctrlKey||e.metaKey)&&e.key.toLowerCase()==="k"){e.preventDefault();focusSearch()}
});
document.addEventListener("click",e=>{if(!e.target.closest(".utilities"))menus()});
$("nav-search").onsubmit=e=>{
  e.preventDefault();menus();
  const term=search.value.trim().toLowerCase();
  const match=summary?.products.find(p=>String(p.product_id)===term||p.product_name.toLowerCase().includes(term));
  if(match)selectProduct(match.product_id);
  else{$("dash-alert").textContent="No matching product. Try another name or ID.";$("dash-alert").hidden=false}
};
function theme(dark){
  const value=dark?"dark":"light";
  document.documentElement.dataset.theme=value;
  $("theme").dataset.motion=dark?"sun":"moon";
  $("theme").setAttribute("aria-pressed",dark);
  try{localStorage.setItem("theme",value)}catch{}
  animateIcons(document);paint?.();
}
$("theme").onclick=()=>theme(document.documentElement.dataset.theme!=="dark");
theme(document.documentElement.dataset.theme==="dark");
initChat({forecasting:true,compare:()=>location.href="/?compare=open",customerReply:async text=>{
  const reply=await forecastReply(text.toLowerCase());
  if(reply)return reply;
  if(/customer|segment|churn|cust\d|rfm/i.test(text))return '<a href="/customer-segmentation">Open customer analytics</a>';
  return null;
}});
const days=new URLSearchParams(location.search).get("horizon");
if(["7","14","30"].includes(days))$("horizon").value=days;
window.addEventListener("hashchange",render);
render();
