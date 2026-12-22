import {get,post} from "./churn-api.js";
import {escapeHTML as esc} from "./components.js";
import {box,prediction,pct} from "./churn-views.js";
import {networkBox} from "./churn-learning.js";
import {network} from "./churn-motion.js";
import {bars} from "./churn-charts.js";
import {animateIcons} from "/assets/motion-icons/segmentation.js";
import {currency,date} from "./segmentation-views.js";

export function simulator(s){
  return box("Predict Churn",`<div class="stages"><button class="secondary" id="existing" aria-pressed="true">Existing customer</button>
    <button class="secondary" id="hypothetical" aria-pressed="false">Behaviour simulator</button></div>
    <div id="lookup" class="fields jump"><label>Find a customer<input type="search" id="find" maxlength="80" placeholder="Name or ID"></label>
    <label>Customer<select id="buyer"></select></label></div>
    <p id="history" class="jump"></p>
    <form id="simulate"><div class="fields jump">
    ${Object.entries(s.features).map(([key,label])=>`<label>${esc(label)}${key==="spending_change_percentage"?" (%)":key==="refund_ratio"?" (0–1)":""}<input name="${key}" type="number" step="${/average|percentage|ratio/.test(key)?"any":"1"}" required min="${key.includes("percentage")?-100:0}" ${key==="days_since_last_order"?'max="59"':key==="refund_ratio"?'max="1"':""}></label>`).join("")}
    <label>Total net spend (₹)<input type="number" min="0.01" step="any" id="total"></label>
    <label>Average per month (₹)<input type="number" min="0" step="any" id="monthly"></label>
    <label>Order frequency change<input readonly id="change"></label></div>
    <p class="unit jump" id="guide">Counts cover cumulative windows ending on the same date. Frequency change compares the latest and preceding 30 days.</p>
    <div class="stages"><button class="primary" data-motion="processing" id="submit">Predict Churn</button>
    <button class="secondary" type="button" id="reset">Reset</button><button type="button" class="secondary" id="example">Load Example</button>
    <button type="button" class="secondary" id="compare-scenarios" hidden>Compare Scenarios</button></div></form>
    <p id="sim-status" role="status"></p>`)+networkBox()+'<div id="forecast"></div>';
}

export function bindSimulator(s){
  const $=id=>document.getElementById(id);
  const form=$("simulate"),buyer=$("buyer"),fields=form.elements;
  const names=Object.keys(s.features);
  let custom=false,base,first,timer,token=0,searchVersion=0;
  const msg=text=>{if(form.isConnected)$("sim-status").textContent=text};
  const val=name=>Number(fields[name].value);
  function sync(key){
    const n=val("total_orders");
    if(["total","monthly"].includes(key)&&n) fields.average_order_value.value=val(key)*(key==="total"?1:6)/n;
    const sum=n*val("average_order_value");
    if(key!=="total")$("total").value=sum.toFixed(2);
    if(key!=="monthly")$("monthly").value=(sum/6).toFixed(2);
    const a=val("orders_last_30_days"),b=val("orders_last_60_days"),previous=b-a;
    $("change").value=previous>0?((a/previous-1)*100).toFixed(1)+"%":"No prior baseline";
    if(custom && ["orders_last_30_days","orders_last_60_days"].includes(key)){
      if(!a||!previous)fields.spending_change_percentage.value=!a?-100:0;
      else if(val("spending_change_percentage")===-100)fields.spending_change_percentage.value=0;
    }
  }
  function reset(){
    token++;
    first=null;
    $("forecast").replaceChildren();
    $("compare-scenarios").textContent="Compare Scenarios";
    msg("");
    const ready=Boolean(base?.customer_features);
    for(const name of names){
      fields[name].value=ready?base.customer_features[name]:"";
      fields[name].readOnly=!custom;
    }
    $("total").readOnly=$("monthly").readOnly=!custom;
    $("submit").disabled=!custom&&!ready;
    $("history").textContent=custom?"Hypothetical estimate · Changes stay in this form. Only buyers active in the past 60 days are supported.":
      base?base.customer_name+" · "+base.status+" · "+base.frequency+" purchases · "+currency(base.monetary)+" · Last purchase "+date(base.last_purchase_date):"Choose a customer.";
    sync();
    network();
  }
  async function load(id){
    const version=++token;
    $("submit").disabled=true;
    try{
      const r=id?await get("customer/"+encodeURIComponent(id)):null;
      if(version===token && form.isConnected){base=r;reset()}
    }catch(e){if(version===token)msg(e.message)}
  }
  async function search(){
    const version=++searchVersion;
    try{
      const data=await get("customers",{search:$("find").value,page_size:50});
      if(version!==searchVersion||custom||!form.isConnected)return;
      buyer.replaceChildren(...data.customers.map(r=>new Option(r.customer_name+" · "+r.customer_id,r.customer_id)));
      await load(buyer.value);
      if(!buyer.value)msg("No matching accounts.");
    }catch(e){msg(e.message)}
  }
  function switchMode(sim){
    custom=sim;
    $("existing").setAttribute("aria-pressed",!sim);
    $("hypothetical").setAttribute("aria-pressed",sim);
    $("lookup").hidden=sim;
    $("compare-scenarios").hidden=!sim;
    reset();
    if(!sim)search();
    else if(!base?.customer_features&&s.demos.length)load(s.demos[0].customer_id);
  }
  $("existing").onclick=()=>switchMode(false);
  $("hypothetical").onclick=()=>switchMode(true);
  $("reset").onclick=reset;
  $("example").onclick=()=>{switchMode(true);if(s.demos.length)load(s.demos[1].customer_id)};
  $("find").oninput=()=>{
    clearTimeout(timer);
    $("submit").disabled=true;
    timer=setTimeout(()=>{if(form.isConnected&&!custom)search()},240);
  };
  buyer.onchange=()=>load(buyer.value);
  form.oninput=e=>{
    token++;
    $("submit").disabled=false;
    sync(e.target.name||e.target.id);
    $("forecast").replaceChildren();
    msg(first==null?"Inputs changed. Predict to update.":"Baseline "+pct(first)+" saved. Predict the second scenario.");
  };
  async function run(compare){
    if(!form.reportValidity())return;
    const version=++token;
    const payload=custom?{features:Object.fromEntries(names.map(k=>[k,val(k)]))}:{customer_id:buyer.value};
    msg("Processing features…");
    $("submit").disabled=true;
    try{
      const r=await post("predict",payload);
      if(version!==token||!form.isConnected)return;
      if(compare&&first==null){
        first=r.churn_probability;
        $("compare-scenarios").textContent="Compare with baseline";
        msg("Baseline "+pct(first)+" saved. Change inputs and compare again.");
      }else msg(first==null?"Prediction ready.":`Baseline ${pct(first)} → ${pct(r.churn_probability)} · ${((r.churn_probability-first)*100).toFixed(2)} percentage points`);
      network(r.churn_probability);
      $("forecast").innerHTML=prediction(r);
      animateIcons($("forecast"));
      if(r.sensitivity.length)bars(r.sensitivity);
      $("sim-status").scrollIntoView({block:"start"});
    }catch(e){if(version===token)msg(e.message)}
    finally{if(version===token&&form.isConnected)$("submit").disabled=false}
  }
  form.onsubmit=e=>{e.preventDefault();run(false)};
  $("compare-scenarios").onclick=()=>run(true);
  search();
}
