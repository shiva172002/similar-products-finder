import {chart,title,table,date,count} from "./segmentation-views.js";
import {escapeHTML as esc} from "./components.js";
import {box,pct} from "./churn-views.js";

export function model(m){
  const metric=(name,v)=>`<div><small>${name}</small><strong>${v}</strong></div>`;
  const metrics=[["Accuracy","accuracy"],["Precision","precision"],["Recall","recall"],["F1","f1"],["ROC-AUC","roc_auc"],["PR-AUC (AP)","pr_auc"],["Brier","brier"],["Threshold","threshold"]];
  const cm=m.confusion_matrix;
  return box("TensorFlow neural network · v"+m.model_version,`<div class="values">${[
    ["TensorFlow",m.tensorflow_version],["Inputs",m.feature_count],["Epochs",m.epochs+" · best "+m.best_epoch],["Trained",date(m.training_date.slice(0,10))],["Horizon",m.prediction_horizon_days+" days"]].map(a=>metric(...a)).join("")}</div>
    <p>Educational model on synthetic orders. Compare precision and false positives before considering any outreach.</p>`,'<span data-motion="network"></span>')+
    `<section class="box"><div class="box-top"><h2>Chronological split</h2></div>${table(["Period","From","To","Snapshots","Customers","Churned","Retained","Observed"],[["Training",m.training],["Validation",m.validation_set],["Test",m.testing]].map(([label,s])=>[label,date(s.start),date(s.end),count(s.examples),count(s.customers),count(s.churned),count(s.retained),pct(s.rate)]),"Chronological evaluation")}</section>
    <section class="box"><div class="box-top"><h2>Test performance</h2></div>${table(["Classifier",...metrics.map(a=>a[0])],Object.entries({"TensorFlow":m,...m.baselines}).map(([label,x])=>[label,...metrics.map(([,k],i)=>i<3||i===7?pct(x[k]):x[k].toFixed(4))]),"Test metrics")}
    <p class="box-note">Threshold selected for validation F1 independently of risk bands. PR-AUC uses average precision. Lower Brier scores indicate smaller squared probability errors.</p></section>
    <div class="pair">${box("Training accuracy · cutoff 0.5",chart("accuracy","Binary accuracy"))}${box("Binary cross-entropy",chart("loss","Training and validation loss"))}</div>
    <div class="pair">${box("Confusion matrix",`<div class="matrix">${[["tn","Correctly expected a return"],["fp","Flagged, then purchased"],["fn","Expected a return, no order"],["tp","Correctly flagged inactivity"]].map(([k,label])=>`<div style="--depth:${8+30*cm[k]/Math.max(...Object.values(cm))}%"><strong>${k.toUpperCase()} · ${count(cm[k])}</strong>${label}</div>`).join("")}</div>`)}
    ${box("Probability calibration",chart("calibration","Observed outcomes versus estimates")+'<p class="unit">Below the diagonal means predicted probabilities were too high.</p>')}</div>
    <div class="pair">${box("ROC · "+m.roc_auc.toFixed(3),chart("roc","ROC curve"))}${box("Precision–recall · "+m.pr_auc.toFixed(3),chart("pr","PR curve"))}</div>
    <div class="pair">${box("Feature importance",chart("importance","Validation permutation importance")+'<p class="unit">Average ROC-AUC drop after shuffling each feature five times. Negative values indicate improvement after shuffling.</p>')}
    ${box("Validation by risk band",table(["Band","Examples","Observed churn"],Object.entries(m.validation_bands).map(([k,v])=>[k,count(v.count),pct(v.observed)]),"Validation by risk")+'<p class="unit">Empty bands have no evidence for their calibration.</p>')}</div>`;
}

export const networkBox=()=>box("Inside the network",`<canvas id="brain" role="img" aria-label="Representative nodes across seven network stages"></canvas>
  <p id="lesson" aria-live="polite"></p><p class="unit">Illustrative flow only. Counts reflect the trained architecture. Select a stage to explore it.</p>
  <div class="stages">${["Input","Dense 64","Dropout 30%","Dense 32","Dropout 20%","Dense 16","Sigmoid"].map((label,i)=>`<button class="secondary" data-layer="${i}">${label}</button>`).join("")}</div>`,'<button class="text-link" data-replay>Replay flow</button>');

export function learn(s){
  const steps=[
    ["Transaction data","Join profiles, orders and products by ID. Keep personal details outside the neural network."],
    ["Clean with Pandas","A ₹1,000 discounted total with a ₹200 refund contributes ₹800. Ignore cancellations and zero net orders."],
    ["Historical snapshots","Move a reference date through the data. Require a purchase in the last 60 days."],
    ["Engineer features","Count orders over 180 days. Two orders after eight is a 75% decline."],
    ["Label future outcomes",`If the next ${s.prediction_horizon_days} days contain no qualifying order, assign 1. Otherwise assign 0.`],
    ["Separate time periods","Wait for each outcome window to finish before the next split starts."],
    ["Scale with NumPy","Apply saved transformations and subtract the training mean, then divide by the training standard deviation."],
    ["Build a neural network","Several layers of connected neurons learn combinations of signals. This is deep learning."],
    ["Train","Binary cross-entropy penalises wrong probabilities. Adam adjusts weights after each batch of 32 examples."],
    ["Evaluate","Select a threshold using validation data. Compare against simpler classifiers on the final period."],
    ["Save","Keep the best Keras checkpoint with its training statistics and feature order."],
    ["Serve","FastAPI loads the saved bundle once and scores eligible accounts."],
    ["Estimate probability","The sigmoid maps a score of zero to 50%. Outcomes remain uncertain."],
    ["Classify risk","Low, Medium, High and Very High bands start at 0%, "+s.risk_thresholds.map(pct).join(", ")+" respectively."],
    ["Recommend retention","Combine the estimate with the segment, trends and past products. Review suggestions manually."]
  ];
  return `<div class="three">${box("Similar Products","<p>Which products are alike? Content-based recommendations rank product descriptions and attributes using cosine similarity.</p>")}
    ${box("Segmentation","<p>Which group fits a buyer today? Unsupervised K-Means clustering finds similar RFM profiles without labelled outcomes.</p>")}
    ${box("Churn Prediction","<p>Who might stop buying? Supervised classification learns from past examples with known future outcomes.</p>")}</div>
    ${networkBox()}${box("From orders to outreach",`<ol class="pipeline">${steps.map(([name,text])=>`<li><strong>${name}</strong><p>${text}</p></li>`).join("")}</ol>`)}`;
}

export function demos(s){
  const labels=["Highest risk","Low risk","High-value at risk"];
  return title("Try Demo","Live estimates from the saved model. When a band is empty, the closest available example keeps its actual risk label.")+
    `<div class="three">${s.demos.map((r,i)=>box(labels[i],`<strong>${esc(r.customer_name)} · ${r.customer_id}</strong><p>${esc(r.customer_segment)}</p><p>${pct(r.churn_probability)} · ${r.risk_category}</p>
    <p>${i===0 && !s.risk_distribution["Very High Risk"]?"No Very High Risk accounts.":i===2&&!s.high_value_at_risk?"No high-value accounts in the top two bands.":""}</p>
    <a class="text-link jump" href="#customer/${r.customer_id}">View analysis →</a>`)).join("")}</div>`+
    box("Simulate a change",'<p>Load a buyer and compare two hypothetical purchase patterns.</p><a class="text-link jump" href="#predict">Predict Churn →</a>');
}
