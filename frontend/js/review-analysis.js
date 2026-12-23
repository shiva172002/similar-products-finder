import {escapeHTML as esc} from "./components.js";
import {get,post,upload,examples,download} from "./review-api.js";
import {stars,network} from "./review-motion.js";
import {labels,pct,chips,box,plot,grid,badge,kpis,productLink,details,series,distributions,result,pipeline,performance,trainingCharts} from "./review-views.js";
import {count,loading,failure} from "./segmentation-views.js";
import {clearCharts} from "./segmentation-charts.js";
import {animateIcons} from "/assets/motion-icons/segmentation.js";
import {initChat} from "./chat.js";
import {customerReply} from "./segmentation-chat.js";

const $=id=>document.getElementById(id), workspace=$("workspace");
const view=()=>location.hash.slice(1).split("/")[0]||"overview";
const linkID=()=>location.hash.split("/")[1];
let initial,filters={},page=1,revision=0,lastText="",timer,batchRows=[],file,paint,run=0;
const option=(v,text=v)=>`<option value="${esc(v)}">${esc(text)}</option>`;
const products=()=>initial.products.map(p=>option(p.product_id,p.name)).join("");
const buttons=`<button class="primary">Apply</button><button type="button" id="reset" class="secondary">Clear filters</button>`;
const list=(obj)=>Object.entries(obj).map(([k,v])=>esc(k)+" ("+v+")").join(", ")||"—";
const empty=`<div class="empty"><span data-motion="reviews"></span>No matching reviews. Clear the filters or change dates.</div>`;
function filterForm(full){
  const choice=(label,key,items)=>`<label>${label}<select name="${key}"><option value="">All</option>${items.map(v=>option(v)).join("")}</select></label>`;
  const ratings=[1,2,3,4,5];
  return `<form class="box padded review-fields" id="filters">
    <label>Product<select name="product_id"><option value="">All products</option>${products()}</select></label>
    ${full?`<label>Review or product<input name="search" maxlength="160" type="search"></label>
      <label>Customer ID<input name="customer_id" maxlength="20"></label>
      ${choice("Category","category",initial.categories.map(x=>x.name))}${choice("Brand","brand",initial.brands.map(x=>x.name))}
      ${choice("Sentiment","sentiment",labels)}${choice("Actual stars","actual_rating",ratings)}${choice("Predicted stars","predicted_rating",ratings)}
      <label>Min confidence %<input name="minimum" type="number" min="0" max="100"></label>
      <label>Sort<select name="sort">${["newest","oldest","highest","lowest"].map(v=>option(v)).join("")}</select></label>`:
      '<label>Period<select id="period"><option value="">Monthly / custom</option><option value="7">Last 7 days</option><option value="30">Last 30 days</option><option value="90">Last 90 days</option></select></label>'}
    <label>From<input type="date" name="start"></label><label>Through<input type="date" name="end"></label>${buttons}</form>`;
}
function apply(next){
  filters=next;page=1;
  if(view()!=="explore")location.hash="explore";else render();
}
function bindFilters(){
  const f=$("filters");
  for(const [k,v] of Object.entries(filters))if(f.elements[k])f.elements[k].value=v;
  if(f.elements.minimum&&filters.confidence)f.elements.minimum.value=filters.confidence*100;
  if($("period"))$("period").onchange=e=>{
    const days=Number(e.target.value),end=initial.daily.at(-1).name;
    f.elements.end.value=days?end:"";
    f.elements.start.value=days?new Date(Date.parse(end)-(days-1)*86400000).toISOString().slice(0,10):"";
  };
  f.onsubmit=e=>{
    e.preventDefault();
    filters=Object.fromEntries([...new FormData(f)].filter(([,v])=>v));
    if(filters.minimum)filters.confidence=filters.minimum/100;
    delete filters.minimum;page=1;render();
  };
  $("reset").onclick=()=>{filters={};page=1;render()};
}
function overview(d){
  const dist=d.sentiment_distribution;
  const rank=rows=>grid(["Product","Reviews","Mean stars","Positive","Negative","Concerns"],rows.map(p=>[
    `<img class="thumb" alt="" src="/assets/images/${p.product_id===2?"hero.png":p.product_id+".webp"}">${productLink(p)}`,p.count,p.average,pct(p.Positive/p.count),pct(p.Negative/p.count),list(p.complaints)]));
  return kpis([["Total reviews",count(d.total_reviews),"reviews"],...labels.map(l=>[l,count(dist[l]),l]),
    ["Actual stars",d.average_actual_rating.toFixed(2),"orders"],["Predicted stars",d.average_predicted_rating.toFixed(2),"evaluation"],
    ["Positive share",d.percentages.Positive+"%","analysis"],["Need attention",d.attention.length,"risk"]])
  +`<div class="pair">${plot("sentiment","Sentiment",'<button class="text-link" id="drill">Explore reviews →</button>')}
    ${plot("ratings","Star ratings",'<select id="actual" aria-label="Rating source"><option value="actual">Actual</option><option value="predicted">Predicted</option></select>')}
    ${plot("trend","Sentiment over time") }${plot("categories","Categories") }${plot("products","Most reviewed products") }${plot("brands","Most reviewed brands")}</div>`
  +box("Aspects in negative reviews",chips(d.complaints)+"<p>Mentions can include praise within a negative review.</p>")
  +box("Top rated · at least 10 reviews",rank(d.top))
  +box("Needs attention · at least 10 reviews and 35% negative",rank(d.attention));
}
function drawOverview(d){
  const top=rows=>[...rows].sort((a,b)=>b.count-a.count).slice(0,8);
  distributions(d,l=>apply({...filters,sentiment:l}));
  series("trend",d.daily.length<=90?d.daily:d.monthly,"line");
  series("categories",d.categories);series("brands",top(d.brands));series("products",top(d.products));
}
function reviewTable(rows){
  return grid(["Review","Customer","Product","Category","Text","Actual","Model","Sentiment","Confidence","Date","Details"],rows.map(r=>[
    r.review_id,`<a href="#customer/${r.customer_id}">${esc(r.customer_name||r.customer_id)}</a>`, productLink(r),esc(r.category),
    esc(r.review_text.slice(0,90)),r.actual_rating,r.predicted_rating,badge(r.sentiment),pct(r.confidence),r.review_date,details(r.review_id)]));
}
function pager(total,size){
  return `<div class="lineup"><button class="secondary" id="prev" ${page<=1?"disabled":""}>Previous</button>
    ${count(total)} results · Page ${page} of ${Math.max(1,Math.ceil(total/size))}
    <button class="secondary" id="next" ${page*size>=total?"disabled":""}>Next</button></div>`;
}
function analyzer(){
  workspace.innerHTML=`<div class="pair">${box("Analyze a review",`<form class="stack" id="single">
    <div class="review-fields"><label>Product<select id="selected"><option value="">Optional</option>${products()}</select></label>
    <label>Review title<input id="subject" maxlength="160" placeholder="Optional"></label></div>
    <label for="text">Review text</label><textarea required id="text" maxlength="3000" placeholder="Paste or type an English review…">${esc(lastText)}</textarea>
    <div class="lineup"><small id="counter"></small><label><input type="checkbox" id="live"> Live analysis</label></div>
    <div class="lineup"><button class="primary" data-motion="reviews">Analyze Review</button><button type="button" class="secondary" id="load">Load example</button>
    <button type="button" class="text-link" id="clear">Clear</button></div><p class="unit">Only text enters the model. Inputs are not saved. English only.</p></form>`)}
    ${box("Prediction",'<div id="prediction" aria-live="polite"><div class="empty"><span data-motion="reviews"></span>Enter a review or load an example.</div></div>')}</div><div id="explain" class="stack"></div>`;
  const text=$("text"), output=$("prediction");
  const valid=()=>text.value.trim().split(/\s+/).length>=2&&/[a-z]/i.test(text.value)&&text.value.length<=3000;
  async function submit(){
    clearTimeout(timer);
    const ticket=++run;
    if(!valid()){output.textContent="Enter at least two English words.";return}
    output.innerHTML=loading("Analyzing review…");animateIcons(output);
    try{
      const r=await post("analyze",{review_text:text.value,product_id:Number($("selected").value)||null,review_title:$("subject").value});
      if(ticket!==run||!output.isConnected)return;
      output.innerHTML=result(r);stars(output,r.predicted_rating);animateIcons(output);
      $("explain").innerHTML=pipeline(r);network(r);
    }catch(e){if(ticket===run)output.textContent=e.message}
  }
  function change(){
    ++run;clearTimeout(timer);lastText=text.value;
    $("counter").textContent=lastText.length+" / 3000 · "+(lastText.trim().split(/\s+/).filter(Boolean).length)+" words";
    output.textContent="Ready for analysis.";$("explain").replaceChildren();
    if($("live").checked&&valid())timer=setTimeout(submit,800);
  }
  text.oninput=change;$("live").onchange=change;$("single").onsubmit=e=>{e.preventDefault();submit()};
  $("clear").onclick=()=>{$("single").reset();text.value="";change();text.focus()};
  $("load").onclick=()=>{text.value=examples[0][1];change();submit()};
  if(view()==="nlp"&&!lastText)text.value="This phone has an amazing camera, but the battery is not good!";
  change();if(lastText)submit();
}
function batch(){
  workspace.innerHTML=`<div class="pair">${box("Paste reviews",`<div class="stack"><div class="stack" id="entries"></div>
    <div class="lineup"><button id="add" class="secondary">Add review</button><button id="erase" class="text-link">Clear all</button>
    <button id="many" class="primary">Analyze all</button></div></div>`)}
    ${box("Upload CSV",`<div class="stack"><div id="drop" class="drop stack"><label>Drop a CSV here or browse files
    <input id="file" type="file" accept=".csv"></label><p>UTF-8 · 100 rows · 512 KiB maximum</p></div>
    <button class="text-link" id="sample">Download sample CSV</button><div id="preview"></div>
    <button class="primary" id="send" disabled data-motion="upload">Analyze reviews</button></div>`)}</div><div id="batch-out" class="stack" role="status"></div>`;
  const entries=$("entries"), out=$("batch-out");
  function add(t=""){
    if(entries.childElementCount>=100)return;
    entries.insertAdjacentHTML("beforeend",`<div class="review-row"><textarea aria-label="Review" maxlength="3000">${esc(t)}</textarea><button class="text-link">Remove</button></div>`);
    const row=entries.lastElementChild;row.querySelector("button").onclick=()=>row.remove();
  }
  examples.slice(0,2).forEach(x=>add(x[1]));
  $("add").onclick=()=>add();$("erase").onclick=()=>{entries.replaceChildren();out.replaceChildren();batchRows=[];add()};
  $("sample").onclick=()=>download(examples.map(x=>({review_text:x[1]})),"sample");
  async function preview(f){
    $("send").disabled=true;
    const target=$("preview");
    try{
      if(!f||!f.name.toLowerCase().endsWith(".csv")||f.size>524288)throw Error("Select a CSV up to 512 KiB.");
      file=f;const d=await upload(f,{preview:true});
      if(!target.isConnected||f!==file)return;
      target.innerHTML=`<p>${esc(f.name)} · ${count(f.size)} bytes · ${d.count} records · CSV structure valid</p>
        <label>Review column<select id="column" class="entry">${d.columns.map(k=>option(k)).join("")}</select></label><div id="sampleRows"></div>`;
      if(d.columns.includes("review_text"))$("column").value="review_text";
      $("column").onchange=()=>$("sampleRows").innerHTML=d.rows.map(r=>"<p>"+esc(r[$("column").value].slice(0,120))+"</p>").join("");
      $("column").onchange();$("send").disabled=false;
    }catch(e){target.textContent=e.message}
  }
  $("file").onchange=e=>preview(e.target.files[0]);$("drop").ondragover=e=>e.preventDefault();
  $("drop").ondrop=e=>{e.preventDefault();preview(e.dataTransfer.files[0])};
  $("send").onclick=()=>process(()=>upload(file,{column:$("column").value}));
  $("many").onclick=()=>process(()=>post("batch-summary",{reviews:[...entries.querySelectorAll("textarea")].map(t=>({review_text:t.value}))}));
  async function process(load){
    const ticket=++run;out.innerHTML=loading();batchRows=[];clearCharts();
    try{
      const d=await load();if(!out.isConnected||ticket!==run)return;
      batchRows=d.reviews;
      out.innerHTML=box("Batch summary",`<p>${batchRows.length+d.errors.length} submitted · ${batchRows.length} analyzed · ${d.errors.length} invalid · ${d.average_predicted_rating.toFixed(2)} stars · ${pct(d.average_confidence)} confidence</p>
        ${chips(d.sentiment_distribution)}${d.errors.map(e=>`<p>Row ${e.row} · ${esc(e.error)}</p>`).join("")}
        <p>Positive themes</p>${chips(d.keywords.Positive.phrases)}<p>Negative themes</p>${chips(d.keywords.Negative.phrases)}
        <p>Aspects</p>${chips(d.aspects)}<p>${esc(d.insights.join(" "))}</p>`)
        +`<div class="pair">${plot("sentiment","Sentiment") }${plot("ratings","Predicted stars")}</div>`
        +box("Individual predictions",grid(["ID","Review","Sentiment","Confidence","Stars","Actual","Keywords","Details"],batchRows.map((r,i)=>[
          esc(r.review_id),esc(r.review_text),badge(r.sentiment),pct(r.confidence),r.predicted_rating,r.actual_rating??"—",esc(r.keywords.join(", ")),`<button data-row="${i}" class="text-link">View details</button>`])),
          '<button class="secondary" id="batch-export">Export results</button>');
      $("batch-export").onclick=exportRows;distributions(d);animateIcons(out);
    }catch(e){out.textContent=e.message}
  }
}

