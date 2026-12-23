// One place to handle HTTP errors, timeouts and query-string encoding.
/**
 * Send a same-origin API request and turn HTTP, network, and timeout failures
 * into readable errors that the calling view can display.
 */
export async function request(path, params = {}, options = {}) {
  const url = new URL(path, location.origin);
  for (const [key, value] of Object.entries(params)) {
    if (value != null && value !== "") url.searchParams.set(key, value);
  }

  const controller = new AbortController();
  const timeout = setTimeout(() => controller.abort(), options.method === "POST" || path.startsWith("/forecast") || path.startsWith("/churn/") || path.startsWith("/reviews") || path.endsWith("/review-summary") ? 60000 : 15000);
  try {
    const response = await fetch(url, { ...options, signal: controller.signal });
    if (response.status === 401 && document.body.classList.contains("analytics")) {
      location.replace("/admin/login?next=" + encodeURIComponent(location.pathname + location.search + location.hash));
      throw new Error("Your session expired. Sign in again.");
    }
    const body = await response.json();
    if (!response.ok) {
      const detail = Array.isArray(body.detail) ? body.detail[0]?.msg : body.detail;
      throw new Error(detail || "The catalog is unavailable. Please try again.");
    }
    return body;
  } catch (error) {
    if (error.name === "AbortError") throw new Error("Request timed out. Please try again.");
    if (error instanceof TypeError) throw new Error("Couldn’t connect to the local server.");
    throw error;
  } finally {
    clearTimeout(timeout);
  }
}

const get = request;
export const api = {
  health: () => get("/health"),
  stats: () => get("/stats"),
  categories: () => get("/categories"),
  brands: () => get("/brands"),
  showcase: () => get("/showcase"),
  products: filters => get("/products", filters),
  search: search => get("/products", { search, page_size: 5 }),
  product: id => get(`/products/${id}`),
  similar: (id, top_n = 5) => get(`/products/${id}/similar`, { top_n }),
  compare: (a, b) => get(`/products/${a}/compare/${b}`),
};
