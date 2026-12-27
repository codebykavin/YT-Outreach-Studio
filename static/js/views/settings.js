import { api, esc, toast } from "/static/js/api.js?v=3";

export async function renderSettings(container) {
  const settings = await api("/api/settings");
  const customFields = (settings.custom_field_definitions || []).join(", ");

  container.innerHTML = `
    <form id="settings-form" class="max-w-3xl space-y-6">
      <div class="bg-[#19191b] border border-white/10 rounded-xl p-6 space-y-3">
        <h2 class="font-semibold text-sm text-[#ededed]">YouTube scraping</h2>
        <div>
          <label class="block text-xs font-medium text-[#a1a1a6] mb-1">YouTube Data API v3 key (optional)</label>
          <input type="password" name="youtube_api_key" value="${esc(settings.youtube_api_key)}"
            placeholder="AIza..." class="w-full px-3 py-2 border border-white/10 rounded-lg text-sm bg-[#232325] text-[#ededed]" />
          <p class="text-xs text-[#85858b] mt-1">
            Free from Google Cloud Console. Leave blank to use No-key search mode.
          </p>
        </div>
      </div>

      <div class="bg-[#19191b] border border-white/10 rounded-xl p-6 space-y-4">
        <h2 class="font-semibold text-sm text-[#ededed]">SMTP &amp; pacing defaults</h2>
        <div class="grid grid-cols-1 md:grid-cols-2 gap-4">
          <div>
            <label class="block text-xs font-medium text-[#a1a1a6] mb-1">SMTP preset</label>
            <select name="smtp_preset" id="smtp-preset" class="w-full px-3 py-2 border border-white/10 rounded-lg text-sm bg-[#232325] text-[#ededed]">
              <option value="gmail" ${settings.smtp_preset === "gmail" ? "selected" : ""}>Gmail SMTP (App Password)</option>
              <option value="custom" ${settings.smtp_preset === "custom" ? "selected" : ""}>Custom SMTP</option>
            </select>
          </div>
          <div>
            <label class="block text-xs font-medium text-[#a1a1a6] mb-1">Sender email</label>
            <input name="smtp_username" value="${esc(settings.smtp_username)}" placeholder="you@gmail.com"
              class="w-full px-3 py-2 border border-white/10 rounded-lg text-sm bg-[#232325] text-[#ededed]" />
          </div>
          <div>
            <label class="block text-xs font-medium text-[#a1a1a6] mb-1">SMTP host</label>
            <input name="smtp_host" id="smtp-host" value="${esc(settings.smtp_host)}"
              class="w-full px-3 py-2 border border-white/10 rounded-lg text-sm bg-[#232325] text-[#ededed]" />
          </div>
          <div class="grid grid-cols-2 gap-2">
            <div>
              <label class="block text-xs font-medium text-[#a1a1a6] mb-1">Port</label>
              <input type="number" name="smtp_port" id="smtp-port" value="${settings.smtp_port}"
                class="w-full px-3 py-2 border border-white/10 rounded-lg text-sm bg-[#232325] text-[#ededed] font-mono tabular-nums" />
            </div>
            <div>
              <label class="block text-xs font-medium text-[#a1a1a6] mb-1">Security</label>
              <select name="smtp_security" id="smtp-security" class="w-full px-3 py-2 border border-white/10 rounded-lg text-sm bg-[#232325] text-[#ededed]">
                <option value="ssl" ${settings.smtp_security === "ssl" ? "selected" : ""}>SSL (465)</option>
                <option value="starttls" ${settings.smtp_security === "starttls" ? "selected" : ""}>STARTTLS (587)</option>
              </select>
            </div>
          </div>
        </div>

        <div class="grid grid-cols-3 gap-4 pt-3 border-t border-white/10">
          <div>
            <label class="block text-xs font-medium text-[#a1a1a6] mb-1">Min delay (sec)</label>
            <input type="number" name="default_min_delay_sec" value="${settings.default_min_delay_sec}" min="0"
              class="w-full px-3 py-2 border border-white/10 rounded-lg text-sm bg-[#232325] text-[#ededed] font-mono tabular-nums" />
          </div>
          <div>
            <label class="block text-xs font-medium text-[#a1a1a6] mb-1">Max delay (sec)</label>
            <input type="number" name="default_max_delay_sec" value="${settings.default_max_delay_sec}" min="0"
              class="w-full px-3 py-2 border border-white/10 rounded-lg text-sm bg-[#232325] text-[#ededed] font-mono tabular-nums" />
          </div>
          <div>
            <label class="block text-xs font-medium text-[#a1a1a6] mb-1">Daily cap</label>
            <input type="number" name="default_daily_cap" value="${settings.default_daily_cap}" min="1"
              class="w-full px-3 py-2 border border-white/10 rounded-lg text-sm bg-[#232325] text-[#ededed] font-mono tabular-nums" />
          </div>
        </div>
      </div>

      <div class="bg-[#19191b] border border-white/10 rounded-xl p-6 space-y-3">
        <h2 class="font-semibold text-sm text-[#ededed]">Custom lead fields</h2>
        <input name="custom_field_definitions" value="${esc(customFields)}"
          placeholder="Niche, Game Title, Sponsor Rate"
          class="w-full px-3 py-2 border border-white/10 rounded-lg text-sm bg-[#232325] text-[#ededed]" />
        <p class="text-xs text-[#85858b]">
          Comma-separated names. Each field appears in the Lead Editor and as a placeholder in Write Email.
        </p>
      </div>

      <div class="flex justify-end">
        <button type="submit" class="px-5 py-2 bg-[#2563eb] hover:bg-[#1d4ed8] text-white text-sm font-medium rounded-lg transition-colors">
          Save settings
        </button>
      </div>
    </form>
  `;

  document.getElementById("smtp-preset").addEventListener("change", (e) => {
    if (e.target.value === "gmail") {
      document.getElementById("smtp-host").value = "smtp.gmail.com";
      document.getElementById("smtp-port").value = "465";
      document.getElementById("smtp-security").value = "ssl";
    }
  });

  document.getElementById("settings-form").addEventListener("submit", async (e) => {
    e.preventDefault();
    const fd = new FormData(e.target);
    const customList = String(fd.get("custom_field_definitions") || "")
      .split(",")
      .map((s) => s.trim())
      .filter(Boolean);

    try {
      await api("/api/settings", {
        method: "PUT",
        body: {
          youtube_api_key: fd.get("youtube_api_key"),
          smtp_preset: fd.get("smtp_preset"),
          smtp_host: fd.get("smtp_host"),
          smtp_port: Number(fd.get("smtp_port")),
          smtp_security: fd.get("smtp_security"),
          smtp_username: fd.get("smtp_username"),
          default_min_delay_sec: Number(fd.get("default_min_delay_sec")),
          default_max_delay_sec: Number(fd.get("default_max_delay_sec")),
          default_daily_cap: Number(fd.get("default_daily_cap")),
          custom_field_definitions: customList,
        },
      });
      toast("Settings saved", "success");
    } catch (err) {
      toast(err.message, "error");
    }
  });
}
