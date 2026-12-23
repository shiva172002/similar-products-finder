import {escapeHTML as esc} from "./components.js";
import {count,table,chart} from "./segmentation-views.js";
import {draw} from "./segmentation-charts.js";

export const labels=["Positive","Neutral","Negative"], colors=["#208668","#d39936","#ca534b","#447ecc","#9473b2"];
export const pct=n=>n==null?"—":(n*100).toFixed(1)+"%";
export const chips=obj=>Object.entries(obj||{}).map(([k,n])=>`<span class="pill">${esc(k)} · ${n}</span>`).join("")||"—";
export const box=(name,body,extra="")=>`<section class="box padded"><div class="box-top"><h2>${esc(name)}</h2>${extra}</div>${body}</section>`;
export const plot=(id,name,extra)=>box(name,chart(id,name),extra);
export const grid=(headers,rows)=>rows.length?`<div class="scroll">${table(headers,rows,headers.join(", "))}</div>`:'<div class="empty"><span data-motion="reviews"></span>No matching reviews.</div>';
export const badge=l=>`<span class="pill ${l}" data-motion="${l}">${l}</span>`;
export const kpis=items=>`<div class="box kpis">${items.map(([label,n,icon])=>`<div class="kpi"><span class="metric-icon" data-motion="${icon}"></span><span class="metric-label">${label}</span><strong>${n}</strong></div>`).join("")}</div>`;
export const productLink=p=>`<a href="#product/${p.product_id}">${esc(p.name||p.product_name)}</a>`;
export const details=id=>`<button class="text-link" data-review="${esc(id)}">View details</button>`;

export function series(id,rows,type="bar",keys=labels){
  const stacked=type==="bar";
  draw(id,type,{labels:rows.map(r=>r.name),datasets:keys.map((label,i)=>({
    label,data:rows.map(r=>r[label]),backgroundColor:colors[i],borderColor:colors[i],pointRadius:2
  }))},{plugins:{legend:{display:true,position:"bottom"}},scales:{x:{stacked,ticks:{maxRotation:30,maxTicksLimit:10}},y:{stacked,beginAtZero:true}}});
}
export function distributions(data,filter){
  const plotRatings=()=>draw("ratings","bar",{labels:[5,4,3,2,1].map(n=>n+" stars"),datasets:[{
    label:"Reviews",data:[5,4,3,2,1].map(n=>(document.querySelector("#actual")?.value==="actual"?data.actual_distribution:data.rating_distribution)[n]),backgroundColor:colors[0]
  }]},{indexAxis:"y"});
  plotRatings();
  const toggle=document.querySelector("#actual");
  if(toggle)toggle.onchange=plotRatings;
  draw("sentiment","doughnut",{labels:labels.map(l=>l+" "+data.percentages[l]+"%"),datasets:[{
    data:labels.map(l=>data.sentiment_distribution[l]),backgroundColor:colors,borderWidth:1
  }]},{plugins:{legend:{display:true,position:"bottom"}},onClick:(_,hits)=>{if(hits.length)filter?.(labels[hits[0].index])}});
}

