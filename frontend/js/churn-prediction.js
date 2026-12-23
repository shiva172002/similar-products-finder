import {api} from "./api.js";
import {get,post,exportRows,timeline} from "./churn-api.js";
import * as ui from "./churn-views.js";
import * as charts from "./churn-charts.js";
import {model,learn,demos} from "./churn-learning.js";
import {network} from "./churn-motion.js";
import {simulator,bindSimulator} from "./churn-simulator.js";
import {escapeHTML as esc} from "./components.js";
import {loading,date,count} from "./segmentation-views.js";
import {clearCharts} from "./segmentation-charts.js";
import {animateIcons} from "/assets/motion-icons/segmentation.js";
import {initChat} from "./chat.js";
import {customerReply} from "./segmentation-chat.js";

const $=selector=>document.querySelector(selector),workspace=$("#workspace"),panel=$("#panel");
const route=()=>location.hash.slice(1)||"overview";
let summary,data,filters={},page=1,version=0,listVersion=0,timer,paint;
function redraw(){animateIcons(document);paint?.()}
function explore(params){
  filters=params;page=1;
  if(route()==="risk")render();else location.hash="risk";
}
function failure(error){
  return `<p class="padded" role="alert">${esc(error.message)} <button class="text-link" data-retry>Retry</button></p>`;
}

async function list(){
  const id=++listVersion,target=$("#matches");
  target.innerHTML=loading("Loading customers…");
  try{
    const result=await get("customers",{...filters,page});
    if(id!==listVersion||!target.isConnected)return;
    $("#result-count").textContent=" · "+count(result.total);
    const pages=Math.max(1,Math.ceil(result.total/result.page_size));
    target.innerHTML=ui.rows(result.customers)+`<div class="pager padded">
      <button class="secondary" data-page="${page-1}" ${page===1?"disabled":""}>Previous</button>
      <span>${page} / ${pages}</span><button class="secondary" data-page="${page+1}" ${page>=pages?"disabled":""}>Next</button></div>`;
  }catch(e){if(id===listVersion)target.innerHTML=failure(e)}
}
function bindList(){
  const form=$("#filters");
  function apply(){
    if(!form.isConnected||!form.reportValidity())return;
    filters={};
    for(const [k,v] of new FormData(form))if(v!=="")filters[k]=k.endsWith("probability")?Number(v)/100:v;
    page=1;
    list();
  }
  form.onsubmit=e=>{e.preventDefault();clearTimeout(timer);apply()};
  form.oninput=()=>{clearTimeout(timer);timer=setTimeout(apply,260)};
  list();
}

async function render(scroll=true){
  if(!summary)return;
  const id=++version;
  paint=null;
  clearCharts();
  const [view,key]=route().split("/");
  for(const a of document.querySelectorAll(".subnav a")){
    if(a.hash==="#"+(view==="customer"?"risk":view))a.setAttribute("aria-current","page");
    else a.removeAttribute("aria-current");
  }
  if(scroll)window.scrollTo(0,0);
  workspace.innerHTML=loading();
  let html,after;
  try{
    switch(view){
      case "risk":html=ui.explorer(data.segments,filters);after=bindList;break;
      case "customer":{
        const r=await get("customer/"+encodeURIComponent(key));
        const [orders,matches]=await Promise.all([timeline(r.customer_id),r.product_id?api.similar(r.product_id,3):null]);
        html=ui.detail(r,orders,matches);
        after=()=>{paint=()=>{charts.behaviour(r.profile.monthly_history);if(r.sensitivity.length)charts.bars(r.sensitivity)}};
        break;
      }
      case "retention":html=ui.retention(summary);break;
      case "model":{
        const metrics=await get("model-metrics");
        html=model(metrics);after=()=>{paint=()=>charts.performanceCharts(metrics)};break;
      }
      case "learn":html=learn(summary);after=()=>{paint=()=>network()};break;
      case "demo":html=demos(summary);break;
      case "predict":html=simulator(summary);after=()=>bindSimulator(summary);break;
      default:html=ui.overview(summary);after=()=>{paint=()=>charts.overview(data,explore)};
    }
    if(id!==version)return;
    workspace.innerHTML=html;
    after?.();
    redraw();
  }catch(e){if(id===version)workspace.innerHTML=failure(e)}
}

