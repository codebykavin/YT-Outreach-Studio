/**
 * Shared API client, HTML escaping, toast notifications, and modal helpers.
 */

export async function api(path, options = {}) {
  const config = { ...options };
  if (config.body && !(config.body instanceof FormData)) {
    config.headers = {
      "Content-Type": "application/json",
      ...(config.headers || {}),
    };
    config.body = JSON.stringify(config.body);
  }

  const resp = await fetch(path, config);
  if (!resp.ok) {
    let message = `Request failed (${resp.status})`;
    try {
      const data = await resp.json();
      if (data.detail) message = data.detail;
    } catch {
      // ignore non-JSON error body
    }
    throw new Error(message);
  }
  return resp.json();
}

export function esc(value) {
  return String(value ?? "")
    .replace(/&/g, "&amp;")
    .replace(/</g, "&lt;")
    .replace(/>/g, "&gt;")
    .replace(/"/g, "&quot;")
    .replace(/'/g, "&#39;");
}

export function toast(message, type = "info") {
  const container = document.getElementById("toast-container");
  const styles = {
    info: "bg-[#232325] text-[#ededed] border border-white/10",
    success: "bg-[#166534] text-[#ededed] border border-[#4cc38a]/30",
    error: "bg-[#991b1b] text-[#ededed] border border-[#e5484d]/30",
    warning: "bg-[#92400e] text-[#ededed] border border-amber-400/30",
  };
  const el = document.createElement("div");
  el.className = `px-4 py-2.5 rounded-lg shadow-lg text-sm font-medium transition-opacity ${styles[type] || styles.info}`;
  el.textContent = message;
  container.appendChild(el);
  setTimeout(() => el.remove(), 3600);
}

export function openModal(title, htmlContent) {
  document.getElementById("modal-title").textContent = title;
  document.getElementById("modal-body").innerHTML = htmlContent;
  document.getElementById("modal-backdrop").classList.remove("hidden");
}

export function closeModal() {
  document.getElementById("modal-backdrop").classList.add("hidden");
  document.getElementById("modal-body").innerHTML = "";
}

document.getElementById("modal-close").addEventListener("click", closeModal);
document.getElementById("modal-backdrop").addEventListener("click", (e) => {
  if (e.target.id === "modal-backdrop") closeModal();
});