function probabilities(map){
  return Object.entries(map).map(([l,p])=>`<div class="prob ${l[0].toUpperCase()+l.slice(1)}"><span>${l}</span><progress aria-label="${l}" value="${p}" max="1"></progress><b>${pct(p)}</b></div>`).join("");
}
export function result(r){
  const highlight=r.review_text.split(/([a-zA-Z]+)/).map(w=>{
    const v=r.contributions[w.toLowerCase()];
    return v?`<mark title="${v} percentage points" class="${v>0?"Positive":"Negative"}">${esc(w)}</mark>`:esc(w);
  }).join("");
  return `<div class="stack"><div class="lineup">${badge(r.sentiment)}<strong>${pct(r.confidence)} confidence</strong></div>
    ${probabilities(r.sentiment_probabilities)}
    <div class="lineup"><canvas class="stars" width="300" height="60" style="width:150px;height:30px" aria-label="${r.predicted_rating} of 5 stars"></canvas>
    <b>${r.predicted_rating}/5 · ${pct(r.rating_confidence)} confidence</b></div>
    <details><summary>Rating probabilities · expected ${r.expected_rating.toFixed(2)} stars</summary>${probabilities(r.rating_probabilities)}</details>
    ${(r.predicted_rating<3?"Negative":r.predicted_rating===3?"Neutral":"Positive")!==r.sentiment?"<p><strong>Outputs disagree.</strong> The two classifiers scored this text differently. Check the original wording.</p>":""}
    ${r.unknown_words?"<p class='unit'>Unfamiliar words · "+r.unknown_words+". English only. Confidence can be misleading for unfamiliar wording.</p>":""}
    <h3>Why this prediction?</h3><div class="review-copy">${highlight}</div>
    <p class="unit">Removing green words lowers the positive minus negative score. Red words have the opposite effect. Hover for percentage points. Effects overlap.</p>
    <div>Key terms · ${esc(r.keywords.join(", ")||"No frequent terms")}</div>
    <div>${r.aspects.map(a=>`<span class="pill ${a.sentiment}">${a.aspect} · ${a.sentiment}</span>`).join("")}
    <p class="unit">Aspects use dictionary matches and model estimates for nearby clauses.</p></div>
    <p>${esc(r.insight)}</p>
    <details><summary>Cleaned text and word effects · ${r.tokens.length} words</summary><p>${esc(r.cleaned_review)}</p>${chips(r.contributions)}</details>
    ${r.truncated?"<p>Only the first 128 word and phrase IDs were used.</p>":""}</div>`;
}
export function pipeline(r){
  return box("Inside the network",`<canvas id="network" aria-label="Illustration of the review pipeline"></canvas><div id="layers"></div>
    <p id="lesson" class="unit">Select a stage. The animation illustrates data flow, not measured activations.</p>`)
    +(r?box("Text to tensors",`<div class="stack"><p>${esc(r.review_text)}</p><p>${esc(r.cleaned_review)}</p>
    <div>${r.tokens.map(t=>`<span class="pill">${esc(t)}</span>`).join("")}</div>
    <details open><summary>Vocabulary mapping</summary>${grid(["Word","Index","Status"],r.tokens.slice(0,128).map((w,i)=>[esc(w),r.sequence[i],r.sequence[i]===1?"Unknown":"Known"]))}</details>
    <p>Words, then adjacent pairs · ${r.truncated?"Truncated":"Zero padded"} to 128 IDs</p><code>${r.sequence.join(" ")}</code>
    <h3>First six learned coordinates</h3>${grid(["Token","Embedding preview"],r.embedding_preview.map((v,i)=>[esc(r.tokens[i]),v.map(x=>x.toFixed(4)).join(" · ")]))}
    <p>Grouping stars 1–2, 3 and 4–5 gives negative, neutral and positive probabilities of ${r.rating_derived.map(pct).join(", ")}. The separate sentiment head can disagree.</p></div>`):"");
}
function matrix(m){
  const names=m.length===3?["Neg","Mid","Pos"]:["1","2","3","4","5"];
  const peak=Math.max(...m.flat());
  return `<p class="unit">Rows are actual classes. Columns are predictions.</p><div class="heat" style="grid-template-columns:repeat(${names.length+1},1fr)"><span></span>${names.map(n=>"<span>"+n+"</span>").join("")}
    ${m.map((row,i)=>`<span>${names[i]}</span>`+row.map(v=>`<span style="background:color-mix(in srgb,var(--accent) ${Math.round(36*v/peak)}%,var(--surface))">${v}</span>`).join("")).join("")}</div>`;
}
export function performance(m){
  const a=m.metadata, e=m.comparison.Embedding,s=e.sentiment,r=e.rating;
  return box("TensorFlow "+a.tensorflow+" · model v"+a.model_version,`<p>${esc(a.architecture)}</p><p>${Object.entries(a.splits).map(([k,v])=>k+" "+count(v.total)).join(" · ")} · ${count(a.vocabulary_size)} vocabulary entries · 128 IDs · ${count(a.parameters)} parameters · epoch ${a.best_epoch} of ${a.epochs} · ${a.training_date.slice(0,10)}</p>
    <p>Shared synthetic wording makes this test unusually easy. Validation accuracy was ${pct(m.validation.sentiment.accuracy)} for sentiment and ${pct(m.validation.rating.accuracy)} for ratings. Check Try Demo for harder examples.</p>`)
    +kpis([["Sentiment accuracy",pct(s.accuracy),"reviews"],["Macro F1",pct(s["macro avg"]["f1-score"]),"evaluation"],["Weighted F1",pct(s["weighted avg"]["f1-score"]),"analysis"],["Exact stars",pct(r.accuracy),"orders"],["Rating MAE",r.mae.toFixed(3),"scaling"],["Rating RMSE",r.rmse.toFixed(3),"sliders"],["Within one star",pct(r.within_one),"overview"],["Test examples",a.splits.test.total,"tokens"]])
    +`<div class="pair">${plot("accuracy","Accuracy") }${plot("loss","Cross-entropy loss") }${box("Sentiment",matrix(s.matrix))}${box("Ratings",matrix(r.matrix))}</div>`
    +box("Test comparison",grid(["Model","Sentiment","Macro precision","Macro recall","Macro F1","Exact stars","MAE","Train s","Batch ms / review"],Object.entries(m.comparison).map(([name,x])=>{
      const avg=x.sentiment["macro avg"];
      return [name,pct(x.sentiment.accuracy),pct(avg.precision),pct(avg.recall),pct(avg["f1-score"]),pct(x.rating.accuracy),x.rating.mae.toFixed(3),x.train_seconds.toFixed(4),x.ms_per_review.toFixed(5)];
    })))
    +box("Confidence and observed accuracy",grid(["Sentiment confidence","Correct","Rating confidence","Correct"],s.calibration.map((row,i)=>[...row,...r.calibration[i]].map(x=>(100*x).toFixed(3)+"%")))+"<p>Each row covers one fifth of test cases, sorted separately by confidence for each task.</p>")
    +box("Test errors",m.mistakes.length?grid(["Review","Actual","Model","Stars","Prediction","Confidence"],m.mistakes.map(([t,a,b,c,d,p])=>[esc(t),a,b,c,d,pct(p)])):"No errors on these synthetic test frames. Sarcasm and conflicting opinions can still cause errors.");
}
export function trainingCharts(m){
  for(const [id,keys] of [["accuracy",["sentiment_accuracy","val_sentiment_accuracy","rating_accuracy","val_rating_accuracy"]],["loss",["loss","val_loss","sentiment_loss","rating_loss"]]]){
    series(id,m.history.loss.map((_,i)=>({name:i+1,...Object.fromEntries(keys.map(k=>[k,m.history[k][i]]))})),"line",keys);
  }
}
