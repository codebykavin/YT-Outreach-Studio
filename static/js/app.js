import { api, toast } from "/static/js/api.js?v=3";
import { renderCampaigns } from "/static/js/views/campaigns.js?v=3";
import { renderDashboard } from "/static/js/views/dashboard.js?v=3";
import { renderLeads } from "/static/js/views/leads.js?v=3";
import { renderScrape } from "/static/js/views/scrape.js?v=3";
import { renderSettings } from "/static/js/views/settings.js?v=3";
import { renderTemplates } from "/static/js/views/templates.js?v=3";

const VIEW_META = {
  dashboard: {
    title: "Outreach overview",
    subtitle: "Find YouTube creators, verify email addresses, and send paced pitches",
    render: renderDashboard,
  },
  scrape: {
    title: "01 — Find creators",
    subtitle: "Search YouTube by keyword to collect creator emails and video details",
    render: renderScrape,
  },
  leads: {
    title: "02 — Manage leads",
    subtitle: "Review creator addresses, fix domain typos, and organize contact status",
    render: renderLeads,
  },
  templates: {
    title: "03 — Write email",
    subtitle: "Compose your pitch with live creator placeholders and fallback words",
    render: renderTemplates,
  },
  campaigns: {
    title: "04 — Send emails",
    subtitle: "Preview every rendered message first, then send with random delays",
    render: renderCampaigns,
  },
  settings: {
    title: "Settings",
    subtitle: "YouTube API key, sender SMTP account, pacing defaults, and custom fields",
    render: renderSettings,
  },
};

async function updateSidebarQuota() {
  try {
    const dash = await api("/api/dashboard");
    const pct = Math.min(100, Math.round((dash.sent_today / Math.max(1, dash.daily_cap)) * 100));
    document.getElementById("sidebar-quota-text").textContent = `${dash.sent_today} / ${dash.daily_cap}`;
    document.getElementById("sidebar-quota-bar").style.width = `${pct}%`;
  } catch {
    // ignore quota refresh errors
  }
}

export async function navigate(viewKey) {
  const meta = VIEW_META[viewKey] || VIEW_META.dashboard;
  document.getElementById("page-title").textContent = meta.title;
  document.getElementById("page-subtitle").textContent = meta.subtitle;

  document.querySelectorAll(".nav-btn").forEach((btn) => {
    btn.classList.toggle("active", btn.dataset.view === viewKey);
  });

  const container = document.getElementById("view-container");
  container.innerHTML = '<div class="text-sm text-[#85858b]">Loading</div>';

  try {
    await meta.render(container, navigate);
    if (window.lucide) window.lucide.createIcons();
    updateSidebarQuota();
  } catch (err) {
    toast(err.message, "error");
    container.innerHTML = `<div class="text-sm text-[#e5484d]">Error loading view: ${err.message}</div>`;
  }
}

document.querySelectorAll(".nav-btn").forEach((btn) => {
  btn.addEventListener("click", () => navigate(btn.dataset.view));
});

navigate("dashboard");
