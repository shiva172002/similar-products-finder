// Finite Canvas animations. Only token IDs and outputs come from the model.
const reduced=matchMedia("(prefers-reduced-motion: reduce)");
function play(canvas,paint,duration){
  const start=performance.now();
  function frame(now){
    if(!canvas.isConnected)return;
    const t=reduced.matches?1:Math.min(1,(now-start)/duration);
    paint(canvas.getContext("2d"),t);
    if(t<1)requestAnimationFrame(frame);
  }
  frame(start);
}
export function stars(root,n){
  const canvas=root.querySelector(".stars");
  if(!canvas)return;
  play(canvas,(ctx,t)=>{
    ctx.setTransform(2,0,0,2,0,0);ctx.clearRect(0,0,150,30);
    for(let i=0;i<5;i++){
      ctx.beginPath();
      for(let j=0;j<10;j++){
        const a=j*Math.PI/5,r=j%2?6:13;
        ctx.lineTo(i*30+15+Math.sin(a)*r,15-Math.cos(a)*r);
      }
      ctx.fillStyle=i<n*t?"#dc9926":"#a4aba970";ctx.fill();
    }
  },650);
}
export function network(r){
  const canvas=document.querySelector("#network");
  const steps=[
    ["Review", "Only the review text enters the classifier."],
    ["Clean", "Normalize case and contractions while keeping negation."],
    ["Tokens", "Split into words and adjacent pairs."],
    ["IDs · 128", "Zero pads the end. One represents an unknown token."],
    ["Embedding · 128", "Look up 128 learned coordinates per token."],
    ["Mean pool","Average the non-padding vectors."],
    ["Dense · 128 → 64","ReLU keeps positive activations. Dropout operates only during training."],
    ["Softmax · 3 + 5","Two separate distributions give sentiment and star probabilities."]
  ];
  const info=document.querySelector("#lesson"),layers=document.querySelector("#layers");
  layers.replaceChildren();
  steps.forEach(([name,body])=>{
    const b=document.createElement("button");b.className="secondary";b.textContent=name;b.title=body;
    b.onclick=b.onfocus=()=>info.textContent=body;layers.append(b);
  });
  canvas.width=canvas.clientWidth*2;canvas.height=620;
  const w=canvas.width/2;
  const labels=r?[r.review_text.slice(0,26),r.cleaned_review.slice(0,26),r.tokens.slice(0,3).join(" · "),
    r.sequence.slice(0,5).join("  "),...steps.slice(4,7).map(x=>x[0])]:steps.slice(0,7).map(x=>x[0]);
  play(canvas,(ctx,t)=>{
    ctx.setTransform(2,0,0,2,0,0);ctx.clearRect(0,0,w,310);
    ctx.textAlign="center";ctx.font="12px Inter";ctx.strokeStyle="#8da69c";
    function node(x,y,label,i){
      ctx.globalAlpha=t*8>=i?1:.24;
      ctx.fillStyle=getComputedStyle(canvas).color;ctx.fillText(label,x,y,Math.min(235,w*.86));
      ctx.fillStyle="#299776";ctx.beginPath();ctx.arc(x,y+8,3,0,Math.PI*2);ctx.fill();
    }
    labels.forEach((label,i)=>{
      const y=18+36*i;
      node(w/2,y,label,i);
      if(i<6){ctx.beginPath();ctx.moveTo(w/2,y+11);ctx.lineTo(w/2,y+22);ctx.stroke()}
    });
    [r?.sentiment||"Sentiment",r?r.predicted_rating+" stars":"Rating"].forEach((label,i)=>{
      const x=w*(.25+.5*i);
      ctx.beginPath();ctx.moveTo(w/2,245);ctx.lineTo(x,271);ctx.stroke();node(x,287,label,7);
    });
  },1450);
}
