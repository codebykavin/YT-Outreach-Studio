import { api, esc } from "/static/js/api.js?v=3";

export async function renderDashboard(container, navigate) {
  const data = await api("/api/dashboard");
  const uncontacted =
    (data.status_counts["New"] || 0) +
    (data.status_counts["Queued"] || 0) +
    (data.status_counts["Idea"] || 0);

  container.innerHTML = `
    <div class="space-y-8 max-w-6xl">
      <!-- Compact Stats Row -->
      <div class="grid grid-cols-2 lg:grid-cols-4 gap-4">
        <div class="bg-[#19191b] border border-white/10 rounded-xl p-5">
          <div class="text-xs text-[#85858b]">Creators saved</div>
          <div class="text-3xl font-medium mt-2 text-[#ededed] tabular-nums">${data.total_leads}</div>
          <div class="text-xs text-[#a1a1a6] mt-1 tabular-nums">${uncontacted} ready to contact</div>
        </div>
        <div class="bg-[#19191b] border border-white/10 rounded-xl p-5">
          <div class="text-xs text-[#85858b]">Verified emails</div>
          <div class="text-3xl font-medium mt-2 text-[#4cc38a] tabular-nums">${data.valid_emails}</div>
          <div class="text-xs text-[#a1a1a6] mt-1">MX record checked</div>
        </div>
        <div class="bg-[#19191b] border border-white/10 rounded-xl p-5">
          <div class="text-xs text-[#85858b]">Typos flagged</div>
          <div class="text-3xl font-medium mt-2 ${data.typo_suspected > 0 ? "text-amber-400" : "text-[#85858b]"} tabular-nums">${data.typo_suspected}</div>
          <div class="text-xs text-[#a1a1a6] mt-1">${data.typo_suspected > 0 ? "Ready for 1-click fix" : "No typos detected"}</div>
        </div>
        <div class="bg-[#19191b] border border-white/10 rounded-xl p-5">
          <div class="text-xs text-[#85858b]">Sent today</div>
          <div class="text-3xl font-medium mt-2 text-[#60a5fa] tabular-nums">${data.sent_today} <span class="text-base font-normal text-[#85858b]">/ ${data.daily_cap}</span></div>
          <div class="text-xs text-[#a1a1a6] mt-1">Daily Gmail cap</div>
        </div>
      </div>

      <!-- Asymmetric 2-Column Layout -->
      <div class="grid grid-cols-1 lg:grid-cols-12 gap-6">
        <div class="lg:col-span-7 bg-[#19191b] border border-white/10 rounded-xl p-6 space-y-4">
          <div class="flex items-center justify-between">
            <h2 class="text-sm font-semibold text-[#ededed]">Outreach workflow</h2>
            <span class="text-xs text-[#85858b]">4 steps</span>
          </div>
          <div class="divide-y divide-white/10">
            <button data-go="scrape" class="step-row w-full py-3.5 px-3 -mx-3 rounded-lg hover:bg-[#232325] flex items-center justify-between text-left transition-colors">
              <div class="flex items-baseline gap-4">
                <span class="font-mono text-xs font-medium text-[#60a5fa] tabular-nums">01</span>
                <div>
                  <div class="text-sm font-medium text-[#ededed]">Find creators</div>
                  <div class="text-xs text-[#a1a1a6] mt-0.5">Search YouTube by keyword and extract creator emails</div>
                </div>
              </div>
              <span class="text-xs text-[#a1a1a6]">Open</span>
            </button>

            <button data-go="leads" class="step-row w-full py-3.5 px-3 -mx-3 rounded-lg hover:bg-[#232325] flex items-center justify-between text-left transition-colors">
              <div class="flex items-baseline gap-4">
                <span class="font-mono text-xs font-medium text-[#60a5fa] tabular-nums">02</span>
                <div>
                  <div class="text-sm font-medium text-[#ededed]">Manage leads</div>
                  <div class="text-xs text-[#a1a1a6] mt-0.5">Verify domains, fix typos, or import an existing CSV</div>
                </div>
              </div>
              <span class="font-mono text-xs text-[#a1a1a6] tabular-nums">${data.total_leads} saved</span>
            </button>

            <button data-go="templates" class="step-row w-full py-3.5 px-3 -mx-3 rounded-lg hover:bg-[#232325] flex items-center justify-between text-left transition-colors">
              <div class="flex items-baseline gap-4">
                <span class="font-mono text-xs font-medium text-[#60a5fa] tabular-nums">03</span>
                <div>
                  <div class="text-sm font-medium text-[#ededed]">Write email</div>
                  <div class="text-xs text-[#a1a1a6] mt-0.5">Compose your pitch with creator placeholders and fallbacks</div>
                </div>
              </div>
              <span class="text-xs text-[#a1a1a6]">Open</span>
            </button>

            <button data-go="campaigns" class="step-row w-full py-3.5 px-3 -mx-3 rounded-lg hover:bg-[#232325] flex items-center justify-between text-left transition-colors">
              <div class="flex items-baseline gap-4">
                <span class="font-mono text-xs font-medium text-[#60a5fa] tabular-nums">04</span>
                <div>
                  <div class="text-sm font-medium text-[#ededed]">Send emails</div>
                  <div class="text-xs text-[#a1a1a6] mt-0.5">Run a dry-run preview, then dispatch with random delays</div>
                </div>
              </div>
              <span class="text-xs text-[#60a5fa] font-medium">Dispatch</span>
            </button>
          </div>
        </div>

        <div class="lg:col-span-5 space-y-4">
          <div class="bg-[#19191b] border border-white/10 rounded-xl p-5">
            <div class="flex items-center gap-2 text-sm font-semibold text-[#ededed]">
              <i data-lucide="shield-check" class="w-4 h-4 text-[#a1a1a6]" stroke-width="1.5"></i>
              <span>Deliverability pacing</span>
            </div>
            <p class="text-xs text-[#a1a1a6] mt-2 leading-relaxed">
              Campaigns wait 30 to 90 seconds between messages, enforce a ${data.daily_cap}-email daily cap,
              and skip anyone marked Sent or Do Not Contact.
            </p>
          </div>

          <div class="bg-[#19191b] border border-white/10 rounded-xl p-5">
            <h3 class="text-sm font-semibold text-[#ededed] mb-3">Recent searches</h3>
            ${
              data.recent_jobs.length === 0
                ? '<p class="text-xs text-[#85858b]">No keyword searches run yet</p>'
                : `<div class="space-y-2 text-xs">${data.recent_jobs
                    .map(
                      (j) => `
                    <div class="flex items-center justify-between py-2 border-b border-white/5 last:border-0">
                      <span class="font-medium text-[#ededed] truncate pr-3">${esc(j.keywords)}</span>
                      <span class="font-mono text-[#a1a1a6] shrink-0 tabular-nums">+${j.new_count} / ${j.duplicate_count} dup</span>
                    </div>`
                    )
                    .join("")}</div>`
            }
          </div>
        </div>
      </div>
    </div>
  `;

  container.querySelectorAll(".step-row").forEach((row) => {
    row.addEventListener("click", () => navigate(row.dataset.go));
  });
}