async function load(refresh=false){
  $("#refresh").disabled=$("#export").disabled=true;
  $("#dash-alert").hidden=true;
  $("#refresh").classList.add("refreshing");
  try{
    const next=await (refresh?post("refresh",{}):get("summary"));
    data=await get("analytics");
    summary=next;
    $("#reference").textContent=`Model v${summary.model_version} ready · ${date(summary.reference_date)} · Next ${summary.prediction_horizon_days} days`;
    $("#trained").textContent="Updated "+new Date(summary.last_updated).toLocaleString("en-GB");
    await render(false);
  }catch(e){
    $("#dash-alert").innerHTML=failure(e);
    $("#dash-alert").hidden=false;
    if(!summary)workspace.innerHTML='<p>Predictions unavailable. <a class="text-link" href="/customer-segmentation">Open segmentation</a></p>';
  }finally{
    $("#refresh").classList.remove("refreshing");
    $("#refresh").disabled=false;
    $("#export").disabled=!summary;
  }
}

$("#refresh").onclick=()=>load(true);
$("#export").onclick=async()=>{
  $("#export").disabled=true;
  try{
    const n=await exportRows(route()==="risk"?filters:{});
    $("#notice").textContent=`Exported ${n} customers`;
  }catch(e){$("#notice").textContent=e.message}
  finally{$("#export").disabled=false;setTimeout(()=>$("#notice").textContent="",3500)}
};
function menus(target = "") {
  for (const [button, zone] of [["#menu","#nav"],["#search-toggle","#nav-search"]]) {
    $(zone).classList.toggle("open",zone === target);
    $(button).setAttribute("aria-expanded", zone === target);
  }
}
function focusSearch() {
  menus("#nav-search");
  $("#nav-search input").focus();
}
$("#menu").onclick = () => menus($("#nav").classList.contains("open") ? "" : "#nav");
$("#search-toggle").onclick = () => $("#nav-search").classList.contains("open") ? menus() : focusSearch();
$("#nav-search").onsubmit = event => {
  event.preventDefault();
  menus();
  explore({search:$("#nav-search input").value.trim()});
};
document.addEventListener("keydown",e => {
  if (panel.open) return;
  if (e.key === "Escape") menus();
  if (e.key.toLowerCase() === "k" && (e.ctrlKey || e.metaKey)) { e.preventDefault(); focusSearch(); }
});
function setTheme(dark) {
  const theme = dark ? "dark" : "light";
  document.documentElement.dataset.theme = theme;
  $("#theme").setAttribute("aria-pressed", dark);
  $("#theme").dataset.motion = dark ? "sun" : "moon";
  try { localStorage.setItem("theme", theme); } catch {}
  animateIcons(document);
  redraw();
}
$("#theme").onclick = () => setTheme(document.documentElement.dataset.theme !== "dark");


document.addEventListener("click",e=>{
  if(!e.target.closest(".utilities"))menus();
  const b=e.target.closest("button");
  if(!b)return;
  const d=b.dataset;
  if("retry" in d)load();
  if("clear" in d){$("#nav-search input").value="";explore({})}
  if(d.risk)explore({risk:d.risk});
  if(d.status)explore({status:d.status});
  if(d.segment)explore({segment:d.segment});
  if(d.inactiveDays)explore({min_recency:d.inactiveDays});
  if(d.page){page=Number(d.page);list();$("#filters").scrollIntoView()}
  if(d.valuable||d.strategy){
    const top={min_probability:summary.risk_thresholds[1]};
    explore([{...top,segment:"high-value"},{segment:"loyal",risk:"Medium Risk"},{...top,segment:"new"},
      {risk:"Low Risk"},{status:"Already Inactive"},{declining:true}][Number(d.strategy||0)]);
  }
});
window.addEventListener("hashchange",()=>render());
initChat({churn:true,compare:()=>location.href="/?compare=open",customerReply});
setTheme(document.documentElement.dataset.theme==="dark");
load();