function demo(){
  workspace.innerHTML=`<div class="lineup"><p>Choose a review to inspect it. Mixed and sarcastic language may confuse the model.</p><button class="primary" id="all">Analyze All Examples</button></div>
    <div class="three">${examples.map(([title,text],i)=>`<button class="box padded sample-card" data-example="${i}"><strong>${title}</strong>${esc(text)}</button>`).join("")}</div><div id="demoResult"></div>`;
  $("all").onclick=async()=>{
    const node=$("demoResult");node.innerHTML=loading();
    try{
      const d=await post("batch-summary",{reviews:examples.map(x=>({review_text:x[1]}))});
      node.innerHTML=box("Demo only · mixed mapped to neutral for comparison",grid(["Review","Expected","Model","Confidence","Stars","Result"],d.reviews.map((r,i)=>[
        esc(r.review_text),examples[i][2],badge(r.sentiment),pct(r.confidence),r.predicted_rating,(r.sentiment===examples[i][2]?"Match":"Mismatch")+((r.predicted_rating<3?"Negative":r.predicted_rating===3?"Neutral":"Positive")!==r.sentiment?" · stars disagree":"")])));
      animateIcons(node);
    }catch(e){node.textContent=e.message}
  };
}
async function render(){
  const ticket=++revision;
  run++;clearTimeout(timer);clearCharts();paint=null;
  const tab=view();workspace.innerHTML=loading("Loading review intelligence…");animateIcons(workspace);
  $("export").hidden=!["overview","explore","batch"].includes(tab);
  document.querySelectorAll(".subnav a").forEach(a=>a.hash==="#"+tab?a.setAttribute("aria-current","page"):a.removeAttribute("aria-current"));
  try{
    if(!initial)initial=await get("/summary");
    if(ticket!==revision)return;
    $("status").textContent="Model v"+initial.model_version+" ready · Analyzed "+new Date(initial.last_analysis).toLocaleString("en-GB");
    if(tab==="analyze"||tab==="nlp")analyzer();
    else if(tab==="batch")batch();
    else if(tab==="demo")demo();
    else if(tab==="model"){
      const m=await get("/model-metrics");if(ticket!==revision)return;
      workspace.innerHTML=performance(m);paint=()=>trainingCharts(m);
    }else if(tab==="learn"){
      workspace.innerHTML=pipeline()+box("How the model learns",`<div class="stack"><p>Each review comes from a synthetic completed order. Ratings 1–2 map to negative, 3 to neutral and 4–5 to positive. Ratings and customer details never enter the text encoder.</p>
      <p>Sentence frames are separated before training. TextVectorization learns a vocabulary from training words and word pairs. Embeddings are learned with Adam by minimizing two sparse cross-entropy losses.</p>
      <p>Validation loss selects a checkpoint. The held-out test uses different sentence frames with shared vocabulary. Confidence measures one prediction, accuracy measures a set of labelled examples.</p>
      <a class="text-link" href="#nlp">Trace a real prediction →</a></div>`);paint=()=>network();
    }else if(tab==="product"){
      const id=Number(linkID())||1, d=await get("/product/"+id);if(ticket!==revision)return;
      const p=d.products[0];
      workspace.innerHTML=box(p.name,`<div class="review-fields"><label>Product<select id="choose">${products()}</select></label>
        <a class="secondary" href="/?similar=${id}">Similar products</a><button id="better" class="primary">Find Better-Rated Alternatives</button></div><div id="alternatives"></div>`)
        +kpis([["Reviews",p.count,"reviews"],["Mean stars",p.average,"orders"],["Positive",pct(p.Positive/p.count),"Positive"],["Negative",pct(p.Negative/p.count),"Negative"]])
        +`<div class="pair">${plot("trend","Review trend") }${plot("ratings","Star ratings",'<select id="actual" aria-label="Rating source"><option value="actual">Actual</option><option value="predicted">Predicted</option></select>')}</div>`
        +box("Customer feedback",`<p>Positive phrases</p>${chips(d.keywords.Positive.phrases)}<p>Negative phrases</p>${chips(d.keywords.Negative.phrases)}
          <p>Aspects mentioned</p>${chips(d.aspects)}<p>${esc(d.insight)}</p>`)
        +box("Recent reviews",reviewTable(d.recent),'<button class="text-link" id="drill">All reviews →</button>');
      $("choose").value=id;$("choose").onchange=e=>location.hash="product/"+e.target.value;
      $("drill").onclick=()=>apply({product_id:id});
      $("better").onclick=async()=>{
        const el=$("alternatives");
        try{
          const rows=await (await import("./api.js")).request("/products/"+id+"/review-alternatives");
          el.innerHTML=rows.length?grid(["Product","Price","Stars","Positive","Negative","Concerns","Features"],rows.map(q=>[productLink(q),"₹"+count(q.price),q.average,pct(q.Positive/q.count),pct(q.Negative/q.count),list(q.complaints),`<a href="/?compare=${id},${q.product_id}">Compare</a>`])):"No higher mean among the 20 nearest products.";
        }catch(e){el.textContent=e.message}
      };
      paint=()=>{series("trend",d.monthly,"line");distributions(d)};
    }else if(tab==="customer"){
      const id=encodeURIComponent(linkID()),d=await get("/customer/"+id);if(ticket!==revision)return;
      workspace.innerHTML=box(d.reviews[0].customer_name||id,`<p>${esc(d.segment)} · ${d.total_reviews} reviews · ${d.average_actual_rating.toFixed(2)} stars · churn probability ${pct(d.churn_probability)}</p>${chips(d.sentiment_distribution)}
        <div class="lineup"><a class="text-link" href="/customer-segmentation#customer/${id}">RFM profile</a><a class="text-link" href="/churn-prediction#customer/${id}">Churn details</a></div>`)+box("Review history",reviewTable(d.reviews));
    }else if(tab==="risk"){
      const d=await get("/feedback-risk");if(ticket!==revision)return;
      workspace.innerHTML=box("Customer Feedback & Churn Risk",`<p>Independent estimates from the same synthetic customers. Association does not establish cause. Showing the latest negative review for high-risk, high-value or repeat complainants. ${d.churn_available?"":"Churn unavailable."}</p>`)
        +`<div class="pair">${plot("segments","Sentiment by segment") }${plot("risks","Sentiment by risk and eligibility")}</div>`
        +box("Segment feedback",grid(["Segment","Stars","Positive","Negative","Aspects in negative reviews"],d.segments.map(r=>[esc(r.name),r.average,pct(r.Positive/r.count),pct(r.Negative/r.count),list(r.complaints)])))
        +box("Follow-up queue",grid(["Customer","Segment","Latest negative feedback","Stars","Negative count","Churn","Risk","Action"],d.customers.slice((page-1)*15,page*15).map(r=>[
          `<a href="#customer/${r.customer_id}">${esc(r.name)} · ${r.customer_id}</a>`,esc(r.segment),esc(r.date+" · "+r.review),r.rating,r.negative_count,pct(r.probability),esc(r.risk),esc(r.action)]))+pager(d.customers.length,15));
      paint=()=>{series("segments",d.segments);series("risks",d.risks)};
    }else if(tab==="explore"){
      const d=await get("",{...filters,page});if(ticket!==revision)return;
      workspace.innerHTML=filterForm(true)+box("Review Explorer",reviewTable(d.reviews)+pager(d.total,15));bindFilters();
    }else{
      const d=Object.keys(filters).length?await get("/analytics",filters):initial;if(ticket!==revision)return;
      workspace.innerHTML=filterForm(false)+(d.total_reviews?overview(d):empty);bindFilters();
      if(d.total_reviews){paint=()=>drawOverview(d);$("drill").onclick=()=>apply({...filters})}
    }
    if($("prev")){$("prev").onclick=()=>{page--;render()};$("next").onclick=()=>{page++;render()}}
    animateIcons(workspace);paint?.();
  }catch(e){if(ticket===revision){workspace.innerHTML=failure(e);workspace.querySelector("button").onclick=render}}
}
$("dismiss").onclick=()=>$("inspect").close();
workspace.onclick=async e=>{
  const b=e.target.closest("button");if(!b)return;
  const {review,row,example}=b.dataset;
  if(example!=null){lastText=examples[example][1];location.hash="analyze";return}
  if(!review&&row==null)return;
  const dialog=$("inspect"),node=$("report");node.innerHTML=loading();dialog.showModal();
  try{
    const r=review?await get("/"+review):{...batchRows[row],...await post("analyze",{review_text:batchRows[row].review_text})};
    node.innerHTML=box(r.product_name||"Review analysis",(r.actual_rating?"<p>Actual rating · "+r.actual_rating+"</p>":"")+result(r));
    animateIcons(node);stars(node,r.predicted_rating);
  }catch(error){node.textContent=error.message}
};
async function exportRows(){
  const button=$("export");button.disabled=true;
  try{
    let rows=[];
    if(view()==="batch")rows=batchRows;
    else{
      const query={...filters,page_size:200};let i=1;
      while(true){
        const d=await get("",{...query,page:i++});rows.push(...d.reviews);
        if(rows.length>=d.total||!d.reviews.length)break;
      }
    }
    if(!rows.length)throw Error("No results to export.");
    download(rows.map(r=>({review_id:r.review_id,product_id:r.product_id,customer_id:r.customer_id,review_text:r.review_text,
      actual_rating:r.actual_rating,predicted_rating:r.predicted_rating,sentiment:r.sentiment,confidence:r.confidence,keywords:r.keywords?.join(", ")})));
  }catch(e){$("status").textContent=e.message}finally{button.disabled=false}
}
$("export").onclick=exportRows;
function menus(area){
  for(const [id,key] of [["menu","nav"],["search-toggle","nav-search"]]){
    $(key).classList.toggle("open",key===area);$(id).setAttribute("aria-expanded",key===area);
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
$("nav-search").onsubmit=e=>{e.preventDefault();menus();apply({search:search.value.trim()})};
function theme(value){
  document.documentElement.dataset.theme=value;$("theme").dataset.motion=value==="dark"?"sun":"moon";
  try{localStorage.setItem("theme",value)}catch{}
  animateIcons(document);paint?.();
}
$("theme").onclick=()=>theme(document.documentElement.dataset.theme==="dark"?"light":"dark");
theme(document.documentElement.dataset.theme||"light");
initChat({reviews:true,compare:()=>location.href="/?compare=open",customerReply});
window.addEventListener("hashchange",()=>{page=1;if(view()!=="explore")filters={};window.scrollTo(0,0);render()});
render();
