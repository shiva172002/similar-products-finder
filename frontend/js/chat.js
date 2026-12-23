import { api } from "./api.js";
import { escapeHTML, icon, money, photo } from "./components.js";

const questions = [
  "Show available categories",
  "Find similar products",
  "Show products under ₹10,000",
  "Compare two selected products",
];

function prompts(choices = questions) {
  return `<div class="chat-prompts">${choices.map(choice =>
    `<button data-chat-prompt>${escapeHTML(choice)}</button>`
  ).join("")}</div>`;
}

// Match complete names, longest first. "Men's Fashion" must not match "Women's Fashion".
function extractName(text, names) {
  const padded = ` ${text} `;
  const match = [...names].sort((a, b) => b.length - a.length)
    .find(name => padded.includes(` ${name.toLowerCase()} `));
  if (!match) return [text, undefined];
  return [padded.replace(` ${match.toLowerCase()} `, " ").trim(), match];
}

// Convert a short request to the same filters used by the product grid.
function parseQuery(text, categories, brands) {
  const filters = {};
  let words = text.toLowerCase().replaceAll("’", "'").replace(/[?!,]/g, "");
  const price = /\b(under|below|less than|up to|at most|over|above|more than|at least)\s*(?:₹|rs\.?|inr)?\s*(\d+(?:\.\d+)?)\s*(k|lakh)?\b/g;
  words = words.replace(price, (_, phrase, amount, unit) => {
    const value = Number(amount) * (unit === "k" ? 1000 : unit === "lakh" ? 100000 : 1);
    // The API bounds are inclusive, so move strict limits by one paisa.
    if (["over", "above", "more than"].includes(phrase)) filters.min_price = value + 0.01;
    else if (phrase === "at least") filters.min_price = value;
    else if (["up to", "at most"].includes(phrase)) filters.max_price = value;
    else filters.max_price = Number((value - 0.01).toFixed(2));
    return " ";
  });
  words = words.replace(/\b(find|show|please|me|list|get|similar|products?|items?|like|to|for|from|by|the|a|an|all)\b/g, " ")
    .replace(/\s+/g, " ").trim();
  const [withoutCategory, category] = extractName(words, categories);
  const [search, brand] = extractName(withoutCategory, brands);
  if (category) filters.category = category;
  if (brand) filters.brand = brand;
  if (search) filters.search = search;
  return filters;
}

function productCard(product) {
  const id = product.product_id;
  const name = escapeHTML(product.product_name);
  const score = product.similarity_percentage;
  return `<div class="chat-card">
    <button class="chat-detail" data-detail="${id}" aria-label="View details for ${name}">
      ${photo(product)}
      <span><strong>${name}</strong>${money(product.price)}
        ${score == null ? "" : `<b>${score.toFixed(2)}% similar</b>`}
      </span>
    </button>
    <button class="chat-match" data-chat-match="${id}" aria-label="Find similar products to ${name}">
      ${icon("similar")} Find similar
    </button>
  </div>`;
}

async function matches(id) {
  const { selected_product, recommendations } = await api.similar(id, 3);
  if (!recommendations.length) return "There are no other products to compare yet.";
  return `The closest matches for <strong>${escapeHTML(selected_product.product_name)}</strong>
    ${recommendations.map(productCard).join("")}
    <button class="chat-link" data-similar="${id}">See matches and reasons ${icon("right")}</button>`;
}

// Reuse the catalog vocabulary across messages, while fetching each result live.
let categories, brands;
async function reply(question, page = 1) {
  categories ??= await api.categories();
  if (/\bcategor(y|ies)\b/i.test(question)) {
    return `Choose a category to browse.${prompts(categories)}`;
  }
  brands ??= await api.brands();
  const filters = parseQuery(question, categories, brands);
  const wantSimilar = /\b(similar|like)\b/i.test(question);
  if (filters.max_price < 0 || filters.min_price > filters.max_price) {
    return "Try a positive price range with the lower limit first.";
  }
  if (!Object.keys(filters).length) {
    return `Choose a category or type a product name to get started.${prompts(categories)}`;
  }
  const { products, total, pages } = await api.products({ ...filters, page, page_size: 3 });
  if (!products.length) {
    return `No match. Try a product name or brand.${prompts()}`;
  }
  if (wantSimilar && total === 1) return matches(products[0].product_id);
  const prompt = total === 1 ? "I found one product." :
    `I found ${total} products. ${wantSimilar ? "Choose one to find similar products." : "Select one to see details."}`;
  return `${prompt}${products.map(productCard).join("")}
    ${page < pages ? `<button class="chat-link" data-chat-page="${page + 1}" data-question="${escapeHTML(question)}">More products ${icon("right")}</button>` : ""}`;
}

