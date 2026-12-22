import {draw,axis} from "./segmentation-charts.js";
import {currency,short} from "./segmentation-views.js";

const green="#239673", blue="#5884cc";
export const colors=[green,"#d4a233","#e37336","#cf5156"];
const legend={legend:{display:true,position:"bottom",labels:{usePointStyle:true,boxHeight:7}}};
const xAxis={grid:{display:false},ticks:{maxRotation:0,maxTicksLimit:6}};
const percentAxis=()=>({...axis("Probability (%)"),suggestedMax:35});
const series=(label,data,color)=>({label,data,borderColor:color,backgroundColor:color,borderWidth:2,pointRadius:2});
const click=fn=>(event,hits)=>{if(hits.length)fn(hits[0])};

export function overview(data,explore) {
  const bands=Object.keys(data.risk_distribution);
  draw("bands","doughnut",{labels:bands,datasets:[{data:Object.values(data.risk_distribution),backgroundColor:colors,borderWidth:0,spacing:3}]},
    {cutout:"77%",onClick:click(h=>explore({risk:bands[h.index]}))});
  const groups=data.segments.filter(g=>g.eligible).sort((a,b)=>b.average-a.average);
  draw("segments","bar",{labels:groups.map(g=>short(g.name)),datasets:[{label:"Mean risk (%)",data:groups.map(g=>+(g.average*100).toFixed(2)),backgroundColor:green,borderRadius:4,maxBarThickness:25}]},
    {indexAxis:"y",scales:{x:percentAxis(),y:xAxis},onClick:click(h=>explore({segment:groups[h.index].id,status:"Eligible"}))});
  const select=document.querySelector("#dimension");
  select.onchange=()=>{
    const datasets=bands.map((band,i)=>({label:band,backgroundColor:colors[i]+"b0",pointRadius:4,
      data:data.points.filter(r=>r.risk_category===band).map(r=>({x:r[select.value],y:r.churn_percentage,r}))}));
    draw("relations","scatter",{datasets},{scales:{x:axis(select.selectedOptions[0].text),y:percentAxis()},
      onClick:click(h=>location.hash="customer/"+datasets[h.datasetIndex].data[h.index].r.customer_id),
      plugins:{...legend,tooltip:{callbacks:{label:({raw:{r}})=>[r.customer_name+" · "+r.customer_id,r.customer_segment,
        currency(r.monetary)+" · "+r.frequency+" orders · "+r.recency+" days",r.churn_percentage+"% · "+r.risk_category]}}}});
  };
  select.onchange();
  draw("trend","line",{datasets:[series("Observed churn (%)",data.trends.map(t=>({x:Date.parse(t.date),y:+(100*t.rate).toFixed(2)})),blue)]},
    {scales:{x:{type:"linear",ticks:{maxTicksLimit:5,callback:v=>new Date(v).toISOString().slice(0,7)}},y:axis("Observed (%)")},
    plugins:{tooltip:{callbacks:{title:items=>new Date(items[0].raw.x).toISOString().slice(0,10)}}}});
}

export function behaviour(rows){
  const select=document.querySelector("#measure");
  select.onchange=()=>{
    const key=select.value;
    draw("months","bar",{labels:rows.map(r=>r.month),datasets:[{backgroundColor:green,label:select.selectedOptions[0].text,
      data:rows.map(r=>key==="avg"?(r.frequency?+(r.monetary/r.frequency).toFixed(2):null):r[key])}]},{scales:{x:xAxis,y:axis()}});
  };
  select.onchange();
}

export function bars(items,global=false){
  draw(global?"importance":"sensitivity","bar",{labels:items.map(i=>i.feature.replaceAll("_"," ")),
    datasets:[{label:global?"AUC drop":"Difference (pp)",data:items.map(i=>global?i.importance:i.delta_pp),
    backgroundColor:items.map(i=>global?green:i.delta_pp>0?colors[2]:blue),borderRadius:3,maxBarThickness:16}]},
    {indexAxis:"y",scales:{x:{...axis(global?"Validation AUC drop":"Percentage points"),ticks:{maxTicksLimit:4}},
      y:{grid:{display:false},ticks:{autoSkip:false,font:{size:10}}}}});
}

export function performanceCharts(m){
  for(const key of ["accuracy","loss"]){
    draw(key,"line",{labels:m.history[key].map((_,i)=>i+1),datasets:[series("Train",m.history[key],green),series("Validation",m.history["val_"+key],blue)]},
      {plugins:legend,scales:{x:{...xAxis,title:{display:true,text:"Epoch"}},y:{ticks:{maxTicksLimit:6}}}});
  }
  for(const [key,x,y] of [["roc","False positive rate","True positive rate"],["pr","Recall","Precision"],["calibration","Mean estimate","Observed share"]]){
    const datasets=[{...series(y,m.curves[key],green),pointRadius:key==="calibration"?3:0,pointHitRadius:6,showLine:true}];
    if(key!=="pr") datasets.push({...series("Diagonal",[{x:0,y:0},{x:1,y:1}],"#96a4b4"),showLine:true,borderDash:[4,5],pointRadius:0});
    const unit=label=>({...axis(label),max:1,ticks:{stepSize:.25}});
    draw(key,"scatter",{datasets},{scales:{x:unit(x),y:unit(y)}});
  }
  bars(m.importance,true);
}
