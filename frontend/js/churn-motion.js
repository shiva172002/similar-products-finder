import {pct} from "./churn-views.js";

let observer;
export function network(probability=null) {
  observer?.disconnect();
  const canvas=document.querySelector("#brain");
  if(!canvas) return;
  const ctx=canvas.getContext("2d");
  const labels=["10 inputs","64 ReLU","30% off","32 ReLU","20% off","16 ReLU","Sigmoid"];
  const dropout="Dropout randomly masks a fraction of outputs during training to reduce overfitting. It is off for this prediction.";
  const notes=["Ten scaled features enter the input layer.","Each neuron multiplies its inputs by learned weights and adds a bias, an adjustable offset.",dropout,
    "ReLU passes positive values through and replaces negative ones with zero.",dropout,"The last hidden layer combines signals into sixteen learned values.",
    "Sigmoid maps the final score to a probability between zero and one using 1 / (1 + exp(−score))."];
  const buttons=[...document.querySelectorAll("[data-layer]")];
  let frame,stage=0;
  function draw(t){
    if(!canvas.isConnected)return;
    const width=canvas.clientWidth,height=canvas.clientHeight;
    const scale=devicePixelRatio;
    canvas.width=width*scale;canvas.height=height*scale;
    ctx.scale(scale,scale);
    const vertical=width<540;
    const points=[5,7,5,6,4,5,1].map((num,i)=>Array.from({length:num},(_,j)=>{
      const a=vertical?24+i*(height-48)/6:38+i*(width-76)/6;
      const b=(vertical?width*.38:height*.43)+(j-(num-1)/2)*(vertical?Math.min(20,width/12):24);
      return vertical?[b,a]:[a,b];
    }));
    const active=Math.min(6,Math.floor(t));
    const css=getComputedStyle(document.documentElement);
    const accent=css.getPropertyValue("--accent"),ink=css.getPropertyValue("--ink");
    ctx.lineWidth=1;
    points.forEach((layer,i)=>layer.forEach(([x,y])=>points[i+1]?.forEach(([a,b])=>{
      ctx.strokeStyle=i<active?accent:ink;ctx.globalAlpha=.13;
      ctx.beginPath();ctx.moveTo(x,y);ctx.lineTo(a,b);ctx.stroke();
      if(i===active && t>i){
        ctx.globalAlpha=.65;ctx.fillStyle=accent;ctx.beginPath();ctx.arc(x+(a-x)*(t-i),y+(b-y)*(t-i),2,0,7);ctx.fill();
      }
    })));
    points.forEach((layer,i)=>{
      layer.forEach(([x,y],j)=>{
        ctx.fillStyle=i<=active?accent:ink;
        ctx.globalAlpha=[2,4].includes(i)&&j%2?.25:i<=active?1:.4;
        ctx.beginPath();ctx.arc(x,y,i===6?9:5,0,7);ctx.fill();
      });
      ctx.globalAlpha=1;ctx.fillStyle=ink;ctx.font="12px Inter";ctx.textAlign=vertical?"right":"center";
      ctx.fillText(i===6&&active===6&&probability!=null?pct(probability):labels[i],vertical?width-4:layer[0][0],vertical?layer[0][1]+4:height-14);
      buttons[i].setAttribute("aria-pressed",i===active);
    });
    stage=active;
    document.querySelector("#lesson").textContent=notes[active];
  }
  function play(){
    cancelAnimationFrame(frame);
    const start=performance.now();
    if(matchMedia("(prefers-reduced-motion: reduce)").matches)return draw(6);
    function step(now){
      const t=Math.min(6,(now-start)/340);
      draw(t);
      if(t<6&&canvas.isConnected)frame=requestAnimationFrame(step);
    }
    frame=requestAnimationFrame(step);
  }
  buttons.forEach((button,i)=>button.onclick=()=>{cancelAnimationFrame(frame);draw(i)});
  document.querySelector("[data-replay]").onclick=play;
  observer=new ResizeObserver(()=>draw(stage));
  observer.observe(canvas);
  play();
}
