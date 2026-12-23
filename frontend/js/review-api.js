import {request} from "./api.js";
export const get=(path="",params={})=>request("/reviews"+path,params);
export const post=(path,data)=>request("/reviews/"+path,{},{
  method:"POST",headers:{"Content-Type":"application/json"},body:JSON.stringify(data)
});
export const upload=(file,params)=>request("/reviews/upload",params,{
  method:"POST",headers:{"Content-Type":"text/csv"},body:file
});

export const examples=[
  ["Positive","Absolutely love this phone. The camera quality is fantastic, and the battery lasts all day.","Positive"],
  ["Negative","The product stopped working within three days. Very disappointed with the quality.","Negative"],
  ["Neutral","The product is average. It works as expected, but there is nothing special about it.","Neutral"],
  ["Mixed","The laptop performance is excellent, but the battery backup and speakers are disappointing.","Neutral"],
  ["Negation","I thought this product would be terrible, but it is actually not bad at all.","Positive"],
  ["Sarcasm","Fantastic service! I ordered the product two weeks ago, and it still hasn't arrived.","Negative"]
];

// Quote delimiter characters and force formula-like cell values to be treated as text.
export function download(rows,name="review-results"){
  const columns=Object.keys(rows[0]);
  const cell=value=>{
    let s=String(value??"");
    if(/^[\s\uFEFF]*[=+@\-]/.test(s))s="'"+s;
    return '"'+s.replaceAll('"','""')+'"';
  };
  const lines=[columns,...rows.map(r=>columns.map(k=>r[k]))].map(row=>row.map(cell).join(","));
  const a=document.createElement("a");
  a.href=URL.createObjectURL(new Blob(["\uFEFF"+lines.join("\r\n")],{type:"text/csv"}));
  a.download=name+".csv";a.click();setTimeout(()=>URL.revokeObjectURL(a.href),1500);
}
