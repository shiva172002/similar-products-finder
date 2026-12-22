import { request } from "./api.js";

export const get = (path, params) => request("/churn/" + path, params);
export const post = (path, data) => request("/churn/" + path, {}, {
  method:"POST", headers:{"Content-Type":"application/json","X-Requested-With":"XMLHttpRequest"},
  body: JSON.stringify(data)
});

export async function timeline(id) {
  const rows = [];
  for (let page=1;;page++) {
    const data = await request("/customers/"+encodeURIComponent(id)+"/transactions",{page,page_size:200});
    rows.push(...data.transactions);
    if (page>=data.pages) break;
  }
  const orders = new Map();
  let last;
  for (const row of rows.reverse()) {
    const order = orders.get(row.order_id) || {...row, products:[], statuses:new Set(), amount:0, gap:null};
    order.products.push(row.product_name);
    order.statuses.add(row.order_status);
    order.amount+=row.net_amount;
    if(row.qualifying && last!==row.order_id){
      if(last) order.gap=(Date.parse(row.order_date)-Date.parse(orders.get(last).order_date))/86400000;
      last=row.order_id;
    }
    orders.set(row.order_id,order);
  }
  return [...orders.values()].reverse();
}

export async function exportRows(filters) {
  const keys=["customer_id","customer_name","customer_segment","last_purchase_date","recency","frequency","monetary","average_order_value","status","churn_probability","risk_category","prediction_horizon_days","model_version"];
  const csv=[keys];
  for(let page=1;;page++){
    const data=await get("customers",{...filters,page,page_size:200});
    csv.push(...data.customers.map(c=>keys.map(key=>c[key])));
    if(page*200>=data.total) break;
  }
  const quote = v => '"'+String(v??"").replace(/^([\s]*[=+@-])/,"'$1").replaceAll('"','""')+'"';
  const a=document.createElement("a");
  a.href=URL.createObjectURL(new Blob(["\ufeff",csv.map(row=>row.map(quote).join(",")).join("\r\n")],{type:"text/csv;charset=utf-8"}));
  a.download="customer-churn.csv";
  a.click();
  setTimeout(()=>URL.revokeObjectURL(a.href),1000);
  return csv.length-1;
}
