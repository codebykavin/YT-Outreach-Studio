import { api, closeModal, esc, openModal, toast } from "/static/js/api.js?v=3";

const LEAD_STATUSES = ["Idea", "New", "Queued", "Sent", "Replied", "Bounced", "Do Not Contact"];

const EMAIL_CHECK_UI = {
  valid: { label: "Verified", dot: "bg-[#4cc38a]", text: "text-[#4cc38a]" },
  typo_suspected: { label: "Typo", dot: "bg-amber-400", text: "text-amber-400" },
  invalid_syntax: { label: "Invalid", dot: "bg-[#e5484d]", text: "text-[#e5484d]" },
  no_mx: { label: "No MX", dot: "bg-[#e5484d]", text: "text-[#e5484d]" },
  unchecked: { label: "Unchecked", dot: "bg-[#85858b]", text: "text-[#a1a1a6]" },
};

export async function renderLeads(container, navigate) {
  const settings = await api("/api/settings");
  const customDefs = settings.custom_field_definitions || [];
  let selectedIds = new Set();
  let activeQuickFilter = "all";

  container.innerHTML = `
    <div class="space-y-4">
      <!-- Filter & Action Bar -->
      <div class="bg-[#19191b] border border-white/10 rounded-xl p-4 space-y-3">
        <div class="flex flex-wrap items-center justify-between gap-3">
          <div class="flex flex-wrap gap-1.5" id="quick-tabs">
            <button data-tab="all" class="qtab px-3 py-1.5 rounded-lg text-xs font-medium bg-[#ededed] text-[#141415]">All</button>
            <button data-tab="ready" class="qtab px-3 py-1.5 rounded-lg text-xs font-medium bg-[#232325] text-[#a1a1a6] hover:text-[#ededed]">Ready</button>
            <button data-tab="typos" class="qtab px-3 py-1.5 rounded-lg text-xs font-medium bg-[#232325] text-[#a1a1a6] hover:text-[#ededed]">Needs fix</button>
            <button data-tab="Sent" class="qtab px-3 py-1.5 rounded-lg text-xs font-medium bg-[#232325] text-[#a1a1a6] hover:text-[#ededed]">Sent</button>
            <button data-tab="Do Not Contact" class="qtab px-3 py-1.5 rounded-lg text-xs font-medium bg-[#232325] text-[#a1a1a6] hover:text-[#ededed]">Opted out</button>
          </div>

          <div class="flex flex-wrap items-center gap-2">
            <label class="px-3 py-1.5 border border-white/10 rounded-lg text-xs font-medium cursor-pointer bg-[#232325] text-[#ededed] hover:bg-[#2c2c30] transition-colors">
              Import CSV
              <input type="file" id="csv-import-input" accept=".csv" class="hidden" />
            </label>
            <a href="/api/leads/export-csv" class="px-3 py-1.5 border border-white/10 rounded-lg text-xs font-medium bg-[#232325] text-[#ededed] hover:bg-[#2c2c30] transition-colors">
              Export CSV
            </a>
            <button id="add-lead-btn" class="px-3 py-1.5 border border-white/10 rounded-lg text-xs font-medium bg-[#232325] text-[#ededed] hover:bg-[#2c2c30] transition-colors">
              Add lead
            </button>
            <button id="go-step-3-btn" class="px-3.5 py-1.5 bg-[#2563eb] hover:bg-[#1d4ed8] text-white rounded-lg text-xs font-medium transition-colors">
              Next: Write email &rarr;
            </button>
          </div>
        </div>

        <div class="flex flex-wrap items-center gap-2">
          <input id="lead-search" placeholder="Search"
            class="flex-1 min-w-[220px] px-3 py-1.5 border border-white/10 rounded-lg text-sm bg-[#232325] text-[#ededed] placeholder-[#85858b]" />
          <button id="validate-all-btn" class="px-3 py-1.5 border border-white/10 rounded-lg text-xs font-medium bg-[#232325] text-[#ededed] hover:bg-[#2c2c30] transition-colors">
            Re-check emails
          </button>
        </div>
      </div>

      <!-- Bulk Bar -->
      <div id="bulk-bar" class="hidden bg-[#232325] border border-white/15 rounded-xl px-4 py-2.5 flex items-center justify-between text-sm">
        <span id="bulk-count" class="font-medium text-[#ededed] tabular-nums">0 selected</span>
        <div class="flex items-center gap-2">
          <select id="bulk-status-select" class="px-2.5 py-1 border border-white/10 rounded-lg bg-[#141415] text-[#ededed] text-xs">
            ${LEAD_STATUSES.map((s) => `<option value="${s}">Status: ${s}</option>`).join("")}
          </select>
          <button id="bulk-apply-btn" class="px-3 py-1 bg-[#ededed] text-[#141415] rounded-lg text-xs font-medium">Apply</button>
          <button id="bulk-delete-btn" class="px-3 py-1 bg-[#e5484d] text-white rounded-lg text-xs font-medium">Delete</button>
        </div>
      </div>

      <!-- Table -->
      <div class="bg-[#19191b] border border-white/10 rounded-xl overflow-hidden">
        <div class="overflow-x-auto">
          <table class="w-full text-left text-sm">
            <thead class="bg-[#232325] text-[#a1a1a6] border-b border-white/10 text-xs font-medium">
              <tr>
                <th class="p-3.5 w-10"><input type="checkbox" id="select-all-leads" /></th>
                <th class="p-3.5">Creator</th>
                <th class="p-3.5">Video</th>
                <th class="p-3.5 text-right">Subs</th>
                <th class="p-3.5">Email check</th>
                <th class="p-3.5">Status</th>
                <th class="p-3.5 text-right">Edit</th>
              </tr>
            </thead>
            <tbody id="leads-tbody" class="divide-y divide-white/10"></tbody>
          </table>
        </div>
      </div>
    </div>
  `;

  function updateBulkBar() {
    const bar = document.getElementById("bulk-bar");
    document.getElementById("bulk-count").textContent = `${selectedIds.size} selected`;
    bar.classList.toggle("hidden", selectedIds.size === 0);
  }

  async function loadLeads() {
    const params = new URLSearchParams();
    const q = document.getElementById("lead-search").value.trim();
    if (q) params.set("search", q);
    if (activeQuickFilter === "typos") params.set("email_status", "typo_suspected");
    else if (activeQuickFilter === "Sent" || activeQuickFilter === "Do Not Contact") params.set("status", activeQuickFilter);

    let leads = await api(`/api/leads?${params.toString()}`);
    if (activeQuickFilter === "ready") {
      leads = leads.filter((l) => ["New", "Queued", "Idea"].includes(l.status) && l.email_status === "valid");
    }

    const tbody = document.getElementById("leads-tbody");
    selectedIds = new Set();
    updateBulkBar();

    if (leads.length === 0) {
      tbody.innerHTML = '<tr><td colspan="7" class="p-8 text-center text-[#85858b]">No creators match this filter</td></tr>';
      return;
    }

    tbody.innerHTML = leads
      .map((l) => {
        const ec = EMAIL_CHECK_UI[l.email_status] || EMAIL_CHECK_UI.unchecked;
        return `
        <tr class="hover:bg-[#232325]/70 transition-colors">
          <td class="p-3.5"><input type="checkbox" class="lead-chk" data-id="${l.id}" /></td>
          <td class="p-3.5">
            <div class="font-medium text-[#ededed]">${esc(l.creator_name || "Unknown creator")}</div>
            <div class="font-mono text-xs text-[#a1a1a6]">${esc(l.email)}</div>
          </td>
          <td class="p-3.5 max-w-xs">
            <div class="truncate text-[#ededed] text-xs" title="${esc(l.video_title)}">${esc(l.video_title || "—")}</div>
          </td>
          <td class="p-3.5 text-right font-mono text-xs text-[#a1a1a6] tabular-nums">
            ${Number(l.subscribers || 0).toLocaleString()}
          </td>
          <td class="p-3.5">
            <span class="inline-flex items-center gap-1.5 text-xs font-medium ${ec.text}">
              <span class="w-1.5 h-1.5 rounded-full ${ec.dot}"></span>
              ${ec.label}
            </span>
            ${
              l.email_suggestion
                ? `<div class="mt-0.5">
                    <button class="fix-typo-btn text-xs text-[#60a5fa] underline font-medium" data-id="${l.id}">
                      Fix to ${esc(l.email_suggestion)}
                    </button>
                  </div>`
                : ""
            }
          </td>
          <td class="p-3.5">
            <select class="row-status-select px-2.5 py-1 rounded-lg text-xs font-medium border border-white/10 bg-[#232325] text-[#ededed]" data-id="${l.id}">
              ${LEAD_STATUSES.map((s) => `<option value="${s}" ${l.status === s ? "selected" : ""}>${s}</option>`).join("")}
            </select>
          </td>
          <td class="p-3.5 text-right">
            <button class="edit-lead-btn text-xs text-[#60a5fa] hover:underline font-medium" data-id="${l.id}">Edit</button>
          </td>
        </tr>`;
      })
      .join("");

    tbody.querySelectorAll(".lead-chk").forEach((chk) => {
      chk.addEventListener("change", (e) => {
        const id = Number(e.target.dataset.id);
        if (e.target.checked) selectedIds.add(id);
        else selectedIds.delete(id);
        updateBulkBar();
      });
    });

    tbody.querySelectorAll(".row-status-select").forEach((sel) => {
      sel.addEventListener("change", async (e) => {
        await api(`/api/leads/${e.target.dataset.id}`, { method: "PATCH", body: { status: e.target.value } });
        toast("Status updated", "success");
        await loadLeads();
      });
    });

    tbody.querySelectorAll(".fix-typo-btn").forEach((btn) => {
      btn.addEventListener("click", async () => {
        await api(`/api/leads/${btn.dataset.id}/fix-typo`, { method: "POST" });
        toast("Email typo fixed", "success");
        await loadLeads();
      });
    });

    tbody.querySelectorAll(".edit-lead-btn").forEach((btn) => {
      btn.addEventListener("click", () => {
        const lead = leads.find((x) => x.id === Number(btn.dataset.id));
        if (lead) openLeadModal(lead);
      });
    });
  }

  function openLeadModal(lead = null) {
    const isEdit = Boolean(lead);
    const cf = (lead && lead.custom_fields) || {};
    const allCustomKeys = Array.from(new Set([...customDefs, ...Object.keys(cf)]));

    openModal(
      isEdit ? "Edit creator" : "Add creator",
      `
      <form id="lead-modal-form" class="space-y-3">
        <div class="grid grid-cols-2 gap-3">
          <div>
            <label class="block text-xs font-medium text-[#a1a1a6] mb-1">Email</label>
            <input name="email" required value="${esc(lead?.email || "")}" class="w-full px-3 py-1.5 border border-white/10 rounded-lg bg-[#232325] text-[#ededed]" />
          </div>
          <div>
            <label class="block text-xs font-medium text-[#a1a1a6] mb-1">Creator name</label>
            <input name="creator_name" value="${esc(lead?.creator_name || "")}" class="w-full px-3 py-1.5 border border-white/10 rounded-lg bg-[#232325] text-[#ededed]" />
          </div>
          <div>
            <label class="block text-xs font-medium text-[#a1a1a6] mb-1">Video topic</label>
            <input name="video_title" value="${esc(lead?.video_title || "")}" class="w-full px-3 py-1.5 border border-white/10 rounded-lg bg-[#232325] text-[#ededed]" />
          </div>
          <div>
            <label class="block text-xs font-medium text-[#a1a1a6] mb-1">Video URL</label>
            <input name="video_url" value="${esc(lead?.video_url || "")}" class="w-full px-3 py-1.5 border border-white/10 rounded-lg bg-[#232325] text-[#ededed]" />
          </div>
          <div>
            <label class="block text-xs font-medium text-[#a1a1a6] mb-1">Status</label>
            <select name="status" class="w-full px-3 py-1.5 border border-white/10 rounded-lg bg-[#232325] text-[#ededed]">
              ${LEAD_STATUSES.map((s) => `<option value="${s}" ${(lead?.status || "New") === s ? "selected" : ""}>${s}</option>`).join("")}
            </select>
          </div>
          <div>
            <label class="block text-xs font-medium text-[#a1a1a6] mb-1">Tags</label>
            <input name="tags" value="${esc(lead?.tags || "")}" placeholder="gaming, tech" class="w-full px-3 py-1.5 border border-white/10 rounded-lg bg-[#232325] text-[#ededed]" />
          </div>
        </div>
        <div>
          <label class="block text-xs font-medium text-[#a1a1a6] mb-1">Notes</label>
          <textarea name="notes" rows="2" class="w-full px-3 py-1.5 border border-white/10 rounded-lg bg-[#232325] text-[#ededed]">${esc(lead?.notes || "")}</textarea>
        </div>
        ${
          allCustomKeys.length
            ? `<div class="pt-2 border-t border-white/10">
                <div class="text-xs font-medium text-[#a1a1a6] mb-2">Custom fields</div>
                <div class="grid grid-cols-2 gap-3">
                  ${allCustomKeys
                    .map(
                      (k) => `
                    <div>
                      <label class="block text-xs text-[#a1a1a6] mb-1">${esc(k)}</label>
                      <input name="cf_${esc(k)}" value="${esc(cf[k] || "")}" class="w-full px-3 py-1.5 border border-white/10 rounded-lg bg-[#232325] text-[#ededed]" />
                    </div>`
                    )
                    .join("")}
                </div>
              </div>`
            : ""
        }
        <div class="flex justify-end gap-2 pt-3">
          <button type="submit" class="px-4 py-2 bg-[#2563eb] text-white rounded-lg text-xs font-medium">
            ${isEdit ? "Save changes" : "Add creator"}
          </button>
        </div>
      </form>
      `
    );

    document.getElementById("lead-modal-form").addEventListener("submit", async (e) => {
      e.preventDefault();
      const fd = new FormData(e.target);
      const customFields = {};
      allCustomKeys.forEach((k) => {
        customFields[k] = String(fd.get(`cf_${k}`) || "").trim();
      });

      const body = {
        email: fd.get("email"),
        creator_name: fd.get("creator_name"),
        video_title: fd.get("video_title"),
        video_url: fd.get("video_url"),
        status: fd.get("status"),
        tags: fd.get("tags"),
        notes: fd.get("notes"),
        custom_fields: customFields,
      };
      try {
        if (isEdit) await api(`/api/leads/${lead.id}`, { method: "PATCH", body });
        else await api("/api/leads", { method: "POST", body });
        toast("Saved", "success");
        closeModal();
        await loadLeads();
      } catch (err) {
        toast(err.message, "error");
      }
    });
  }

  document.querySelectorAll(".qtab").forEach((btn) => {
    btn.addEventListener("click", async () => {
      activeQuickFilter = btn.dataset.tab;
      document.querySelectorAll(".qtab").forEach((b) => {
        const active = b.dataset.tab === activeQuickFilter;
        b.className = `qtab px-3 py-1.5 rounded-lg text-xs font-medium transition-colors ${
          active ? "bg-[#ededed] text-[#141415]" : "bg-[#232325] text-[#a1a1a6] hover:text-[#ededed]"
        }`;
      });
      await loadLeads();
    });
  });

  document.getElementById("lead-search").addEventListener("input", loadLeads);
  document.getElementById("add-lead-btn").addEventListener("click", () => openLeadModal(null));
  document.getElementById("go-step-3-btn").addEventListener("click", () => navigate("templates"));

  document.getElementById("select-all-leads").addEventListener("change", (e) => {
    document.querySelectorAll(".lead-chk").forEach((chk) => {
      chk.checked = e.target.checked;
      const id = Number(chk.dataset.id);
      if (e.target.checked) selectedIds.add(id);
      else selectedIds.delete(id);
    });
    updateBulkBar();
  });

  document.getElementById("bulk-apply-btn").addEventListener("click", async () => {
    const status = document.getElementById("bulk-status-select").value;
    await api("/api/leads/bulk-status", { method: "POST", body: { lead_ids: [...selectedIds], status } });
    toast(`Updated ${selectedIds.size} leads`, "success");
    await loadLeads();
  });

  document.getElementById("bulk-delete-btn").addEventListener("click", async () => {
    if (!confirm(`Delete ${selectedIds.size} selected leads?`)) return;
    await api("/api/leads/bulk-delete", { method: "POST", body: { lead_ids: [...selectedIds] } });
    toast("Deleted", "success");
    await loadLeads();
  });

  document.getElementById("validate-all-btn").addEventListener("click", async () => {
    const res = await api("/api/leads/validate-all", { method: "POST" });
    toast(`Checked ${res.validated} emails`, "success");
    await loadLeads();
  });

  document.getElementById("csv-import-input").addEventListener("change", async (e) => {
    const file = e.target.files[0];
    if (!file) return;
    const fd = new FormData();
    fd.append("file", file);
    try {
      const res = await api("/api/leads/import-csv", { method: "POST", body: fd });
      toast(`Imported ${res.imported} (${res.skipped_duplicates} duplicates skipped)`, "success");
      await loadLeads();
    } catch (err) {
      toast(err.message, "error");
    }
  });

  await loadLeads();
}
