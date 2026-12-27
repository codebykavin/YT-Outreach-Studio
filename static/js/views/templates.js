import { api, esc, toast } from "/static/js/api.js?v=3";

export async function renderTemplates(container, navigate) {
  const [templates, leads, settings] = await Promise.all([
    api("/api/templates"),
    api("/api/leads"),
    api("/api/settings"),
  ]);

  let current = templates[0] || {
    id: null,
    name: "New Outreach Email",
    subject: "Quick question about {{Video Topic | your channel}}",
    html_body: "<p>Hey {{Creator Name | there}},</p><p>I watched your video on <strong>{{Video Topic | YouTube}}</strong> and wanted to reach out.</p>",
    text_body: "",
    fallbacks: { "Creator Name": "there", "Video Topic": "your recent video" },
    include_opt_out: true,
  };
  let htmlMode = false;

  const standardTokens = [
    { label: "+ Creator Name", token: "{{Creator Name | there}}" },
    { label: "+ Video Topic", token: "{{Video Topic | your video}}" },
    { label: "+ Video Link", token: "{{Video URL}}" },
    { label: "+ Channel Link", token: "{{Channel URL}}" },
    { label: "+ Keyword", token: "{{Keyword}}" },
  ];
  const customTokens = (settings.custom_field_definitions || []).map((f) => ({
    label: `+ ${f}`,
    token: `{{${f}}}`,
  }));
  const allTokens = [...standardTokens, ...customTokens];

  container.innerHTML = `
    <div class="grid grid-cols-1 lg:grid-cols-12 gap-6">
      <!-- Left: Editor -->
      <div class="lg:col-span-7 space-y-4">
        <div class="bg-[#19191b] border border-white/10 rounded-xl p-4 flex flex-wrap items-center justify-between gap-2">
          <select id="tpl-select" class="flex-1 min-w-[180px] px-3 py-1.5 border border-white/10 rounded-lg text-sm bg-[#232325] text-[#ededed] font-medium"></select>
          <button id="tpl-new-btn" class="px-3 py-1.5 border border-white/10 rounded-lg text-xs font-medium bg-[#232325] text-[#ededed] hover:bg-[#2c2c30] transition-colors">New email</button>
          <button id="tpl-del-btn" class="px-3 py-1.5 border border-[#e5484d]/30 text-[#e5484d] rounded-lg text-xs font-medium bg-[#232325] hover:bg-[#e5484d]/10 transition-colors">Delete</button>
        </div>

        <form id="tpl-form" class="bg-[#19191b] border border-white/10 rounded-xl p-6 space-y-4">
          <div class="grid grid-cols-1 md:grid-cols-2 gap-4">
            <div>
              <label class="block text-xs font-medium text-[#a1a1a6] mb-1">Template name</label>
              <input id="tpl-name" required class="w-full px-3 py-2 border border-white/10 rounded-lg text-sm bg-[#232325] text-[#ededed]" />
            </div>
            <div>
              <label class="block text-xs font-medium text-[#a1a1a6] mb-1">Subject line</label>
              <input id="tpl-subject" required class="w-full px-3 py-2 border border-white/10 rounded-lg text-sm bg-[#232325] text-[#ededed]" />
            </div>
          </div>

          <div>
            <div class="text-xs font-medium text-[#a1a1a6] mb-2">Insert placeholder</div>
            <div class="flex flex-wrap gap-1.5">
              ${allTokens
                .map(
                  (t) =>
                    `<button type="button" class="token-chip px-2.5 py-1 bg-[#232325] hover:bg-[#2c2c30] border border-white/10 text-[#ededed] rounded text-xs font-medium transition-colors" data-token="${esc(t.token)}">${esc(t.label)}</button>`
                )
                .join("")}
            </div>
          </div>

          <div>
            <div class="flex items-center justify-between mb-1.5">
              <label class="text-xs font-medium text-[#a1a1a6]">Message</label>
              <button type="button" id="toggle-html-btn" class="text-xs text-[#60a5fa] hover:underline font-medium">
                Switch to raw HTML
              </button>
            </div>

            <div id="visual-editor-wrap" class="border border-white/10 rounded-lg overflow-hidden">
              <div class="bg-[#232325] border-b border-white/10 px-3 py-1.5 flex items-center gap-1.5 text-xs text-[#ededed]">
                <button type="button" data-cmd="bold" class="fmt-btn px-2 py-1 rounded hover:bg-white/10 font-semibold">B</button>
                <button type="button" data-cmd="italic" class="fmt-btn px-2 py-1 rounded hover:bg-white/10">I</button>
                <button type="button" data-cmd="insertUnorderedList" class="fmt-btn px-2 py-1 rounded hover:bg-white/10">List</button>
                <button type="button" id="fmt-link-btn" class="px-2 py-1 rounded hover:bg-white/10 text-[#60a5fa] font-medium">Link</button>
              </div>
              <div id="visual-editor" contenteditable="true"
                class="p-4 min-h-[220px] max-h-[360px] overflow-y-auto text-sm leading-relaxed focus:outline-none bg-[#141415] text-[#ededed]"></div>
            </div>

            <textarea id="tpl-html" rows="10"
              class="hidden w-full px-3.5 py-2.5 border border-white/10 rounded-lg text-xs font-mono bg-[#141415] text-[#ededed]"></textarea>
          </div>

          <div class="bg-[#141415] border border-white/10 rounded-lg p-3.5 space-y-2">
            <div class="text-xs font-medium text-[#ededed]">Fallback words when a field is blank</div>
            <div class="grid grid-cols-2 gap-3">
              <div>
                <label class="block text-xs text-[#a1a1a6] mb-1">Creator Name fallback</label>
                <input id="fb-creator" value="there" class="w-full px-2.5 py-1.5 border border-white/10 rounded-lg text-xs bg-[#232325] text-[#ededed]" />
              </div>
              <div>
                <label class="block text-xs text-[#a1a1a6] mb-1">Video Topic fallback</label>
                <input id="fb-topic" value="your channel" class="w-full px-2.5 py-1.5 border border-white/10 rounded-lg text-xs bg-[#232325] text-[#ededed]" />
              </div>
            </div>
          </div>

          <div class="flex flex-wrap items-center justify-between gap-3 pt-2">
            <label class="flex items-center gap-2 text-xs text-[#a1a1a6] cursor-pointer">
              <input type="checkbox" id="tpl-optout" checked />
              <span>Include opt-out line at bottom</span>
            </label>
            <div class="flex items-center gap-2">
              <button type="submit" class="px-4 py-2 bg-[#2563eb] hover:bg-[#1d4ed8] text-white text-sm font-medium rounded-lg transition-colors">
                Save email
              </button>
              <button type="button" id="go-step-4-btn" class="px-4 py-2 bg-[#232325] hover:bg-[#2c2c30] border border-white/10 text-[#ededed] text-sm font-medium rounded-lg transition-colors">
                Next: Send emails &rarr;
              </button>
            </div>
          </div>
        </form>
      </div>

      <!-- Right: Inbox Preview (White Email Canvas inside Dark Frame) -->
      <div class="lg:col-span-5">
        <div class="bg-[#19191b] border border-white/10 rounded-xl p-5 space-y-4">
          <div class="flex items-center justify-between gap-2">
            <div>
              <h2 class="font-semibold text-sm text-[#ededed]">Inbox preview</h2>
              <p class="text-xs text-[#85858b]">Rendered as the creator receives it</p>
            </div>
            <select id="preview-lead-select" class="px-2.5 py-1.5 border border-white/10 rounded-lg text-xs bg-[#232325] text-[#ededed] max-w-[180px]">
              <option value="">Sample creator</option>
              ${leads
                .slice(0, 50)
                .map((l) => `<option value="${l.id}">${esc(l.creator_name || l.email)}</option>`)
                .join("")}
            </select>
          </div>
          <div class="border border-white/10 rounded-lg overflow-hidden bg-white text-[#171717]">
            <div class="px-4 py-3 bg-[#f4f4f5] border-b border-black/10 text-xs">
              <span class="text-[#737373]">Subject:</span>
              <span id="preview-subject" class="font-medium text-[#171717] ml-1.5"></span>
            </div>
            <div id="preview-html" class="p-5 text-sm leading-relaxed overflow-auto max-h-[460px] bg-white text-[#171717]"></div>
          </div>
        </div>
      </div>
    </div>
  `;

  const visualEl = document.getElementById("visual-editor");
  const rawEl = document.getElementById("tpl-html");

  function getActiveHtml() {
    return htmlMode ? rawEl.value : visualEl.innerHTML;
  }

  function populateSelect(list) {
    const sel = document.getElementById("tpl-select");
    sel.innerHTML = list.map((t) => `<option value="${t.id}">${esc(t.name)}</option>`).join("");
    if (current.id) sel.value = String(current.id);
  }

  function loadIntoForm(tpl) {
    current = tpl;
    document.getElementById("tpl-name").value = tpl.name || "";
    document.getElementById("tpl-subject").value = tpl.subject || "";
    visualEl.innerHTML = tpl.html_body || "";
    rawEl.value = tpl.html_body || "";
    const fb = tpl.fallbacks || {};
    document.getElementById("fb-creator").value = fb["Creator Name"] || "there";
    document.getElementById("fb-topic").value = fb["Video Topic"] || "your channel";
    document.getElementById("tpl-optout").checked = tpl.include_opt_out !== false;
    refreshPreview();
  }

  async function refreshPreview() {
    const leadId = document.getElementById("preview-lead-select").value;
    try {
      const res = await api("/api/templates/preview", {
        method: "POST",
        body: {
          subject: document.getElementById("tpl-subject").value,
          html_body: getActiveHtml(),
          text_body: "",
          fallbacks: {
            "Creator Name": document.getElementById("fb-creator").value,
            "Video Topic": document.getElementById("fb-topic").value,
          },
          include_opt_out: document.getElementById("tpl-optout").checked,
          lead_id: leadId ? Number(leadId) : null,
        },
      });
      document.getElementById("preview-subject").textContent = res.subject;
      document.getElementById("preview-html").innerHTML = res.html_body;
    } catch {
      // ignore transient preview errors
    }
  }

  populateSelect(templates);
  loadIntoForm(current);

  document.getElementById("toggle-html-btn").addEventListener("click", (e) => {
    htmlMode = !htmlMode;
    if (htmlMode) {
      rawEl.value = visualEl.innerHTML;
      document.getElementById("visual-editor-wrap").classList.add("hidden");
      rawEl.classList.remove("hidden");
      e.target.textContent = "Switch to visual editor";
    } else {
      visualEl.innerHTML = rawEl.value;
      rawEl.classList.add("hidden");
      document.getElementById("visual-editor-wrap").classList.remove("hidden");
      e.target.textContent = "Switch to raw HTML";
    }
  });

  document.querySelectorAll(".fmt-btn").forEach((btn) => {
    btn.addEventListener("click", () => {
      visualEl.focus();
      document.execCommand(btn.dataset.cmd, false, null);
      refreshPreview();
    });
  });

  document.getElementById("fmt-link-btn").addEventListener("click", () => {
    const url = prompt("Enter URL");
    if (url) {
      visualEl.focus();
      document.execCommand("createLink", false, url);
      refreshPreview();
    }
  });

  document.querySelectorAll(".token-chip").forEach((chip) => {
    chip.addEventListener("click", () => {
      const token = chip.dataset.token;
      if (htmlMode) {
        const start = rawEl.selectionStart;
        rawEl.value = rawEl.value.slice(0, start) + token + rawEl.value.slice(rawEl.selectionEnd);
        rawEl.focus();
      } else {
        visualEl.focus();
        document.execCommand("insertText", false, token);
      }
      refreshPreview();
    });
  });

  visualEl.addEventListener("input", refreshPreview);
  ["tpl-subject", "tpl-html", "tpl-optout", "preview-lead-select", "fb-creator", "fb-topic"].forEach((id) => {
    document.getElementById(id).addEventListener("input", refreshPreview);
    document.getElementById(id).addEventListener("change", refreshPreview);
  });

  document.getElementById("tpl-select").addEventListener("change", async (e) => {
    const list = await api("/api/templates");
    const found = list.find((t) => t.id === Number(e.target.value));
    if (found) loadIntoForm(found);
  });

  document.getElementById("tpl-new-btn").addEventListener("click", () => {
    loadIntoForm({
      id: null,
      name: "Untitled email",
      subject: "Quick note for {{Creator Name | you}}",
      html_body: "<p>Hey {{Creator Name | there}},</p><p>I watched your video on {{Video Topic | YouTube}}.</p>",
      text_body: "",
      fallbacks: { "Creator Name": "there", "Video Topic": "your channel" },
      include_opt_out: true,
    });
  });

  document.getElementById("tpl-del-btn").addEventListener("click", async () => {
    if (!current.id) return;
    if (!confirm(`Delete "${current.name}"?`)) return;
    try {
      await api(`/api/templates/${current.id}`, { method: "DELETE" });
      toast("Template deleted", "success");
      await renderTemplates(container, navigate);
    } catch (err) {
      toast(err.message, "error");
    }
  });

  document.getElementById("tpl-form").addEventListener("submit", async (e) => {
    e.preventDefault();
    const htmlBody = getActiveHtml();
    const plainText = visualEl.innerText || "";
    const body = {
      name: document.getElementById("tpl-name").value,
      subject: document.getElementById("tpl-subject").value,
      html_body: htmlBody,
      text_body: plainText,
      fallbacks: {
        "Creator Name": document.getElementById("fb-creator").value,
        "Video Topic": document.getElementById("fb-topic").value,
      },
      include_opt_out: document.getElementById("tpl-optout").checked,
    };
    try {
      const saved = current.id
        ? await api(`/api/templates/${current.id}`, { method: "PUT", body })
        : await api("/api/templates", { method: "POST", body });
      toast("Template saved", "success");
      const list = await api("/api/templates");
      current = saved;
      populateSelect(list);
    } catch (err) {
      toast(err.message, "error");
    }
  });

  document.getElementById("go-step-4-btn").addEventListener("click", () => navigate("campaigns"));
}
