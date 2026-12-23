import {request} from "./api.js";
import {escapeHTML as esc,money} from "./components.js";

// Fetch independently so unavailable NLP artifacts never block a recommendation.
export async function fillFeedback(node){
  const id=node.dataset.feedback;
  const top=obj=>esc(Object.keys(obj).slice(0,3).join(", ")||"—");
  try{
    const d=await request("/products/"+id+"/review-summary");
    if(!node.isConnected)return;
    node.querySelector("summary").textContent+=" · "+d.average_actual_rating.toFixed(2)+"/5 ("+d.total_reviews+")";
    node.querySelector("section").innerHTML=`
      <p>Synthetic reviews · ${d.percentages.Positive}% positive · ${d.percentages.Neutral}% neutral · ${d.percentages.Negative}% negative</p>
      <p>${Object.entries(d.actual_distribution).map(([n,v])=>n+" stars × "+v).join(" · ")}</p>
      <p>Positive phrases · ${top(d.themes.Positive.phrases)}<br>Concerns · ${top(d.themes.Negative.phrases)}</p>
      <a class="admin-only" href="/review-analysis#product/${id}">View recent reviews →</a>
      <button class="secondary">Find Better-Rated Alternatives</button><div></div>`;
    node.querySelector("button").onclick=async()=>{
      const list=node.querySelector("div");list.textContent="Comparing review averages…";
      try{
        const rows=await request("/products/"+id+"/review-alternatives");
        list.innerHTML=rows.map(p=>`<p><a href="/?compare=${id},${p.product_id}"><strong>${esc(p.name)} · Compare →</strong></a>
          <br>${money(p.price)} · ${p.average}/5 (${p.count}) · ${Math.round(100*p.Positive/p.count)}% positive · ${Math.round(100*p.Negative/p.count)}% negative · ${top(p.complaints)}</p>`).join("")||"No higher mean among the closest 20 matches.";
      }catch{list.textContent="Comparison unavailable."}
    };
  }catch{node.textContent="Review summary unavailable."}
}
