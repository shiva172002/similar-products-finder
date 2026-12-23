import {get,post} from "./review-api.js";
import {escapeHTML as esc} from "./components.js";

export async function reviewReply(text,active){
  const q=text.toLowerCase();
  if(!/sentiment|review|complaint|customer feedback|tokenization|embedding|\bnlp\b|predict.*rating/.test(q)&&!(active&&q.includes("accuracy")))return null;
  const link=(fragment,title)=>`<div class="customer-reply"><a href="/review-analysis#${fragment}">${esc(title)}</a></div>`;
  if(/accuracy/.test(q)){
    const m=(await get("/model-metrics")).comparison.Embedding;
    return `Synthetic test accuracy · sentiment ${(100*m.sentiment.accuracy).toFixed(2)}%, stars ${(100*m.rating.accuracy).toFixed(2)}%. Repeated wording limits generalization.`+link("model","Test results");
  }
  if(/nlp|embedding|tokenization|explain sentiment/.test(q))return "NLP turns language into model inputs. Tokenization splits words and phrases. Embeddings represent each ID with learned numbers. This classifier estimates negative, neutral and positive probabilities."+link("nlp","Inspect tokens");
  if(/high.?risk|churn/.test(q)){
    const d=await get("/feedback-risk");
    return (d.churn_available?d.customers.filter(r=>r.high).length+" high-risk buyers with negative feedback.":"Churn unavailable.")+link("risk","Review follow-up queue");
  }
  if(/analy[sz]e|predict.*rating|positive or negative/.test(q)){
    const body=text.includes(":")?text.slice(text.indexOf(":")+1).trim():text.replace(/^.*?(?:review|rating|positive or negative)\s*[:?–-]?\s*/i,"").replace(/^positive or negative\s*[:?]?\s*/i,"");
    if(!body)return "Enter your text after “Analyze this review:”."+link("analyze","Analyze Review");
    try{
      const r=await post("analyze",{review_text:body});
      return `${r.sentiment} · ${r.confidence_percentage}% · ${r.predicted_rating}/5 stars. ${esc(r.insight)}`;
    }catch(e){return esc(e.message)}
  }
  if(/complaint/.test(q)){
    const d=await get("/summary");
    return Object.entries(d.complaints).filter(([k])=>!q.includes("battery")||k==="Battery").slice(0,5).map(([k,v])=>k+" · "+v).join(", ")+" mentions in negative reviews."+link("explore","Explore feedback");
  }
  const d=await get("/summary");
  const ids=q.match(/\b\d+\b/g)||[];
  const selected=d.products.filter(p=>ids.includes(String(p.product_id))||q.includes(p.name.toLowerCase()));
  if(selected.length&&q.includes("negative")&&!q.includes("compare")){
    const data=await get("",{product_id:selected[0].product_id,sentiment:"Negative",page_size:3});
    return data.total+" negative reviews. "+data.reviews.map(r=>esc(r.review_text)).join(" ")+link("product/"+selected[0].product_id,"View product");
  }
  if(q.includes("compare")&&selected.length<2)return "Include both product IDs, for example “Compare sentiment for products 1 and 2”.";
  const rows=selected.length?selected:q.includes("negative")?d.attention:[...d.products].filter(p=>p.count>=10).sort((a,b)=>b.Positive/b.count-a.Positive/a.count);
  return rows.slice(0,4).map(p=>link("product/"+p.product_id,`${p.name} · ${(100*p.Positive/p.count).toFixed(1)}% positive · ${(100*p.Negative/p.count).toFixed(1)}% negative`)).join("")||"No qualifying products.";
}
