(() => {
  const API = "/api/v1";
  let state = {
    resumes: [],
    profileResponse: null,
    currentResumeId: null,
    currentExtraction: null,
    workingProfile: null,
  };

  const $ = (sel) => document.querySelector(sel);
  const $$ = (sel) => Array.from(document.querySelectorAll(sel));

  function toast(msg, kind = "info") {
    const el = $("#toast");
    el.textContent = msg;
    el.className = `toast ${kind}`;
    setTimeout(() => el.classList.add("hidden"), 3400);
  }

  async function apiFetch(path, options = {}) {
    const res = await fetch(`${API}${path}`, options);
    if (!res.ok) {
      let detail = `Request failed (${res.status})`;
      try {
        const j = await res.json();
        detail = j.detail || detail;
      } catch (_) {}
      throw new Error(detail);
    }
    if (res.status === 204) return null;
    return res.json();
  }

  function escapeHtml(str) {
    return String(str ?? "")
      .replace(/&/g, "&amp;")
      .replace(/</g, "&lt;")
      .replace(/>/g, "&gt;")
      .replace(/"/g, "&quot;");
  }

  // ---- Navigation ----
  const titles = {
    home: ["ApplyPilot AI", "Upload once. Extract everything. Autofill intelligently."],
    upload: ["Upload Resume", "Upload once. Extract everything. Verify once. Autofill everywhere."],
    review: ["Review & Verify Profile", "Compare your original resume side-by-side and confirm structured data."],
    missing: ["Missing Info & Custom Q&A", "Non-resume details are never guessed — answer once and reuse on every job."],
    applications: ["Tracked Applications", "Review every job form autofilled by your ApplyPilot extension."],
  };

  function switchTab(tab) {
    $$(".nav-item").forEach((b) => b.classList.toggle("active", b.dataset.tab === tab));
    $$(".tab-panel").forEach((p) => p.classList.toggle("active", p.id === `tab-${tab}`));
    const [t, s] = titles[tab] || titles.home;
    $("#page-title").textContent = t;
    $("#page-subtitle").textContent = s;
    if (tab === "applications") loadApplications();
    if (tab === "missing") loadProfile();
  }

  $$(".nav-item").forEach((btn) => {
    btn.addEventListener("click", () => switchTab(btn.dataset.tab));
  });

  $$(".pane-tab").forEach((btn) => {
    btn.addEventListener("click", () => {
      const target = btn.dataset.left;
      $$(".pane-tab").forEach((b) => b.classList.toggle("active", b === btn));
      $$(".left-view").forEach((v) => v.classList.toggle("active", v.id === `left-${target}`));
    });
  });

  // ---- Top status pills ----
  function updateHeaderStatus() {
    const pr = state.profileResponse;
    if (!pr) return;
    const active = pr.active_resume;
    $("#active-resume-pill").textContent = active
      ? `Active: ${active.filename} (${active.version_label})`
      : "No active resume";
    $("#active-resume-pill").className = active ? "pill pill-blue" : "pill pill-muted";

    $("#verified-pill").textContent = pr.is_verified ? "✓ Verified Profile" : "Needs Verification";
    $("#verified-pill").className = pr.is_verified ? "pill pill-green" : "pill pill-amber";

    const score = pr.completeness?.score ?? 0;
    $("#completeness-pill").textContent = `${score}% Complete`;

    const missingCount = pr.completeness?.missing_fields?.length ?? 0;
    const badge = $("#nav-missing-badge");
    badge.textContent = String(missingCount);
    badge.classList.toggle("hidden", missingCount === 0);
  }

  // ---- Load Resumes ----
  async function loadResumes() {
    state.resumes = await apiFetch("/resumes");
    const container = $("#resumes-list");
    if (!state.resumes.length) {
      container.innerHTML = `<p class="empty-state">No resumes uploaded yet. Upload your first PDF or DOCX above.</p>`;
      return;
    }
    container.innerHTML = state.resumes
      .map(
        (r) => `
      <div class="resume-row ${r.is_active ? "active-row" : ""}">
        <div>
          <div class="resume-title">
            <span>${escapeHtml(r.filename)}</span>
            <span class="pill pill-muted">${escapeHtml(r.version_label)}</span>
            ${r.is_active ? `<span class="pill pill-green">Active</span>` : ""}
            <span class="pill ${r.extraction_status === "confirmed" ? "pill-green" : "pill-blue"}">${escapeHtml(r.extraction_status)}</span>
          </div>
          <div class="resume-meta">${Math.round(r.file_size / 1024)} KB · ${escapeHtml(r.file_ext.toUpperCase())} · Parser: ${escapeHtml(r.parser_used || "pending")}</div>
        </div>
        <div class="resume-btns">
          <button class="btn btn-primary btn-sm" data-action="review" data-id="${r.id}">Review & Extract</button>
          ${!r.is_active ? `<button class="btn btn-ghost btn-sm" data-action="activate" data-id="${r.id}">Set Active</button>` : ""}
          <button class="btn btn-danger btn-sm" data-action="delete" data-id="${r.id}">Delete</button>
        </div>
      </div>`
      )
      .join("");

    container.querySelectorAll("button[data-action]").forEach((btn) => {
      btn.addEventListener("click", async () => {
        const id = btn.dataset.id;
        const action = btn.dataset.action;
        try {
          if (action === "review") {
            await openResumeReview(id);
          } else if (action === "activate") {
            await apiFetch(`/resumes/${id}/activate`, { method: "PATCH" });
            toast("Active resume updated!", "success");
            await loadResumes();
            await loadProfile();
          } else if (action === "delete") {
            if (!confirm("Delete this resume version?")) return;
            await apiFetch(`/resumes/${id}`, { method: "DELETE" });
            toast("Resume deleted.");
            await loadResumes();
            await loadProfile();
          }
        } catch (err) {
          toast(err.message, "error");
        }
      });
    });
  }

  // ---- Upload Flow ----
  const dropzone = $("#dropzone");
  const fileInput = $("#file-input");

  $("#browse-btn").addEventListener("click", (e) => {
    e.stopPropagation();
    fileInput.click();
  });
  dropzone.addEventListener("click", () => fileInput.click());
  dropzone.addEventListener("dragover", (e) => {
    e.preventDefault();
    dropzone.classList.add("dragover");
  });
  dropzone.addEventListener("dragleave", () => dropzone.classList.remove("dragover"));
  dropzone.addEventListener("drop", (e) => {
    e.preventDefault();
    dropzone.classList.remove("dragover");
    const file = e.dataTransfer.files?.[0];
    if (file) handleUpload(file);
  });
  fileInput.addEventListener("change", () => {
    const file = fileInput.files?.[0];
    if (file) handleUpload(file);
    fileInput.value = "";
  });

  async function handleUpload(file) {
    const prog = $("#upload-progress");
    const progText = $("#upload-progress-text");
    prog.classList.remove("hidden");
    progText.textContent = `Uploading "${file.name}" & running Resume Intelligence...`;

    try {
      const formData = new FormData();
      formData.append("file", file);
      const uploaded = await apiFetch("/resumes/upload?auto_extract=true", {
        method: "POST",
        body: formData,
      });
      toast(`Extracted "${uploaded.filename}"! Please review & confirm.`, "success");
      await loadResumes();
      await openResumeReview(uploaded.id);
    } catch (err) {
      toast(err.message, "error");
    } finally {
      prog.classList.add("hidden");
    }
  }

  // ---- Open Review Workbench ----
  async function openResumeReview(resumeId) {
    state.currentResumeId = resumeId;
    switchTab("review");
    const data = await apiFetch(`/resumes/${resumeId}/extraction`);
    state.currentExtraction = data;
    state.workingProfile = structuredClone(data.extracted_profile);
    renderExtractionWorkbench(data);
  }

  function renderExtractionWorkbench(data) {
    const r = data.resume;
    $("#review-confidence").textContent = `Confidence: ${data.validation.confidence_score}%`;
    $("#review-parser").textContent = `Parser: ${r.parser_used || "unknown"} · ${data.validation.extractor_engine}`;
    $("#review-resume-name").textContent = `${r.filename} (${r.version_label})`;

    // Warnings
    const warnBox = $("#validation-warnings");
    if (data.validation.warnings?.length) {
      warnBox.innerHTML = `<strong>Review notes:</strong><ul>${data.validation.warnings
        .map((w) => `<li>${escapeHtml(w)}</li>`)
        .join("")}</ul>`;
      warnBox.classList.remove("hidden");
    } else {
      warnBox.classList.add("hidden");
    }

    // Left panel: original file preview
    const iframe = $("#resume-iframe");
    const docxNote = $("#docx-preview-note");
    if (r.file_ext.toLowerCase() === ".pdf") {
      iframe.src = `/api/v1/resumes/${r.id}/file`;
      iframe.classList.remove("hidden");
      docxNote.classList.add("hidden");
    } else {
      iframe.src = "about:blank";
      iframe.classList.add("hidden");
      docxNote.classList.remove("hidden");
    }

    // Left panel: parsed sections
    const secHtml = Object.entries(data.sections || {})
      .map(
        ([k, v]) => `<div class="section-card"><h5>${escapeHtml(k)}</h5><pre>${escapeHtml(v)}</pre></div>`
      )
      .join("");
    const linksHtml = data.links_found?.length
      ? `<div class="section-card"><h5>Embedded Links Detected (${data.links_found.length})</h5><div class="detected-links-list">${data.links_found
          .map((lnk) => {
            const safe = /^https?:\/\//i.test(lnk) ? lnk : `https://${lnk}`;
            return `<a class="detected-link" href="${escapeHtml(safe)}" target="_blank" rel="noopener noreferrer">${escapeHtml(lnk)} ↗</a>`;
          })
          .join("")}</div></div>`
      : "";
    $("#left-sections").innerHTML = secHtml + linksHtml || `<p class="empty-state">No sections detected.</p>`;
    $("#raw-text-box").textContent = data.raw_text || "";
    $("#restore-resume-btn")?.classList.add("hidden");
    $("#reextract-btn")?.classList.remove("hidden");

    populateProfileEditor(state.workingProfile);
  }

  function populateProfileEditor(p) {
    if (!p) return;
    $("#p-full_name").value = p.personal.full_name || "";
    $("#p-email").value = p.personal.email || "";
    $("#p-phone").value = p.personal.phone || "";
    $("#p-location").value = p.personal.location || "";
    $("#p-city").value = p.personal.city || "";
    $("#p-state").value = p.personal.state || "";

    $("#pr-headline").value = p.professional.headline || "";
    $("#pr-experience_level").value = p.professional.experience_level || "";
    $("#pr-summary").value = p.professional.summary || "";

    $("#lk-linkedin").value = p.profiles.linkedin || "";
    $("#lk-github").value = p.profiles.github || "";
    $("#lk-portfolio").value = p.profiles.portfolio || "";
    $("#lk-leetcode").value = p.profiles.leetcode || "";
    $("#lk-codeforces").value = p.profiles.codeforces || "";
    $("#lk-codechef").value = p.profiles.codechef || "";
    syncAllProfileLinkAnchors();

    $("#sk-languages").value = (p.skills.languages || []).join(", ");
    $("#sk-frameworks").value = (p.skills.frameworks || []).join(", ");
    $("#sk-databases").value = (p.skills.databases || []).join(", ");
    $("#sk-tools").value = [...(p.skills.tools || []), ...(p.skills.cloud_devops || [])].join(", ");

    renderSkillsChips(p.skills.all || []);
    renderRepeatList("edu-list", p.education || [], "education");
    renderRepeatList("exp-list", p.experience || [], "experience");
    renderRepeatList("proj-list", p.projects || [], "projects");
    renderRepeatList("cert-list", p.certifications || [], "certifications");
    renderRepeatList("ach-list", p.achievements || [], "achievements");
  }

  function renderSkillsChips(all) {
    $("#skills-chip-preview").innerHTML = (all || [])
      .slice(0, 32)
      .map((s) => `<span class="chip">${escapeHtml(s)}</span>`)
      .join("");
  }

  function renderRepeatList(containerId, items, kind) {
    const el = $(`#${containerId}`);
    if (!items.length) {
      el.innerHTML = `<p class="muted-text" style="padding:4px 0">No entries yet. Click "+ Add" to add one.</p>`;
      return;
    }
    el.innerHTML = items
      .map((item, idx) => {
        if (kind === "education") {
          return `<div class="repeat-item" data-kind="${kind}" data-idx="${idx}">
            <div class="repeat-item-head"><span>Education #${idx + 1}</span><button type="button" class="btn btn-danger btn-sm" data-remove="${kind}:${idx}">Remove</button></div>
            <div class="grid-2">
              <label class="field">Institution<input data-f="institution" value="${escapeHtml(item.institution)}" /></label>
              <label class="field">Degree<input data-f="degree" value="${escapeHtml(item.degree)}" /></label>
              <label class="field">Branch / Major<input data-f="branch" value="${escapeHtml(item.branch)}" /></label>
              <label class="field">CGPA / Score<input data-f="cgpa_or_score" value="${escapeHtml(item.cgpa_or_score)}" /></label>
              <label class="field">Start Year<input data-f="start_year" value="${escapeHtml(item.start_year)}" /></label>
              <label class="field">End / Graduation Year<input data-f="end_year" value="${escapeHtml(item.end_year)}" /></label>
            </div>
          </div>`;
        }
        if (kind === "experience") {
          return `<div class="repeat-item" data-kind="${kind}" data-idx="${idx}">
            <div class="repeat-item-head"><span>Experience #${idx + 1}</span><button type="button" class="btn btn-danger btn-sm" data-remove="${kind}:${idx}">Remove</button></div>
            <div class="grid-2">
              <label class="field">Company<input data-f="company" value="${escapeHtml(item.company)}" /></label>
              <label class="field">Designation<input data-f="designation" value="${escapeHtml(item.designation)}" /></label>
              <label class="field">Start Date<input data-f="start_date" value="${escapeHtml(item.start_date)}" /></label>
              <label class="field">End Date<input data-f="end_date" value="${escapeHtml(item.end_date)}" /></label>
            </div>
            <label class="field" style="margin-top:8px">Responsibilities (one per line)<textarea rows="2" data-f="responsibilities">${escapeHtml((item.responsibilities || []).join("\n"))}</textarea></label>
          </div>`;
        }
        if (kind === "projects") {
          const pUrl = normalizeHref(item.url);
          return `<div class="repeat-item" data-kind="${kind}" data-idx="${idx}">
            <div class="repeat-item-head"><span>Project #${idx + 1}</span><button type="button" class="btn btn-danger btn-sm" data-remove="${kind}:${idx}">Remove</button></div>
            <div class="grid-2">
              <label class="field">Project Name<input data-f="name" value="${escapeHtml(item.name)}" /></label>
              <div class="field"><label>URL</label><div class="input-with-link"><input data-f="url" value="${escapeHtml(item.url)}" /><a class="open-url-btn ${pUrl ? "" : "is-disabled"}" href="${escapeHtml(pUrl || "#")}" target="_blank" rel="noopener noreferrer" data-dynamic-open="true" title="Open project URL">↗</a></div></div>
            </div>
            <label class="field" style="margin-top:8px">Technologies (comma-separated)<input data-f="technologies" value="${escapeHtml((item.technologies || []).join(", "))}" /></label>
            <label class="field" style="margin-top:8px">Description<textarea rows="2" data-f="description">${escapeHtml(item.description)}</textarea></label>
          </div>`;
        }
        if (kind === "certifications") {
          const cUrl = normalizeHref(item.credential_url);
          return `<div class="repeat-item" data-kind="${kind}" data-idx="${idx}">
            <div class="repeat-item-head"><span>Certification #${idx + 1}</span><button type="button" class="btn btn-danger btn-sm" data-remove="${kind}:${idx}">Remove</button></div>
            <div class="grid-2">
              <label class="field">Certificate Name<input data-f="name" value="${escapeHtml(item.name)}" /></label>
              <label class="field">Issuer<input data-f="issuer" value="${escapeHtml(item.issuer)}" /></label>
              <label class="field">Issue Date<input data-f="issue_date" value="${escapeHtml(item.issue_date)}" /></label>
              <div class="field"><label>URL</label><div class="input-with-link"><input data-f="credential_url" value="${escapeHtml(item.credential_url)}" /><a class="open-url-btn ${cUrl ? "" : "is-disabled"}" href="${escapeHtml(cUrl || "#")}" target="_blank" rel="noopener noreferrer" data-dynamic-open="true" title="Open certificate URL">↗</a></div></div>
            </div>
          </div>`;
        }
        return `<div class="repeat-item" data-kind="${kind}" data-idx="${idx}">
          <div class="repeat-item-head"><span>Achievement #${idx + 1}</span><button type="button" class="btn btn-danger btn-sm" data-remove="${kind}:${idx}">Remove</button></div>
          <div class="grid-2">
            <label class="field">Title<input data-f="title" value="${escapeHtml(item.title)}" /></label>
            <label class="field">Year / Date<input data-f="date" value="${escapeHtml(item.date)}" /></label>
          </div>
          <label class="field" style="margin-top:8px">Description<input data-f="description" value="${escapeHtml(item.description)}" /></label>
        </div>`;
      })
      .join("");

    el.querySelectorAll("button[data-remove]").forEach((btn) => {
      btn.addEventListener("click", () => {
        syncEditorIntoWorkingProfile();
        const [k, i] = btn.dataset.remove.split(":");
        state.workingProfile[k].splice(Number(i), 1);
        renderRepeatList(containerId, state.workingProfile[k], k);
      });
    });
  }

  function splitCSV(val) {
    const out = [];
    let buf = "";
    let depth = 0;
    for (const ch of String(val || "")) {
      if (ch === "(") {
        depth++;
        buf += ch;
      } else if (ch === ")") {
        depth = Math.max(0, depth - 1);
        buf += ch;
      } else if (ch === "," && depth === 0) {
        const s = buf.trim();
        if (s) out.push(s);
        buf = "";
      } else {
        buf += ch;
      }
    }
    const tail = buf.trim();
    if (tail) out.push(tail);
    return out;
  }

  function syncEditorIntoWorkingProfile() {
    const p = state.workingProfile || {
      personal: {}, professional: {}, education: [], experience: [],
      skills: {}, projects: [], certifications: [], achievements: [], profiles: {}, additional: {},
    };
    p.personal.full_name = $("#p-full_name").value.trim();
    p.personal.email = $("#p-email").value.trim();
    p.personal.phone = $("#p-phone").value.trim();
    p.personal.location = $("#p-location").value.trim();
    p.personal.city = $("#p-city").value.trim();
    p.personal.state = $("#p-state").value.trim();

    p.professional.headline = $("#pr-headline").value.trim();
    p.professional.experience_level = $("#pr-experience_level").value;
    p.professional.summary = $("#pr-summary").value.trim();

    p.profiles.linkedin = $("#lk-linkedin").value.trim();
    p.profiles.github = $("#lk-github").value.trim();
    p.profiles.portfolio = $("#lk-portfolio").value.trim();
    p.profiles.leetcode = $("#lk-leetcode").value.trim();
    p.profiles.codeforces = $("#lk-codeforces").value.trim();
    p.profiles.codechef = $("#lk-codechef").value.trim();

    p.skills.languages = splitCSV($("#sk-languages").value);
    p.skills.frameworks = splitCSV($("#sk-frameworks").value);
    p.skills.databases = splitCSV($("#sk-databases").value);
    p.skills.tools = splitCSV($("#sk-tools").value);
    p.skills.cloud_devops = []; // Merged into tools field in editor UI
    p.skills.all = Array.from(new Set([
      ...p.skills.languages,
      ...p.skills.frameworks,
      ...p.skills.databases,
      ...p.skills.tools,
      ...(p.skills.core_cs || []),
      ...(p.skills.soft_skills || []),
      ...(p.skills.other || []),
    ]));

    ["education", "experience", "projects", "certifications", "achievements"].forEach((kind) => {
      const nodes = $$(`.repeat-item[data-kind="${kind}"]`);
      p[kind] = nodes.map((node) => {
        const obj = {};
        node.querySelectorAll("[data-f]").forEach((inp) => {
          const f = inp.dataset.f;
          if (f === "responsibilities") {
            obj[f] = inp.value.split("\n").map((s) => s.trim()).filter(Boolean);
          } else if (f === "technologies") {
            obj[f] = splitCSV(inp.value);
          } else {
            obj[f] = inp.value.trim();
          }
        });
        return obj;
      });
    });

    state.workingProfile = p;
    return p;
  }

  // Add repeat item buttons
  [
    ["add-edu-btn", "education", "edu-list", { institution: "", degree: "", branch: "", cgpa_or_score: "", start_year: "", end_year: "" }],
    ["add-exp-btn", "experience", "exp-list", { company: "", designation: "", start_date: "", end_date: "", responsibilities: [] }],
    ["add-proj-btn", "projects", "proj-list", { name: "", description: "", technologies: [], url: "" }],
    ["add-cert-btn", "certifications", "cert-list", { name: "", issuer: "", issue_date: "", credential_url: "" }],
    ["add-ach-btn", "achievements", "ach-list", { title: "", description: "", date: "" }],
  ].forEach(([btnId, kind, listId, blank]) => {
    $(`#${btnId}`).addEventListener("click", () => {
      syncEditorIntoWorkingProfile();
      state.workingProfile[kind].push({ ...blank });
      renderRepeatList(listId, state.workingProfile[kind], kind);
    });
  });

  $("#reextract-btn").addEventListener("click", async () => {
    if (!state.currentResumeId) return toast("Upload or select a resume first.", "error");
    try {
      const data = await apiFetch(`/resumes/${state.currentResumeId}/extract`, { method: "POST" });
      state.currentExtraction = data;
      state.workingProfile = structuredClone(data.extracted_profile);
      renderExtractionWorkbench(data);
      toast("Re-extraction complete!", "success");
    } catch (err) {
      toast(err.message, "error");
    }
  });

  $("#confirm-profile-btn").addEventListener("click", async () => {
    try {
      const profile = syncEditorIntoWorkingProfile();
      const updated = await apiFetch("/profile/confirm", {
        method: "PATCH",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          resume_id: state.currentResumeId,
          profile,
          confirm: true,
        }),
      });
      state.profileResponse = updated;
      state.workingProfile = structuredClone(updated.profile);
      updateHeaderStatus();
      renderMissingSection(updated);
      await loadResumes();
      toast("Profile verified and saved! Ready for Chrome autofill.", "success");
    } catch (err) {
      toast(err.message, "error");
    }
  });

  // ---- Profile & Missing Info ----
  async function loadProfile() {
    const pr = await apiFetch("/profile");
    state.profileResponse = pr;
    if (!state.workingProfile) {
      state.workingProfile = structuredClone(pr.profile);
      populateProfileEditor(state.workingProfile);
    }
    updateHeaderStatus();
    renderMissingSection(pr);
  }

  function renderMissingSection(pr) {
    const ad = pr.profile.additional || {};
    $("#ad-work_authorization").value = ad.work_authorization || "";
    $("#ad-requires_sponsorship").value = ad.requires_sponsorship || "";
    $("#ad-notice_period").value = ad.notice_period || "";
    $("#ad-expected_salary").value = ad.expected_salary || "";
    $("#ad-current_salary").value = ad.current_salary || "";
    $("#ad-willing_to_relocate").value = ad.willing_to_relocate || "";
    $("#ad-preferred_locations").value = ad.preferred_locations || "";
    $("#ad-date_of_birth").value = ad.date_of_birth || "";
    $("#ad-languages_spoken").value = ad.languages_spoken || "";

    const missing = pr.completeness?.missing_fields || [];
    $("#missing-summary-text").textContent = `${pr.completeness.filled_count} / ${pr.completeness.total_tracked} tracked fields complete`;
    $("#missing-alerts-list").innerHTML = missing.length
      ? missing
          .map(
            (m) => `<div class="missing-card"><strong>${escapeHtml(m.label)}</strong> · <span class="muted-text">${escapeHtml(m.category)}</span><p>${escapeHtml(m.reason)}</p></div>`
          )
          .join("")
      : `<p class="empty-state" style="grid-column:1/-1;color:#6ee7b7">All tracked fields are complete! You are 100% ready for autofill.</p>`;

    const qas = pr.custom_answers || [];
    $("#custom-qa-list").innerHTML = qas.length
      ? qas
          .map(
            (q) => `<div class="qa-item">
              <div><strong>${escapeHtml(q.question_text)}</strong><span>${escapeHtml(q.answer_text)}</span></div>
              <button class="btn btn-danger btn-sm" data-del-qa="${q.id}" type="button">Delete</button>
            </div>`
          )
          .join("")
      : `<p class="empty-state">No custom answers saved yet. Add answers above or save them directly from the Chrome extension.</p>`;

    $$("#custom-qa-list button[data-del-qa]").forEach((btn) => {
      btn.addEventListener("click", async () => {
        await apiFetch(`/profile/custom-answers/${btn.dataset.delQa}`, { method: "DELETE" });
        toast("Custom answer removed.");
        await loadProfile();
      });
    });
  }

  $("#save-additional-btn").addEventListener("click", async () => {
    try {
      const updates = {
        "additional.work_authorization": $("#ad-work_authorization").value,
        "additional.requires_sponsorship": $("#ad-requires_sponsorship").value,
        "additional.notice_period": $("#ad-notice_period").value,
        "additional.expected_salary": $("#ad-expected_salary").value.trim(),
        "additional.current_salary": $("#ad-current_salary").value.trim(),
        "additional.willing_to_relocate": $("#ad-willing_to_relocate").value,
        "additional.preferred_locations": $("#ad-preferred_locations").value.trim(),
        "additional.date_of_birth": $("#ad-date_of_birth").value,
        "additional.languages_spoken": $("#ad-languages_spoken").value.trim(),
      };
      const pr = await apiFetch("/profile", {
        method: "PATCH",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ updates }),
      });
      state.profileResponse = pr;
      state.workingProfile = structuredClone(pr.profile);
      updateHeaderStatus();
      renderMissingSection(pr);
      toast("Additional details saved!", "success");
    } catch (err) {
      toast(err.message, "error");
    }
  });

  $("#custom-qa-form").addEventListener("submit", async (e) => {
    e.preventDefault();
    const q = $("#qa-question").value.trim();
    const a = $("#qa-answer").value.trim();
    if (!q || !a) return;
    try {
      await apiFetch("/profile/custom-answers", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ question_text: q, answer_text: a }),
      });
      $("#qa-question").value = "";
      $("#qa-answer").value = "";
      toast("Custom answer saved for future forms!", "success");
      await loadProfile();
    } catch (err) {
      toast(err.message, "error");
    }
  });

  // ---- Applications ----
  let allAppsCache = [];

  function renderApplicationsTable() {
    const q = ($("#apps-search")?.value || "").trim().toLowerCase();
    const filtered = q
      ? allAppsCache.filter((a) =>
          `${a.job_title} ${a.company} ${a.platform} ${a.status}`.toLowerCase().includes(q)
        )
      : allAppsCache;

    // Update live stats strip
    const countOf = (st) => allAppsCache.filter((a) => a.status === st).length;
    if ($("#stat-total")) $("#stat-total").textContent = String(allAppsCache.length);
    if ($("#stat-draft")) $("#stat-draft").textContent = String(countOf("draft_autofilled"));
    if ($("#stat-submitted")) $("#stat-submitted").textContent = String(countOf("submitted"));
    if ($("#stat-interview")) $("#stat-interview").textContent = String(countOf("interview"));
    if ($("#stat-offer")) $("#stat-offer").textContent = String(countOf("offer"));

    const tbody = $("#apps-tbody");
    if (!filtered.length) {
      tbody.innerHTML = allAppsCache.length
        ? `<tr><td colspan="6" class="empty-state">No matching applications for "${escapeHtml(q)}".</td></tr>`
        : `<tr><td colspan="6" class="empty-state">No applications logged yet. Open <a href="/demo-form" target="_blank" style="color:#38bdf8">Demo Job Form</a> and click <strong>Auto Fill Forms</strong> in the Chrome extension — or add a job above!</td></tr>`;
      return;
    }

    tbody.innerHTML = filtered
      .map(
        (a) => `<tr>
          <td><strong>${escapeHtml(a.job_title || "Untitled Role")}</strong><br/><span class="muted-text">${escapeHtml(a.company || "—")}</span></td>
          <td><span class="pill pill-muted">${escapeHtml(a.platform)}</span></td>
          <td>${a.fields_total > 0 ? `${a.fields_filled}/${a.fields_total} filled · ${a.fields_missing} missing` : "Manual entry"}</td>
          <td>
            <select class="status-select" data-app-status="${a.id}">
              ${["draft_autofilled", "submitted", "interview", "offer", "rejected"]
                .map((s) => `<option value="${s}" ${a.status === s ? "selected" : ""}>${s}</option>`)
                .join("")}
            </select>
          </td>
          <td class="muted-text">${new Date(a.created_at).toLocaleDateString()}</td>
          <td>
            ${
              a.job_url && /^https?:\/\//i.test(a.job_url)
                ? `<a href="${escapeHtml(a.job_url)}" target="_blank" rel="noopener noreferrer">Open ↗</a> &nbsp;·&nbsp;`
                : `<span class="muted-text">No URL</span> &nbsp;·&nbsp;`
            }
            <button class="btn btn-danger btn-sm" data-del-app="${a.id}" type="button">✕</button>
          </td>
        </tr>`
      )
      .join("");

    tbody.querySelectorAll("select[data-app-status]").forEach((sel) => {
      sel.addEventListener("change", async () => {
        try {
          await apiFetch(`/applications/${sel.dataset.appStatus}/status?new_status=${encodeURIComponent(sel.value)}`, { method: "PATCH" });
          const item = allAppsCache.find((x) => x.id === sel.dataset.appStatus);
          if (item) item.status = sel.value;
          renderApplicationsTable();
          toast("Application status updated.", "success");
        } catch (err) {
          toast(err.message, "error");
        }
      });
    });
    tbody.querySelectorAll("button[data-del-app]").forEach((btn) => {
      btn.addEventListener("click", async () => {
        try {
          await apiFetch(`/applications/${btn.dataset.delApp}`, { method: "DELETE" });
          toast("Application deleted.");
          await loadApplications();
        } catch (err) {
          toast(err.message, "error");
        }
      });
    });
  }

  async function loadApplications() {
    allAppsCache = await apiFetch("/applications");
    renderApplicationsTable();
  }

  $("#apps-search")?.addEventListener("input", renderApplicationsTable);

  $("#manual-app-form")?.addEventListener("submit", async (e) => {
    e.preventDefault();
    const job_title = $("#ma-title").value.trim();
    const company = $("#ma-company").value.trim();
    const job_url = normalizeHref($("#ma-url").value);
    const status = $("#ma-status").value;
    if (!job_title || !company || !job_url) return;
    try {
      await apiFetch("/applications", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          job_title,
          company,
          job_url,
          platform: "manual",
          status,
          fields_total: 0,
          fields_filled: 0,
          fields_missing: 0,
          answers: {},
        }),
      });
      $("#ma-title").value = "";
      $("#ma-company").value = "";
      $("#ma-url").value = "";
      toast("Job logged to Applications tracker!", "success");
      await loadApplications();
    } catch (err) {
      toast(err.message, "error");
    }
  });

  function blankProfile() {
    return {
      personal: { full_name: "", first_name: "", last_name: "", email: "", phone: "", location: "", city: "", state: "", country: "", address: "", pincode: "" },
      professional: { headline: "", summary: "", experience_level: "", total_experience_years: null, current_company: "", current_title: "" },
      education: [],
      experience: [],
      skills: { languages: [], frameworks: [], databases: [], tools: [], cloud_devops: [], core_cs: [], soft_skills: [], other: [], all: [] },
      projects: [],
      certifications: [],
      achievements: [],
      profiles: { github: "", linkedin: "", portfolio: "", leetcode: "", codeforces: "", codechef: "", hackerrank: "", kaggle: "", twitter: "", medium: "", other_links: [] },
      additional: { date_of_birth: "", work_authorization: "", requires_sponsorship: "", expected_salary: "", current_salary: "", notice_period: "", willing_to_relocate: "", preferred_locations: "", availability_date: "", languages_spoken: "", gender: "", ethnicity: "", veteran_status: "", disability_status: "" },
    };
  }

  function applyDashTheme(theme) {
    const t = theme === "light" ? "light" : "dark";
    document.documentElement.setAttribute("data-theme", t);
    const btn = $("#dash-theme-toggle");
    if (btn) btn.textContent = t === "light" ? "☀️" : "🌙";
    localStorage.setItem("applypilot_theme", t);
  }
  applyDashTheme(localStorage.getItem("applypilot_theme") || "dark");
  $("#dash-theme-toggle")?.addEventListener("click", () => {
    const cur = document.documentElement.getAttribute("data-theme") === "light" ? "light" : "dark";
    applyDashTheme(cur === "light" ? "dark" : "light");
  });

  function openManualProfileMode(resetBlank = false) {
    if (resetBlank && !confirm("Start a blank manual profile? Unsaved edits will be replaced.")) return;

    const hasActiveResume = Boolean(state.profileResponse?.active_resume_id);
    if (resetBlank) {
      state.currentResumeId = null;
      state.workingProfile = blankProfile();
      $("#review-confidence").textContent = "Mode: Blank Manual Profile";
      $("#review-parser").textContent = "No resume required";
      $("#review-resume-name").textContent = "Manual Entry";
      $("#validation-warnings").innerHTML =
        "<strong>Blank Manual Profile Mode:</strong> Fill in your details on the right and click <em>Confirm & Save Verified Profile</em>. You can also upload a resume later anytime.";
      $("#validation-warnings").classList.remove("hidden");
      $("#resume-iframe").src = "about:blank";
      $("#resume-iframe").classList.add("hidden");
      $("#docx-preview-note").textContent = "Blank manual profile mode — no resume file attached. Fill the structured form on the right and save!";
      $("#docx-preview-note").classList.remove("hidden");
      $("#left-sections").innerHTML = `<p class="empty-state">Manual profile mode — no extracted sections to display.</p>`;
      $("#raw-text-box").textContent = "";
      $("#reextract-btn")?.classList.add("hidden");
      $("#restore-resume-btn")?.classList.toggle("hidden", !hasActiveResume);
    } else if (state.currentExtraction && state.currentResumeId) {
      // Preserve the active resume preview & parsed sections cleanly while letting the user edit!
      state.workingProfile = structuredClone(state.profileResponse?.profile || state.currentExtraction.extracted_profile);
      renderExtractionWorkbench(state.currentExtraction);
      $("#validation-warnings").innerHTML =
        "<strong>Profile Edit Mode:</strong> Your active resume is shown on the left for reference. Edit any field on the right (or click <em>Blank Manual Profile</em> to start empty) and click <em>Confirm & Save Verified Profile</em>.";
      $("#validation-warnings").classList.remove("hidden");
    } else {
      state.workingProfile = structuredClone(state.profileResponse?.profile || blankProfile());
      $("#review-confidence").textContent = "Mode: Manual Profile";
      $("#review-parser").textContent = "No resume uploaded";
      $("#review-resume-name").textContent = "Manual Entry";
      $("#validation-warnings").innerHTML =
        "<strong>Manual Profile Mode:</strong> Fill in your details on the right and click <em>Confirm & Save Verified Profile</em>.";
      $("#validation-warnings").classList.remove("hidden");
      $("#resume-iframe").src = "about:blank";
      $("#resume-iframe").classList.add("hidden");
      $("#docx-preview-note").textContent = "Manual profile mode — no resume file uploaded yet. Fill the structured form on the right and save!";
      $("#docx-preview-note").classList.remove("hidden");
      $("#reextract-btn")?.classList.add("hidden");
      $("#restore-resume-btn")?.classList.toggle("hidden", !hasActiveResume);
    }

    populateProfileEditor(state.workingProfile);
    switchTab("review");
  }

  // Clickable topbar status pills & restore-resume button
  $("#active-resume-pill")?.addEventListener("click", async () => {
    const rid = state.profileResponse?.active_resume_id;
    if (rid) {
      await openResumeReview(rid);
    } else {
      switchTab("upload");
    }
  });
  $("#verified-pill")?.addEventListener("click", () => switchTab("review"));
  $("#completeness-pill")?.addEventListener("click", () => switchTab("missing"));
  $("#restore-resume-btn")?.addEventListener("click", async () => {
    const rid = state.profileResponse?.active_resume_id;
    if (rid) {
      await openResumeReview(rid);
      toast("Active resume restored!", "success");
    }
  });

  // ---- URL Helpers & Real Clickable Anchor Sync ----
  function normalizeHref(raw) {
    const val = String(raw || "").trim();
    if (!val) return "";
    return /^https?:\/\//i.test(val) ? val : `https://${val}`;
  }

  const PROFILE_LINK_IDS = ["lk-linkedin", "lk-github", "lk-portfolio", "lk-leetcode", "lk-codeforces", "lk-codechef"];
  function syncLinkAnchor(inputId) {
    const inp = document.getElementById(inputId);
    const a = document.getElementById(`open-${inputId}`);
    if (!inp || !a) return;
    const href = normalizeHref(inp.value);
    a.href = href || "#";
    a.classList.toggle("is-disabled", !href);
  }
  function syncAllProfileLinkAnchors() {
    PROFILE_LINK_IDS.forEach(syncLinkAnchor);
  }

  PROFILE_LINK_IDS.forEach((id) => {
    document.getElementById(id)?.addEventListener("input", () => syncLinkAnchor(id));
  });

  // Sync dynamic project/certification URL anchors while typing
  document.addEventListener("input", (e) => {
    const inp = e.target;
    if (!inp || (inp.dataset?.f !== "url" && inp.dataset?.f !== "credential_url")) return;
    const a = inp.parentElement?.querySelector("a[data-dynamic-open]");
    if (!a) return;
    const href = normalizeHref(inp.value);
    a.href = href || "#";
    a.classList.toggle("is-disabled", !href);
  });

  // Guard empty link anchors so they show a helpful toast instead of jumping to #
  document.addEventListener("click", (e) => {
    const a = e.target.closest("a.open-url-btn");
    if (!a) return;
    const href = a.getAttribute("href") || "";
    if (!href || href === "#") {
      e.preventDefault();
      toast("No URL entered in this field yet.", "error");
    }
  });

  $("#manual-profile-btn")?.addEventListener("click", (e) => {
    e.stopPropagation();
    openManualProfileMode(false);
  });
  $("#new-manual-btn")?.addEventListener("click", () => openManualProfileMode(true));

  $("#refresh-resumes-btn").addEventListener("click", loadResumes);
  $("#refresh-apps-btn").addEventListener("click", loadApplications);

  // Boot
  (async function init() {
    try {
      await loadProfile();
      await loadResumes();
      if (state.profileResponse?.active_resume_id) {
        const data = await apiFetch(`/resumes/${state.profileResponse.active_resume_id}/extraction`);
        state.currentResumeId = data.resume.id;
        state.currentExtraction = data;
        state.workingProfile = structuredClone(data.extracted_profile);
        renderExtractionWorkbench(data);
      }
      const hashTab = (window.location.hash || "").replace("#", "");
      if (["home", "upload", "review", "missing", "applications"].includes(hashTab)) {
        switchTab(hashTab);
      } else {
        switchTab("home");
      }
    } catch (err) {
      toast(`Backend init issue: ${err.message}`, "error");
    }
  })();
})();
