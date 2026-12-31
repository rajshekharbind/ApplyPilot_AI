(() => {
  const DEFAULT_API = "https://applypilot-ai-2nto.onrender.com";
  let apiBase = DEFAULT_API;
  let lastAnalysis = null;
  let lastMeta = null;
  let latestProfile = null;

  const $ = (sel) => document.querySelector(sel);

  function showToast(msg, kind = "") {
    const el = $("#toast");
    el.textContent = msg;
    el.className = `toast ${kind}`;
    setTimeout(() => el.classList.add("hidden"), 3400);
  }

  function escapeHtml(s) {
    return String(s ?? "")
      .replace(/&/g, "&amp;")
      .replace(/</g, "&lt;")
      .replace(/>/g, "&gt;")
      .replace(/"/g, "&quot;");
  }

  // ---- Persistent Light / Dark Theme ----
  function applyTheme(theme) {
    const t = theme === "light" ? "light" : "dark";
    document.documentElement.setAttribute("data-theme", t);
    const toggle = $("#theme-toggle");
    if (toggle) toggle.setAttribute("aria-checked", t === "dark" ? "true" : "false");
    try {
      localStorage.setItem("applypilot_theme", t);
    } catch (_) {}
    if (chrome?.storage?.local) {
      chrome.storage.local.set({ applypilot_theme: t });
    }
  }

  function initTheme() {
    let initial = "dark";
    try {
      initial = localStorage.getItem("applypilot_theme") || "dark";
    } catch (_) {}
    applyTheme(initial);
    if (chrome?.storage?.local) {
      chrome.storage.local.get(["applypilot_theme"], (res) => {
        if (res?.applypilot_theme) applyTheme(res.applypilot_theme);
      });
    }
  }

  // ---- 3D Click-to-Flip Logo ----
  const flipBtn = $("#flip-logo-btn");
  if (flipBtn) {
    flipBtn.addEventListener("click", () => {
      flipBtn.classList.toggle("is-flipped");
    });
  }

  $("#theme-toggle")?.addEventListener("click", () => {
    const cur = document.documentElement.getAttribute("data-theme") === "light" ? "light" : "dark";
    applyTheme(cur === "dark" ? "light" : "dark");
  });

  async function apiFetch(path, options = {}) {
    const res = await fetch(`${apiBase}/api/v1${path}`, options);
    if (!res.ok) {
      let msg = `API error (${res.status})`;
      try {
        const d = await res.json();
        msg = d.detail || msg;
      } catch (_) {}
      throw new Error(msg);
    }
    return res.json();
  }

  async function getActiveTab() {
    const [tab] = await chrome.tabs.query({ active: true, currentWindow: true });
    return tab;
  }

  async function ensureContentScript(tabId) {
    try {
      await chrome.scripting.executeScript({ target: { tabId }, files: ["content.js"] });
      await chrome.scripting.insertCSS({ target: { tabId }, files: ["content.css"] });
    } catch (_) {
      // Already injected or restricted chrome:// page
    }
  }

  async function sendToTab(tabId, message) {
    await ensureContentScript(tabId);
    return new Promise((resolve, reject) => {
      chrome.tabs.sendMessage(tabId, message, (resp) => {
        if (chrome.runtime.lastError) {
          reject(new Error(chrome.runtime.lastError.message));
        } else if (resp && resp.__error) {
          reject(new Error(resp.__error));
        } else {
          resolve(resp);
        }
      });
    });
  }

  function updateResumeGateUI(profile) {
    const gate = $("#resume-required-card");
    if (!gate) return;
    const hasActiveResume = Boolean(profile?.active_resume);
    gate.classList.toggle("hidden", hasActiveResume);
  }

  async function loadBackendStatus() {
    const dot = $("#status-dot");
    try {
      const profile = await apiFetch("/profile");
      latestProfile = profile;
      dot.className = "status-dot";
      const hasResume = Boolean(profile.active_resume);
      $("#conn-status").textContent = hasResume ? "Ready to assist you!" : "Upload a resume first";
      $("#resume-name").textContent = hasResume
        ? `${profile.active_resume.filename} (${profile.active_resume.version_label})`
        : "No active resume found — upload required";
      const vb = $("#verified-badge");
      vb.textContent = !hasResume ? "No Resume" : profile.is_verified ? "✓ Verified" : "Unverified";
      vb.className = hasResume && profile.is_verified ? "badge badge-green" : "badge badge-amber";
      updateResumeGateUI(profile);
      return profile;
    } catch (_) {
      latestProfile = null;
      dot.className = "status-dot err";
      $("#conn-status").textContent = "Backend unreachable";
      $("#resume-name").textContent = `Check URL in Backend (${apiBase.replace(/^https?:\/\//, "")})`;
      const vb = $("#verified-badge");
      vb.textContent = "Offline";
      vb.className = "badge badge-amber";
      $("#resume-required-card")?.classList.add("hidden");
      return null;
    }
  }

  async function runAnalyzeAndOptionallyFill(doFill) {
    const btn = $("#autofill-btn");
    const scanBtn = $("#scan-btn");
    btn.disabled = true;
    scanBtn.disabled = true;
    try {
      // Always verify active resume exists on the server BEFORE scanning/autofilling!
      const freshProfile = await loadBackendStatus();
      if (!freshProfile) {
        showToast("Cannot reach backend. Check Backend URL settings.", "err");
        return;
      }
      if (!freshProfile.active_resume) {
        $("#job-meta-card")?.classList.add("hidden");
        $("#fields-section")?.classList.add("hidden");
        $("#resume-required-card")?.classList.remove("hidden");
        showToast("Please upload an active resume first before autofilling.", "err");
        return;
      }

      const tab = await getActiveTab();
      if (!tab || !tab.id) throw new Error("No active browser tab found.");
      if ((tab.url || "").startsWith("chrome://") || (tab.url || "").startsWith("edge://")) {
        throw new Error("Open a job application webpage first.");
      }

      const scan = await sendToTab(tab.id, { type: "APPLYPILOT_SCAN" });
      if (!scan || !scan.fields?.length) {
        showToast("No fillable form fields found on this page.", "err");
        return;
      }

      lastMeta = scan.meta;
      const analysis = await apiFetch("/forms/analyze", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          url: scan.meta.url,
          page_title: scan.meta.page_title,
          company: scan.meta.company,
          job_title: scan.meta.job_title,
          fields: scan.fields,
        }),
      });
      lastAnalysis = analysis;

      if (doFill) {
        const res = await sendToTab(tab.id, {
          type: "APPLYPILOT_APPLY_PLAN",
          actions: analysis.fields,
        });
        const filledNow = res?.filledCount ?? 0;
        let logged = false;
        if (filledNow > 0) {
          logged = await saveApplication(true);
        }
        showToast(
          logged
            ? `Autofilled ${filledNow} field(s) & logged to Activity Logs!`
            : `Autofilled ${filledNow} field(s)! Review amber missing fields.`,
          "ok"
        );
      } else {
        showToast(`Scanned ${analysis.total_fields} fields (${analysis.readiness_score}% ready).`, "ok");
      }

      renderAnalysis(analysis, tab.id);
    } catch (err) {
      showToast(err.message, "err");
    } finally {
      btn.disabled = false;
      scanBtn.disabled = false;
    }
  }

  function renderAnalysis(a, tabId) {
    $("#job-meta-card").classList.remove("hidden");
    $("#fields-section").classList.remove("hidden");

    $("#readiness-text").textContent = `${a.readiness_score}%`;
    $("#readiness-fill").style.width = `${a.readiness_score}%`;

    $("#job-title").textContent = a.job_title || "Job Application Form";
    $("#job-company").textContent = a.company || a.url;
    $("#platform-badge").textContent = a.platform;
    $("#counts-strip").innerHTML = `
      <span class="ok">✓ ${a.matched_count + a.already_filled_count} filled</span>
      <span class="miss">? ${a.missing_count + a.uncertain_count} missing</span>
      <span>📎 ${a.file_upload_count} file</span>
    `;

    const iconFor = (st) => {
      if (st === "fill" || st === "already_filled") return "✓";
      if (st === "missing" || st === "uncertain") return "?";
      if (st === "file_upload") return "📎";
      return "—";
    };

    const listEl = $("#fields-list");
    listEl.innerHTML = a.fields
      .map((f) => {
        const needsInput = f.status === "missing" || f.status === "uncertain";
        const optionsHtml = f.suggested_options?.length
          ? `<select data-ans="${f.field_id}"><option value="">Choose option...</option>${f.suggested_options
              .map((o) => `<option value="${escapeHtml(o)}">${escapeHtml(o)}</option>`)
              .join("")}</select>`
          : `<input type="text" data-ans="${f.field_id}" placeholder="Enter answer..." value="${escapeHtml(f.value || "")}" />`;

        return `
        <div class="field-card st-${f.status}" data-card="${f.field_id}">
          <div class="fc-top" data-focus="${f.field_id}">
            <div class="fc-label">${escapeHtml(f.label)} ${f.required ? `<span class="fc-req">*</span>` : ""}</div>
            <div class="fc-icon">${iconFor(f.status)}</div>
          </div>
          ${f.value && f.status === "fill" ? `<div class="fc-val">${escapeHtml(f.value.length > 90 ? f.value.slice(0, 90) + "..." : f.value)}</div>` : ""}
          <div class="fc-reason">${escapeHtml(f.warning || f.reason)}</div>
          ${
            needsInput
              ? `<div class="inline-answer">
                  ${optionsHtml}
                  <div class="inline-row">
                    <label class="save-chk"><input type="checkbox" data-save="${f.field_id}" checked /> Save to profile</label>
                    <button class="btn-fill" data-fill="${f.field_id}" type="button">Fill</button>
                  </div>
                </div>`
              : ""
          }
        </div>`;
      })
      .join("");

    listEl.querySelectorAll("[data-focus]").forEach((el) => {
      el.addEventListener("click", () => {
        sendToTab(tabId, { type: "APPLYPILOT_FOCUS_FIELD", fieldId: el.dataset.focus }).catch(() => {});
      });
    });

    // Inline fill & optional save to profile / custom answers
    listEl.querySelectorAll("button[data-fill]").forEach((btn) => {
      btn.addEventListener("click", async () => {
        const fid = btn.dataset.fill;
        const field = a.fields.find((x) => x.field_id === fid);
        const inp = listEl.querySelector(`[data-ans="${fid}"]`);
        const val = (inp?.value || "").trim();
        if (!val) return showToast("Select or enter a value first.", "err");

        btn.disabled = true;
        btn.textContent = "Saving...";
        try {
          const fillRes = await sendToTab(tabId, {
            type: "APPLYPILOT_FILL_ONE",
            fieldId: fid,
            value: val,
            optionValue: val,
          });
          if (fillRes && fillRes.ok === false) {
            throw new Error(fillRes.reason || "Could not fill field on page.");
          }

          const shouldSave = listEl.querySelector(`[data-save="${fid}"]`)?.checked;
          if (shouldSave && field) {
            if (field.profile_key && !field.profile_key.startsWith("custom:") && !field.profile_key.startsWith("resume.")) {
              await apiFetch("/profile", {
                method: "PATCH",
                headers: { "Content-Type": "application/json" },
                body: JSON.stringify({ updates: { [field.profile_key]: val } }),
              });
            } else {
              await apiFetch("/profile/custom-answers", {
                method: "POST",
                headers: { "Content-Type": "application/json" },
                body: JSON.stringify({ question_text: field.label, answer_text: val }),
              });
            }
            showToast("Filled & saved to profile for future jobs!", "ok");
          } else {
            showToast("Field filled on page!", "ok");
          }

          // Update card state & live readiness counts immediately!
          if (field) {
            if (field.status === "missing") a.missing_count = Math.max(0, a.missing_count - 1);
            if (field.status === "uncertain") a.uncertain_count = Math.max(0, a.uncertain_count - 1);
            field.status = "fill";
            field.value = val;
            a.matched_count += 1;

            const fillable = a.fields.filter((x) => x.status !== "skip_sensitive" && x.status !== "file_upload").length;
            const ready = a.matched_count + a.already_filled_count;
            a.readiness_score = fillable ? Math.round((ready / fillable) * 100) : 100;
            $("#readiness-text").textContent = `${a.readiness_score}%`;
            $("#readiness-fill").style.width = `${a.readiness_score}%`;
            $("#counts-strip").innerHTML = `
              <span class="ok">✓ ${ready} filled</span>
              <span class="miss">? ${a.missing_count + a.uncertain_count} missing</span>
              <span>📎 ${a.file_upload_count} file</span>
            `;
          }

          const card = listEl.querySelector(`[data-card="${fid}"]`);
          if (card) {
            card.className = "field-card st-fill";
            const iconEl = card.querySelector(".fc-icon");
            if (iconEl) iconEl.textContent = "✓";
            const reasonEl = card.querySelector(".fc-reason");
            if (reasonEl) {
              reasonEl.textContent = shouldSave
                ? "Saved to your profile — will autofill on future jobs."
                : "Filled on this page.";
            }
            const inlineEl = card.querySelector(".inline-answer");
            if (inlineEl) {
              const valDiv = document.createElement("div");
              valDiv.className = "fc-val";
              valDiv.textContent = val.length > 90 ? `${val.slice(0, 90)}...` : val;
              inlineEl.replaceWith(valDiv);
            }
          }
          // Refresh application draft log silently if we already analyzed
          saveApplication(true).catch(() => {});
        } catch (err) {
          btn.disabled = false;
          btn.textContent = "Fill";
          showToast(err.message, "err");
        }
      });
    });
  }

  async function saveApplication(silent = false) {
    if (!lastAnalysis) {
      if (!silent) showToast("Analyze a form first.", "err");
      return false;
    }
    const answers = {};
    lastAnalysis.fields.forEach((f) => {
      if (f.value) answers[f.label] = f.value;
    });
    try {
      await apiFetch("/applications", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          job_title: lastAnalysis.job_title,
          company: lastAnalysis.company,
          job_url: lastAnalysis.url,
          platform: lastAnalysis.platform,
          status: "draft_autofilled",
          fields_total: lastAnalysis.total_fields,
          fields_filled: lastAnalysis.matched_count + lastAnalysis.already_filled_count,
          fields_missing: lastAnalysis.missing_count + lastAnalysis.uncertain_count,
          answers,
        }),
      });
      if (!silent) showToast("Application saved to Activity Logs!", "ok");
      return true;
    } catch (err) {
      if (!silent) showToast(err.message, "err");
      return false;
    }
  }

  // Action Tiles & Navigation
  $("#autofill-btn").addEventListener("click", () => runAnalyzeAndOptionallyFill(true));
  $("#scan-btn").addEventListener("click", () => runAnalyzeAndOptionallyFill(false));
  $("#manage-profile-btn").addEventListener("click", () => chrome.tabs.create({ url: `${apiBase}/#review` }));
  $("#activity-logs-btn").addEventListener("click", () => chrome.tabs.create({ url: `${apiBase}/#applications` }));
  $("#open-dash-strip").addEventListener("click", () => chrome.tabs.create({ url: apiBase }));
  $("#save-app-btn").addEventListener("click", () => saveApplication(false));
  $("#gate-upload-btn")?.addEventListener("click", () => chrome.tabs.create({ url: `${apiBase}/#upload` }));
  $("#gate-recheck-btn")?.addEventListener("click", async () => {
    const p = await loadBackendStatus();
    if (p?.active_resume) {
      showToast(`Active resume found: ${p.active_resume.filename}!`, "ok");
    } else if (p) {
      showToast("Still no active resume — please upload one first.", "err");
    }
  });

  $("#save-url-btn").addEventListener("click", async () => {
    const val = $("#api-url-input").value.trim().replace(/\/+$/, "");
    if (!val) return;
    apiBase = val;
    await chrome.storage.local.set({ applypilot_api_url: apiBase });
    showToast("Backend URL saved!", "ok");
    await loadBackendStatus();
  });

  // Boot
  initTheme();
  chrome.storage.local.get(["applypilot_api_url"], (res) => {
    const saved = (res?.applypilot_api_url || "").trim();
    apiBase = saved || DEFAULT_API;
    $("#api-url-input").value = apiBase;
    loadBackendStatus();
  });
})();
