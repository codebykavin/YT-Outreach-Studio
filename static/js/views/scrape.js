import { api, esc, toast } from "/static/js/api.js?v=3";

let pollTimer = null;

export async function renderScrape(container, navigate) {
  if (pollTimer) {
    clearInterval(pollTimer);
    pollTimer = null;
  }

  const settings = await api("/api/settings");
  let hasApiKey = Boolean((settings.youtube_api_key || "").trim());

  container.innerHTML = `
    <div class="space-y-6 max-w-4xl">
      <form id="scrape-form" class="bg-[#19191b] border border-white/10 rounded-xl p-6 space-y-5">
        <div>
          <label class="block text-sm font-medium text-[#ededed] mb-2">Keywords</label>
          <input name="keywords" required placeholder="BGMI 120 FPS test, Android gaming review"
            class="w-full px-3.5 py-2 border border-white/10 rounded-lg text-sm bg-[#232325] text-[#ededed] placeholder-[#85858b]" />
          <p class="text-xs text-[#85858b] mt-1.5">Scans matching video and channel descriptions for creator email addresses.</p>
        </div>

        <div>
          <label class="block text-sm font-medium text-[#ededed] mb-2">Search mode</label>
          <div class="grid grid-cols-1 md:grid-cols-2 gap-3">
            <label class="flex items-start gap-3 p-3.5 border border-white/10 rounded-lg cursor-pointer bg-[#232325]/60 hover:bg-[#232325] transition-colors">
              <input type="radio" name="engine" value="youtube_api" ${hasApiKey ? "checked" : ""} class="mt-1" />
              <div>
                <div class="text-sm font-medium text-[#ededed]">Fast mode (YouTube API key)</div>
                <div class="text-xs text-[#a1a1a6] mt-0.5">Fastest metadata and subscriber filtering</div>
              </div>
            </label>
            <label class="flex items-start gap-3 p-3.5 border border-white/10 rounded-lg cursor-pointer bg-[#232325]/60 hover:bg-[#232325] transition-colors">
              <input type="radio" name="engine" value="yt_dlp" ${!hasApiKey ? "checked" : ""} class="mt-1" />
              <div>
                <div class="text-sm font-medium text-[#ededed]">Free no-key mode</div>
                <div class="text-xs text-[#a1a1a6] mt-0.5">Runs without a Google API key</div>
              </div>
            </label>
          </div>
        </div>

        <div id="inline-apikey-box" class="hidden bg-[#232325] border border-white/10 rounded-lg p-4 space-y-2">
          <div class="text-xs font-medium text-[#ededed]">YouTube Data API v3 key required for Fast mode</div>
          <div class="flex gap-2">
            <input type="password" id="inline-api-key" placeholder="Paste Google API key"
              class="flex-1 px-3 py-1.5 border border-white/10 rounded-lg text-sm bg-[#141415] text-[#ededed]" />
            <button type="button" id="save-inline-key-btn" class="px-3.5 py-1.5 bg-[#ededed] text-[#141415] rounded-lg text-xs font-medium hover:bg-white transition-colors">
              Save key
            </button>
          </div>
        </div>

        <details class="border border-white/10 rounded-lg p-4 bg-[#141415]/60">
          <summary class="text-sm font-medium text-[#ededed] cursor-pointer select-none">
            Optional filters
          </summary>
          <div class="grid grid-cols-2 md:grid-cols-3 gap-3 mt-4">
            <div>
              <label class="block text-xs text-[#a1a1a6] mb-1">Max videos</label>
              <input type="number" name="max_results" value="25" min="1" max="100"
                class="w-full px-3 py-1.5 border border-white/10 rounded-lg text-sm bg-[#232325] text-[#ededed] tabular-nums" />
            </div>
            <div>
              <label class="block text-xs text-[#a1a1a6] mb-1">Min subscribers</label>
              <input type="number" name="min_subscribers" value="0" min="0"
                class="w-full px-3 py-1.5 border border-white/10 rounded-lg text-sm bg-[#232325] text-[#ededed] tabular-nums" />
            </div>
            <div>
              <label class="block text-xs text-[#a1a1a6] mb-1">Max subscribers (0 = any)</label>
              <input type="number" name="max_subscribers" value="0" min="0"
                class="w-full px-3 py-1.5 border border-white/10 rounded-lg text-sm bg-[#232325] text-[#ededed] tabular-nums" />
            </div>
            <div>
              <label class="block text-xs text-[#a1a1a6] mb-1">Min views</label>
              <input type="number" name="min_views" value="0" min="0"
                class="w-full px-3 py-1.5 border border-white/10 rounded-lg text-sm bg-[#232325] text-[#ededed] tabular-nums" />
            </div>
            <div>
              <label class="block text-xs text-[#a1a1a6] mb-1">Uploaded within (days)</label>
              <input type="number" name="published_within_days" value="0" min="0"
                class="w-full px-3 py-1.5 border border-white/10 rounded-lg text-sm bg-[#232325] text-[#ededed] tabular-nums" />
            </div>
            <div>
              <label class="block text-xs text-[#a1a1a6] mb-1">Initial status</label>
              <select name="default_status" class="w-full px-3 py-1.5 border border-white/10 rounded-lg text-sm bg-[#232325] text-[#ededed]">
                <option value="New">New</option>
                <option value="Queued">Queued</option>
                <option value="Idea">Idea</option>
              </select>
            </div>
          </div>
        </details>

        <div class="flex flex-wrap items-center justify-between gap-3 pt-1">
          <span class="text-xs text-[#85858b]">
            Existing Sent and Do Not Contact creators are preserved automatically.
          </span>
          <button type="submit" class="px-4 py-2 bg-[#2563eb] hover:bg-[#1d4ed8] text-white text-sm font-medium rounded-lg transition-colors">
            Find creators
          </button>
        </div>
      </form>

      <div class="bg-[#19191b] border border-white/10 rounded-xl p-6">
        <div class="flex items-center justify-between mb-4">
          <h2 class="font-semibold text-sm text-[#ededed]">Search history</h2>
          <button id="go-step-2-btn" class="px-3.5 py-1.5 bg-[#232325] hover:bg-[#2c2c30] text-[#ededed] border border-white/10 rounded-lg text-xs font-medium transition-colors">
            Next: Manage leads &rarr;
          </button>
        </div>
        <div id="scrape-jobs-list" class="text-sm text-[#85858b]">Loading</div>
      </div>
    </div>
  `;

  function updateApiKeyBox() {
    const selected = document.querySelector('input[name="engine"]:checked')?.value;
    const box = document.getElementById("inline-apikey-box");
    box.classList.toggle("hidden", !(selected === "youtube_api" && !hasApiKey));
  }

  document.querySelectorAll('input[name="engine"]').forEach((r) => {
    r.addEventListener("change", updateApiKeyBox);
  });
  updateApiKeyBox();

  document.getElementById("save-inline-key-btn").addEventListener("click", async () => {
    const key = document.getElementById("inline-api-key").value.trim();
    if (!key) return toast("Paste an API key first", "warning");
    await api("/api/settings", { method: "PUT", body: { youtube_api_key: key } });
    hasApiKey = true;
    updateApiKeyBox();
    toast("YouTube API key saved", "success");
  });

  async function loadJobs() {
    const jobs = await api("/api/scrape/jobs");
    const listEl = document.getElementById("scrape-jobs-list");
    if (!listEl) return;
    if (jobs.length === 0) {
      listEl.innerHTML = '<p class="text-sm text-[#85858b]">No searches run yet</p>';
      return;
    }

    const hasRunning = jobs.some((j) => j.status === "pending" || j.status === "running");
    if (hasRunning && !pollTimer) {
      pollTimer = setInterval(loadJobs, 2500);
    } else if (!hasRunning && pollTimer) {
      clearInterval(pollTimer);
      pollTimer = null;
    }

    listEl.innerHTML = `
      <div class="divide-y divide-white/10">
        ${jobs
          .map(
            (j) => `
          <div class="py-3 flex flex-wrap items-center justify-between gap-3">
            <div>
              <div class="font-medium text-[#ededed] text-sm">${esc(j.keywords)}</div>
              <div class="text-xs text-[#a1a1a6] mt-0.5 tabular-nums">
                ${j.engine === "youtube_api" ? "Fast mode" : "No-key mode"} ·
                ${j.found_count} found · <span class="text-[#4cc38a] font-medium">+${j.new_count} saved</span> · ${j.duplicate_count} duplicates
              </div>
              ${j.error_message ? `<div class="text-xs text-[#e5484d] mt-1">${esc(j.error_message)}</div>` : ""}
            </div>
            <span class="font-mono text-xs px-2 py-0.5 rounded bg-[#232325] text-[#ededed] border border-white/10">
              ${j.status === "running" ? "searching" : esc(j.status)}
            </span>
          </div>`
          )
          .join("")}
      </div>
    `;
  }

  document.getElementById("scrape-form").addEventListener("submit", async (e) => {
    e.preventDefault();
    const fd = new FormData(e.target);
    try {
      await api("/api/scrape", {
        method: "POST",
        body: {
          keywords: fd.get("keywords"),
          engine: fd.get("engine"),
          max_results: Number(fd.get("max_results") || 25),
          min_subscribers: Number(fd.get("min_subscribers") || 0),
          max_subscribers: Number(fd.get("max_subscribers") || 0),
          min_views: Number(fd.get("min_views") || 0),
          published_within_days: Number(fd.get("published_within_days") || 0),
          default_status: fd.get("default_status"),
        },
      });
      toast("Search started", "success");
      await loadJobs();
    } catch (err) {
      toast(err.message, "error");
    }
  });

  document.getElementById("go-step-2-btn").addEventListener("click", () => navigate("leads"));
  await loadJobs();
}
