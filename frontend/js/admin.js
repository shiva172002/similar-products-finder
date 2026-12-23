const form = document.querySelector("#login");
const link = document.querySelector("#admin-link");

if (form) {
  form.onsubmit = async event => {
    event.preventDefault();
    const error = document.querySelector("#error");
    const button = form.querySelector("button");
    error.hidden = true;
    button.disabled = true;
    try {
      const response = await fetch("/admin/login", {
        method: "POST",
        headers: {"Content-Type": "application/json"},
        body: JSON.stringify(Object.fromEntries(new FormData(form)))
      });
      if (!response.ok) {
        form.elements.password.value = "";
        form.elements.password.focus();
        throw new Error(response.status === 401 ? "Incorrect admin ID or password." : "Sign-in failed.");
      }
      const next = new URLSearchParams(location.search).get("next");
      const target = new URL(next || "/customer-segmentation", location.origin);
      if (!target.hash) target.hash = location.hash;
      location.replace(target.origin === location.origin ? target.href : "/customer-segmentation");
    } catch (e) {
      error.textContent = e.message;
      error.hidden = false;
      button.disabled = false;
    }
  };
} else {
  async function syncSession() {
    try {
      const response = await fetch("/admin/session", {cache:"no-store"});
      const {authenticated} = await response.json();
      if (link) {
        document.documentElement.toggleAttribute("data-admin", authenticated);
        link.textContent = authenticated ? "Admin dashboard" : "Admin login";
      } else if (!authenticated) {
        location.replace("/admin/login?next=" + encodeURIComponent(location.pathname + location.search + location.hash));
      }
    } catch {
      if (link) document.documentElement.removeAttribute("data-admin");
    }
  }
  if (link) syncSession();
  window.addEventListener("pageshow", e => { if (e.persisted) syncSession(); });
  document.addEventListener("visibilitychange", () => { if (!document.hidden) syncSession(); });
  if (!link) setInterval(syncSession, 60000);
}
