// Each icon uses a 24-unit drawing grid. Animate once, replay on interaction,
// then stop requesting frames. Reduced motion draws only the final symbol.
const reduced = matchMedia("(prefers-reduced-motion: reduce)");
const tau = Math.PI * 2;

/** Draw one icon at animation progress `time` (from 0 to 1). */
function draw(canvas, name, time) {
  const ctx = canvas.getContext("2d");
  ctx.setTransform(4, 0, 0, 4, 0, 0);
  ctx.clearRect(0,0,24,24);
  ctx.strokeStyle = ctx.fillStyle = getComputedStyle(canvas).color;
  ctx.lineWidth = 1.7;
  ctx.lineCap = ctx.lineJoin = "round";

  function stroke(points) {
    ctx.beginPath();
    for (let i=0; i<points.length; i+=2) ctx.lineTo(points[i],points[i+1]);
    ctx.stroke();
  }
  function dot(x,y,r,solid = false) {
    ctx.beginPath();
    ctx.arc(x,y,r,0,tau);
    if (solid) ctx.fill();
    else ctx.stroke();
  }
  function person(x,y,r) {
    dot(x,y,r);
    ctx.beginPath();
    ctx.arc(x,y+r*3.5,r*2,Math.PI,tau);
    ctx.stroke();
  }
  const wave = Math.sin(time*Math.PI);
  const ease = 1 - (1-time)**3;
  ctx.save();
  ctx.translate(12,12);
  ctx.scale(.78+.22*ease,.78+.22*ease);
  ctx.rotate(name === "refresh" ? (ease-1)*tau : .06*wave);
  ctx.translate(-12,-12);
  switch (name) {
    case "reviews":
      stroke([4,2,17,2,20,5,20,21,4,21,4,2]);
      [7,11,15].forEach((y,i)=>stroke([7,y,7+(i===2?4:9)*ease,y]));
      ctx.globalAlpha=.25;ctx.fillRect(6,9,10*ease,4);ctx.globalAlpha=1;
      if(time<.9)stroke([2,3+18*time,22,3+18*time]);
      dot(17,17,2.5*ease,true);break;
    case "Positive": case "Negative": case "Neutral":
      dot(12,12,9);dot(9,10,1,true);dot(15,10,1,true);
      ctx.beginPath();ctx.moveTo(8,15);
      ctx.quadraticCurveTo(12,15+ease*(name==="Positive"?5:name==="Negative"?-5:0),16,15);
      ctx.stroke();break;
    case "tokens":
      [3,10,17].forEach((x,i)=>ctx.strokeRect(x,6+wave*i,4,12));break;
    case "upload":
      stroke([4,16,4,21,20,21,20,16]);stroke([12,15,12,4+wave,7,9+wave,12,4+wave,17,9+wave]);break;
    case "forecast":
      [6,11,8].forEach((h,i)=>stroke([3+i*4,20,3+i*4,20-h*ease]));
      stroke([3,11,7,6,11,9]);
      ctx.setLineDash([1.6,2]);
      stroke([11,9,11+10*ease,9-6*ease]);
      dot(11+10*ease,9-6*ease,1.5,true);
      break;
    case "churn":
    case "retain": {
      [[4,8],[8,13],[4,18]].forEach(([x,y])=>dot(x,y,1.65*ease,true));
      const x = name==="retain" ? 13+6*wave : 10+8*ease;
      dot(x,10,2,true);
      ctx.globalAlpha = Math.max(0,time*2-1);
      if(name==="retain") {
        ctx.beginPath();ctx.arc(13,12,8,-.3,1.85);ctx.stroke();
        stroke([14,17,10,20,14,22]);
      } else {
        dot(x,10,4.8);stroke([18,17,18,19]);dot(18,22,.95,true);
      }
      ctx.globalAlpha=1;
      break;
    }
    case "risk": person(9,8,3); stroke([19,7,19,13]);dot(19,17,1+wave,true);break;
    case "band0": case "band1": case "band2": case "band3":
      for(let i=0;i<4;i++){
        ctx.globalAlpha=i<=Number(name.at(-1))?1:.23;
        ctx.lineWidth=3;stroke([4+5*i,19,4+5*i,19-(4+i*3.5)*ease]);
      }break;
    case "network": case "processing":
      [5,12,19].forEach(y=>{
        [8,16].forEach(h=>{ctx.globalAlpha=.45;stroke([4,y,12,h,20,12]);ctx.globalAlpha=1;dot(12,h,1.85,true)});
        dot(4,y,1.8,true);
      });
      dot(4+16*time,12-4*wave,1.75,true);dot(20,12,2.3+wave,true);break;
    case "training": ctx.beginPath();ctx.arc(12,12,9,-1,4.5*ease);ctx.stroke();stroke([9,8,16,12,9,16,9,8]);break;
    case "evaluation": dot(12,12,9);stroke([7,12,11,16,17,16-8*ease]);break;
    case "importance": [16,11,6].forEach((n,i)=>stroke([4,6+i*6,4+n*ease,6+i*6]));break;
    case "behaviour": stroke([2,13,7,13,10,5+wave,14,19-wave,17,12,22,12]);break;
    case "analysis": stroke([3,4,3,20,21,20]);stroke([6,15,11,9+wave,15,12,21,5]);break;
    case "exposure": stroke([5,5,18,5,21,12,18,20,5,20,2,12,5,5]);dot(12,12,3+wave);break;
    case "download": stroke([4,15,4,20,20,20,20,15]);stroke([12,3,12,14-3*wave]);stroke([8,10-3*wave,12,14-3*wave,16,10-3*wave]);break;
    case "segments":
    case "clusters":
      // A single cloud separates into three local groups.
      [[12,5],[5,17],[19,17]].forEach(([cx,cy],g) => {
        ctx.fillStyle = ["#14956a","#4175d6","#e28a33"][g];
        for (let j=0;j<4;j++) {
          const angle = j*Math.PI/2 + .24;
          const t = Math.min(1,Math.max(0,(time - j*.055)*1.24));
          const expansion = t*t*(3-2*t);
          const x = 12+(cx-12)*expansion + Math.cos(angle)*2.7;
          const y = 12+(cy-12)*expansion + Math.sin(angle)*2.7;
          dot(x,y,1.55*Math.min(1,t*7),true);
        }
      });
      break;
    case "groups":
      person(9,8,3.2);
      dot(17,8,2.5);
      stroke([17,13,20,14,22,18]);
      break;
    case "profile":
      dot(12,12,10); person(12,9,3.2); break;
    case "high-value":
      stroke([3,6,7,10,12,4-wave,17,10,21,6,19,17,5,17,3,6]);
      stroke([6,20,18,20]); break;
    case "loyal":
      stroke([12,21,3,11,3,6,6,3,9,3,12,6,15,3,18,3,21,6,21,11,12,21]); break;
    case "new":
    case "potential-loyal":
      person(8,8,3.3);
      stroke([15,10,22,10]); stroke([18.5,6.5-wave,18.5,13.5+wave]); break;
    case "at-risk":
      stroke([12,3,22,20,2,20,12,3]); stroke([12,9-wave,12,13]); dot(12,16.5,1,true); break;
    case "inactive":
      dot(12,12,9); stroke([12,6,12,12,16,14+wave]); break;
    case "revenue":
      stroke([5,4,19,4]); stroke([5,8,19,8]);
      ctx.beginPath();ctx.moveTo(6,4);ctx.bezierCurveTo(18,3,18,14,6,14);ctx.lineTo(14,21);ctx.stroke(); break;
    case "orders":
      stroke([5,3,19,3,19,21,15,19,12,21,9,19,5,21,5,3]);
      stroke([8,8,16,8]);stroke([8,12,13,12]);break;
    case "overview":
      for (const x of [3,13]) for (const y of [3,13]) ctx.strokeRect(x,y,7.5,7.5);break;
    case "scaling":
    case "sliders":
      [5,12,19].forEach((y,i) => {
        const x = (i===1 ? 16 : 8) + wave*3;
        stroke([3,y,x-2,y]);stroke([x+2,y,21,y]);dot(x,y,2);
      });break;
    case "process":
    case "refresh":
      ctx.beginPath();ctx.arc(12,12,8.5,.2,2.7);ctx.stroke();
      ctx.beginPath();ctx.arc(12,12,8.5,3.35,5.8);ctx.stroke();
      stroke([15,8,20,8,20,3]);stroke([4,21,4,16,9,16]);break;
    case "export":
      stroke([12,3+3*wave,12,15+2*wave]);stroke([7,10+2*wave,12,15+2*wave,17,10+2*wave]);
      stroke([3,15,3,20,21,20,21,15]);break;
    case "rfm":
    case "spending":
      [5,12,19].forEach((x,i) => ctx.strokeRect(x-1.8,20,3.6,-[8,17,12][i]*ease)); break;
    case "play":
      dot(12,12,9.5);stroke([10,8,16,12,10,16,10,8]); break;
    case "menu":
      for (const y of [5,12,19]) stroke([3,y,21,y]);break;
    case "search":
      dot(10,10,7);stroke([15,15,21,21]);break;
    case "sun":
      dot(12,12,4);
      for(let i=0;i<8;i++) {
        const x = Math.cos(i*tau/8),y = Math.sin(i*tau/8);
        stroke([12+7*x,12+7*y,12+10*x,12+10*y]);
      }break;
    case "moon":
      ctx.beginPath();ctx.arc(12,12,9,.21,4.5);
      ctx.bezierCurveTo(8,11,14,16,20.8,13.8);ctx.stroke();break;
    case "chat":
      ctx.beginPath();ctx.arc(12,11,9,2.55,8.32);ctx.lineTo(3,21);ctx.closePath();ctx.stroke();
      [8,12,16].forEach(x=>dot(x,11-wave,1,true));break;
    case "close":
      stroke([6,6,18,18]);stroke([6,18,18,6]);break;
  }
  ctx.restore();
}

/** Add accessible canvas icons and replay their short animation on interaction. */
export function animateIcons(container) {
  for (const host of container.querySelectorAll("[data-motion]")) {
    let canvas = host.querySelector(":scope > .motion");
    if (canvas) {
      draw(canvas,host.dataset.motion,1);
      continue;
    }
    canvas = document.createElement("canvas");
    canvas.width = canvas.height = 96;
    canvas.className = "motion";
    canvas.setAttribute("aria-hidden","true");
    host.prepend(canvas);
    let frame;
    function play() {
      cancelAnimationFrame(frame);
      const start = performance.now();
      const name = host.dataset.motion;
      function update(now) {
        if (!host.isConnected) return;
        const duration = ["segments","clusters","churn","retain","network","processing"].includes(name) ? 1100 : 430;
        const t = reduced.matches ? 1 : Math.min(1,Math.max(0,(now-start)/duration));
        draw(canvas,name,t);
        if (t<1) frame = requestAnimationFrame(update);
      }
      update(start);
    }
    const target = host.closest("button,a,summary") || host;
    target.addEventListener("pointerenter", play);
    target.addEventListener("focus", play);
    play();
  }
}