// Only the analytics page supplies this optional handler. The storefront
// never imports the customer API or sends it any chat text.
export function initChat({ compare, customerReply = null, forecasting = false, churn = false, reviews = false }) {
  const panel = document.querySelector("#chat");
  const toggle = document.querySelector("#chat-toggle");
  panel.innerHTML = `
    <div class="chat-head">
      <span>${icon("chat")}</span>
      <strong>${customerReply ? "Analytics assistant" : "Product assistant"}</strong>
      <button class="icon-btn" data-chat-clear aria-label="Clear chat" title="Clear chat">${icon("trash")}</button>
      <button class="icon-btn" data-chat-hide aria-label="Minimize chat" title="Minimize chat">${icon("minus")}</button>
      <button class="icon-btn" data-chat-close aria-label="Close chat" title="Close chat">${icon("close")}</button>
    </div>
    <div id="chat-log" role="log" aria-live="polite" aria-label="Chat messages" tabindex="0"></div>
    <form id="chat-form">
      <input id="chat-text" type="text" aria-label="Ask the product finder" maxlength="150"
        placeholder="Ask about products…" autocomplete="off" required>
      <button id="chat-send" class="primary" aria-label="Send message">${icon("send")}</button>
    </form>`;

  const input = panel.querySelector("#chat-text");
  if (customerReply) {
    input.placeholder = forecasting ? "Ask about sales forecasts…" : "Ask about customers…";
    input.setAttribute("aria-label", "Ask the analytics assistant");
  }
  const log = panel.querySelector("#chat-log");
  const send = panel.querySelector("#chat-send");
  let version = 0;

  function message(html, type = "bot") {
    const bubble = document.createElement("div");
    bubble.className = `chat-message chat-${type}`;
    bubble.innerHTML = html;
    log.append(bubble);
    // Keep the first result visible even when the answer spans the whole panel.
    log.scrollTop = bubble.offsetTop - 12;
    return bubble;
  }

  function reset() {
    version++;
    send.disabled = false;
    input.value = "";
    log.replaceChildren();
    if (reviews) {
      input.placeholder="Ask about reviews…";input.maxLength=3000;
      message(prompts(["Analyze this review: Good sound but poor battery", "Show battery complaints", "Review model accuracy"]));
    } else if (forecasting) {
      message(prompts(["Forecast product 1 for 14 days","Highest demand","Explain LSTM"]));
    } else if (churn) {
      message(prompts(["Show high risk customers", "Explain churn", "Model accuracy"]));
    } else if (customerReply) {
      message(prompts(["Show high-value customers", "Show at-risk customers", "Explain K-Means clustering"]));
    } else {
      message(prompts());
    }
  }

  function openChat(open) {
    panel.hidden = !open;
    toggle.setAttribute("aria-expanded", String(open));
    toggle.setAttribute("aria-label", open ? "Minimize product finder" : "Open product finder");
    if (open) input.focus({ preventScroll: true });
    else toggle.focus({ preventScroll: true });
  }

  async function ask(question, load = async () => {
    if(customerReply){
      const response=await (await import("./review-chat.js")).reviewReply(question,reviews);
      if(response)return response;
    }
    const answer = customerReply && await customerReply(question);
    return answer ?? reply(question);
  }) {
    if (send.disabled) return;
    message(escapeHTML(question), "user");
    input.focus({ preventScroll: true });
    if (/\bcompare\b/i.test(question) && !(customerReply && /sentiment|reviews/i.test(question))) {
      message("Choose two products in the comparison window to see their similarities and differences.");
      compare();
      return;
    }
    const request = ++version;
    send.disabled = true;
    const typing = message('<span role="status" aria-label="Searching"><i></i><i></i><i></i></span>', "typing");
    try {
      const html = await load();
      if (request === version) message(html);
    } catch {
      if (request === version) {
        const error = message('I couldn’t load the catalog. <button class="chat-link">Try again</button>');
        error.querySelector("button").onclick = () => ask(question, load);
      }
    } finally {
      typing.remove();
      if (request === version) send.disabled = false;
    }
  }

  toggle.addEventListener("click", () => openChat(panel.hidden));
  document.addEventListener("keydown", event => {
    if (event.key === "Escape" && !panel.hidden && !document.querySelector("dialog[open]")) {
      openChat(false);
    }
  });
  panel.querySelector("form").addEventListener("submit", event => {
    event.preventDefault();
    const question = input.value.trim();
    if (!question || send.disabled) return;
    input.value = "";
    ask(question);
  });
  panel.addEventListener("click", event => {
    const button = event.target.closest("button");
    if (!button) return;
    const data = button.dataset;
    if ("chatClear" in data) {
      reset();
      input.focus();
    } else if ("chatClose" in data || "chatHide" in data) {
      if ("chatClose" in data) input.value = "";
      openChat(false);
    } else if ("chatPrompt" in data) {
      ask(button.textContent);
    } else if (data.chatPage) {
      ask("Show more products", () => reply(data.question, Number(data.chatPage)));
    } else if (data.chatMatch) {
      ask(button.getAttribute("aria-label"), () => matches(Number(data.chatMatch)));
    } else if (customerReply && button.closest(".customer-reply")) {
      openChat(false);
    }
  });
  if (customerReply) panel.addEventListener("click", e => {
    if (e.target.closest(".customer-reply a")) openChat(false);
  });
  reset();
}
