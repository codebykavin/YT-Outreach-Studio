import { api, closeModal, esc, openModal, toast } from "/static/js/api.js?v=3";

let campaignPoll = null;

export async function renderCampaigns(container) {
  if (campaignPoll) {
    clearInterval(campaignPoll);
    campaignPoll = null;
  }

  const [templates, settings, dash] = await Promise.all([
    api("/api/templates"),
    api("/api/settings"),
    api("/api/dashboard"),
  ]);

  const sc = dash.status_counts || {};
  const uncontactedCount = (sc["New"] || 0) + (sc["Queued"] || 0) + (sc["Idea"] || 0);

  container.innerHTML = `
    <div class="space-y-6 max-w-4xl">
      <form id="campaign-form" class="bg-[#19191b] border border-white/10 rounded-xl p-6 space-y-5">
        <div>
          <h2 class="font-semibold text-sm text-[#ededed]">Prepare campaign</h2>
          <p class="text-xs text-[#85858b] mt-0.5">Select an email template, choose your audience, and preview before sending.</p>
        </div>

        <div class="grid grid-cols-1 md:grid-cols-3 gap-4">
          <div>
            <label class="block text-xs font-medium text-[#a1a1a6] mb-1">Campaign name</label>
            <input name="name" required placeholder="Tech Creators Wave 1"
              class="w-full px-3 py-2 border border-white/10 rounded-lg text-sm bg-[#232325] text-[#ededed] placeholder-[#85858b]" />
          </div>
          <div>
            <label class="block text-xs font-medium text-[#a1a1a6] mb-1">Email template</label>
            <select name="template_id" required class="w-full px-3 py-2 border border-white/10 rounded-lg text-sm bg-[#232325] text-[#ededed]">
              ${templates.map((t) => `<option value="${t.id}">${esc(t.name)}</option>`).join("")}
            </select>
          </div>
          <div>
            <label class="block text-xs font-medium text-[#a1a1a6] mb-1">Recipients</label>
            <select name="status_filter" class="w-full px-3 py-2 border border-white/10 rounded-lg text-sm bg-[#232325] text-[#ededed]">
              <option value="ALL_UNCONTACTED">All uncontacted (${uncontactedCount})</option>
              <option value="Queued">Queued only (${sc["Queued"] || 0})</option>
              <option value="New">New only (${sc["New"] || 0})</option>
              <option value="Idea">Idea only (${sc["Idea"] || 0})</option>
            </select>
          </div>
        </div>

        <div class="bg-[#141415] border border-white/10 rounded-lg p-4 space-y-3">
          <div class="flex flex-wrap items-center justify-between gap-2">
            <span class="text-xs font-medium text-[#ededed]">Send pacing &amp; daily cap</span>
            <select id="rate-preset" class="px-2.5 py-1 border border-white/10 rounded-lg text-xs bg-[#232325] text-[#ededed] font-medium">
              <option value="safe">Safe Gmail (30–90s delay, 40/day)</option>
              <option value="conservative">Slow warmup (60–120s delay, 25/day)</option>
              <option value="custom">Custom</option>
            </select>
          </div>
          <div class="grid grid-cols-3 gap-3">
            <div>
              <label class="block text-xs text-[#a1a1a6] mb-1">Min delay (sec)</label>
              <input type="number" id="camp-min-delay" name="min_delay_sec" value="${settings.default_min_delay_sec}" min="0"
                class="w-full px-3 py-1.5 border border-white/10 rounded-lg text-sm bg-[#232325] text-[#ededed] font-mono tabular-nums" />
            </div>
            <div>
              <label class="block text-xs text-[#a1a1a6] mb-1">Max delay (sec)</label>
              <input type="number" id="camp-max-delay" name="max_delay_sec" value="${settings.default_max_delay_sec}" min="0"
                class="w-full px-3 py-1.5 border border-white/10 rounded-lg text-sm bg-[#232325] text-[#ededed] font-mono tabular-nums" />
            </div>
            <div>
              <label class="block text-xs text-[#a1a1a6] mb-1">Daily cap</label>
              <input type="number" id="camp-daily-cap" name="daily_cap" value="${settings.default_daily_cap}" min="1"
                class="w-full px-3 py-1.5 border border-white/10 rounded-lg text-sm bg-[#232325] text-[#ededed] font-mono tabular-nums" />
            </div>
          </div>
        </div>

        <div class="flex justify-end">
          <button type="submit" class="px-4 py-2 bg-[#2563eb] hover:bg-[#1d4ed8] text-white text-sm font-medium rounded-lg transition-colors">
            Create campaign
          </button>
        </div>
      </form>

      <div class="bg-[#19191b] border border-white/10 rounded-xl p-6">
        <div class="flex items-center justify-between mb-4">
          <h2 class="font-semibold text-sm text-[#ededed]">Campaigns</h2>
          <button id="refresh-camp-btn" class="text-xs text-[#60a5fa] hover:underline font-medium">Refresh</button>
        </div>
        <div id="campaigns-list" class="text-sm text-[#85858b]">Loading</div>
      </div>
    </div>
  `;

  document.getElementById("rate-preset").addEventListener("change", (e) => {
    if (e.target.value === "safe") {
      document.getElementById("camp-min-delay").value = 30;
      document.getElementById("camp-max-delay").value = 90;
      document.getElementById("camp-daily-cap").value = 40;
    } else if (e.target.value === "conservative") {
      document.getElementById("camp-min-delay").value = 60;
      document.getElementById("camp-max-delay").value = 120;
      document.getElementById("camp-daily-cap").value = 25;
    }
  });

  async function loadCampaigns() {
    const list = await api("/api/campaigns");
    const el = document.getElementById("campaigns-list");
    if (!el) return;

    const hasRunning = list.some((c) => c.status === "running");
    if (hasRunning && !campaignPoll) {
      campaignPoll = setInterval(loadCampaigns, 2500);
    } else if (!hasRunning && campaignPoll) {
      clearInterval(campaignPoll);
      campaignPoll = null;
    }

    if (list.length === 0) {
      el.innerHTML = '<p class="text-sm text-[#85858b]">No campaigns created yet</p>';
      return;
    }

    el.innerHTML = `
      <div class="divide-y divide-white/10">
        ${list
          .map(
            (c) => `
          <div class="py-4 flex flex-wrap items-center justify-between gap-4">
            <div>
              <div class="font-medium text-[#ededed] text-sm">${esc(c.name)}</div>
              <div class="text-xs text-[#a1a1a6] mt-0.5 tabular-nums">
                ${esc(c.template_name || "Template")} · ${c.min_delay_sec}–${c.max_delay_sec}s delay · ${c.daily_cap}/day cap
              </div>
              <div class="text-xs mt-1.5 flex items-center gap-3 tabular-nums">
                <span class="font-mono px-2 py-0.5 rounded bg-[#232325] border border-white/10 text-[#ededed]">${esc(c.status)}</span>
                <span class="text-[#4cc38a] font-medium">${c.sent_count} / ${c.total_count} sent</span>
                <span class="text-[#a1a1a6]">${c.skipped_count} skipped</span>
                ${c.failed_count > 0 ? `<span class="text-[#e5484d]">${c.failed_count} failed</span>` : ""}
              </div>
              ${c.last_error ? `<div class="text-xs text-[#e5484d] mt-1">${esc(c.last_error)}</div>` : ""}
            </div>
            <div class="flex flex-wrap items-center gap-2 text-xs">
              <button class="dry-run-btn px-3 py-1.5 border border-white/10 rounded-lg bg-[#232325] text-[#ededed] hover:bg-[#2c2c30] font-medium transition-colors" data-id="${c.id}">
                Preview emails
              </button>
              ${
                c.status === "running"
                  ? `<button class="stop-camp-btn px-3 py-1.5 bg-[#e5484d] text-white rounded-lg font-medium transition-colors" data-id="${c.id}">Stop</button>`
                  : `<button class="start-camp-btn px-3 py-1.5 bg-[#2563eb] hover:bg-[#1d4ed8] text-white rounded-lg font-medium transition-colors" data-id="${c.id}">Send now</button>`
              }
              <button class="logs-camp-btn px-3 py-1.5 border border-white/10 rounded-lg bg-[#232325] text-[#ededed] hover:bg-[#2c2c30] transition-colors" data-id="${c.id}">Logs</button>
            </div>
          </div>`
          )
          .join("")}
      </div>
    `;

    el.querySelectorAll(".dry-run-btn").forEach((btn) => {
      btn.addEventListener("click", async () => {
        const preview = await api(`/api/campaigns/${btn.dataset.id}/preview`, { method: "POST" });
        openModal(
          `Dry-run preview (${preview.sendable_now} ready / ${preview.total_selected} matched)`,
          `
          <div class="space-y-3">
            <div class="text-xs bg-[#232325] p-3 rounded-lg tabular-nums">
              Sent today: <strong>${preview.sent_today}</strong> / ${preview.daily_cap} · Remaining today: <strong>${preview.remaining_today}</strong>
            </div>
            ${preview.items
              .map(
                (item) => `
              <div class="border rounded-lg p-3.5 ${item.eligible ? "border-white/10 bg-[#141415]" : "border-amber-400/30 bg-[#232325]"}">
                <div class="flex justify-between text-xs font-medium">
                  <span class="font-mono text-[#ededed]">${esc(item.email)}</span>
                  <span class="${item.eligible ? "text-[#4cc38a]" : "text-amber-400"}">
                    ${item.eligible ? "Ready" : esc(item.skip_reason)}
                  </span>
                </div>
                <div class="text-xs text-[#a1a1a6] mt-1">Subject: ${esc(item.subject)}</div>
                <div class="mt-2 p-2.5 bg-white text-[#171717] rounded text-xs max-h-36 overflow-auto">${item.html_body}</div>
              </div>`
              )
              .join("")}
          </div>
          `
        );
      });
    });

    el.querySelectorAll(".start-camp-btn").forEach((btn) => {
      btn.addEventListener("click", () => {
        const campId = btn.dataset.id;
        openModal(
          "Start dispatch",
          `
          <form id="smtp-start-form" class="space-y-4">
            <p class="text-xs text-[#a1a1a6] leading-relaxed">
              Your password stays in memory for this session only and is never written to disk.
              For Gmail, use a 16-character App Password.
            </p>
            <div>
              <label class="block text-xs font-medium text-[#a1a1a6] mb-1">Sender email</label>
              <input name="smtp_username" required value="${esc(settings.smtp_username || "")}" placeholder="you@gmail.com" class="w-full px-3 py-2 border border-white/10 rounded-lg text-sm bg-[#232325] text-[#ededed]" />
            </div>
            <div>
              <label class="block text-xs font-medium text-[#a1a1a6] mb-1">App password / SMTP password</label>
              <input type="password" name="smtp_password" required class="w-full px-3 py-2 border border-white/10 rounded-lg text-sm bg-[#232325] text-[#ededed]" />
            </div>
            <div class="flex justify-end pt-2">
              <button type="submit" class="px-4 py-2 bg-[#2563eb] hover:bg-[#1d4ed8] text-white rounded-lg text-sm font-medium transition-colors">
                Start sending
              </button>
            </div>
          </form>
          `
        );
        document.getElementById("smtp-start-form").addEventListener("submit", async (e) => {
          e.preventDefault();
          const fd = new FormData(e.target);
          try {
            await api(`/api/campaigns/${campId}/start`, {
              method: "POST",
              body: {
                smtp_username: fd.get("smtp_username"),
                smtp_password: fd.get("smtp_password"),
              },
            });
            closeModal();
            toast("Campaign started", "success");
            await loadCampaigns();
          } catch (err) {
            toast(err.message, "error");
          }
        });
      });
    });

    el.querySelectorAll(".stop-camp-btn").forEach((btn) => {
      btn.addEventListener("click", async () => {
        await api(`/api/campaigns/${btn.dataset.id}/stop`, { method: "POST" });
        toast("Stopping campaign", "warning");
        await loadCampaigns();
      });
    });

    el.querySelectorAll(".logs-camp-btn").forEach((btn) => {
      btn.addEventListener("click", async () => {
        const logs = await api(`/api/campaigns/${btn.dataset.id}/logs`);
        openModal(
          "Send logs",
          logs.length === 0
            ? '<p class="text-xs text-[#85858b]">No send logs yet</p>'
            : `<div class="divide-y divide-white/10 text-xs">${logs
                .map(
                  (l) => `
                <div class="py-2.5 flex justify-between items-center">
                  <div>
                    <div class="font-mono font-medium text-[#ededed]">${esc(l.recipient_email)}</div>
                    <div class="text-[#a1a1a6]">${esc(l.subject || l.error_message)}</div>
                  </div>
                  <span class="font-medium ${
                    l.status === "sent" ? "text-[#4cc38a]" : l.status === "failed" ? "text-[#e5484d]" : "text-amber-400"
                  }">${esc(l.status)}</span>
                </div>`
                )
                .join("")}</div>`
        );
      });
    });
  }

  document.getElementById("campaign-form").addEventListener("submit", async (e) => {
    e.preventDefault();
    const fd = new FormData(e.target);
    try {
      await api("/api/campaigns", {
        method: "POST",
        body: {
          name: fd.get("name"),
          template_id: Number(fd.get("template_id")),
          status_filter: fd.get("status_filter"),
          min_delay_sec: Number(fd.get("min_delay_sec")),
          max_delay_sec: Number(fd.get("max_delay_sec")),
          daily_cap: Number(fd.get("daily_cap")),
        },
      });
      toast("Campaign created", "success");
      e.target.reset();
      await loadCampaigns();
    } catch (err) {
      toast(err.message, "error");
    }
  });

  document.getElementById("refresh-camp-btn").addEventListener("click", loadCampaigns);
  await loadCampaigns();
}
