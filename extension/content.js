// ApplyPilot AI — Universal Form Intelligence & Safe Autofill Content Script
// Human-in-the-loop: fills permitted fields, highlights missing/uncertain fields, NEVER auto-submits.

(() => {
  if (window.__applyPilotInjected) return;
  window.__applyPilotInjected = true;

  const ELEMENT_REGISTRY = new Map();

  function cleanText(str) {
    return String(str || "").replace(/\s+/g, " ").trim();
  }

  function isVisible(el) {
    if (!el) return false;
    const style = window.getComputedStyle(el);
    if (style.display === "none" || style.visibility === "hidden" || style.opacity === "0") {
      return false;
    }
    const rect = el.getBoundingClientRect();
    if (el.type === "file") return true; // Styled file inputs can be 0x0 with visible labels
    return rect.width > 0 && rect.height > 0;
  }

  function findLabelText(el) {
    // 1. Explicit <label for="id">
    if (el.id) {
      try {
        const lbl = document.querySelector(`label[for="${CSS.escape(el.id)}"]`);
        if (lbl && cleanText(lbl.innerText)) return cleanText(lbl.innerText).replace(/\*$/, "").trim();
      } catch (_) {}
    }
    // 2. Closest parent <label>
    const parentLabel = el.closest("label");
    if (parentLabel) {
      const clone = parentLabel.cloneNode(true);
      clone.querySelectorAll("input, select, textarea").forEach((n) => n.remove());
      const t = cleanText(clone.textContent).replace(/\*$/, "").trim();
      if (t) return t;
    }
    // 3. aria-labelledby
    const labelledBy = el.getAttribute("aria-labelledby");
    if (labelledBy) {
      const parts = labelledBy
        .split(/\s+/)
        .map((id) => document.getElementById(id)?.innerText || "")
        .join(" ");
      if (cleanText(parts)) return cleanText(parts).replace(/\*$/, "").trim();
    }
    // 4. Nearby label inside wrapper container (.field, .form-group, fieldset, div)
    const wrapper = el.closest("fieldset, .field, .form-group, .form-field, [data-qa], [data-automation-id], tr, li");
    if (wrapper) {
      const legendOrLabel = wrapper.querySelector("legend, label, .label, [class*='label']");
      if (legendOrLabel && !legendOrLabel.contains(el)) {
        const t = cleanText(legendOrLabel.innerText).replace(/\*$/, "").trim();
        if (t && t.length <= 160) return t;
      }
    }
    // 5. Previous sibling text
    const prev = el.previousElementSibling;
    if (prev && cleanText(prev.innerText) && prev.innerText.length <= 120) {
      return cleanText(prev.innerText).replace(/\*$/, "").trim();
    }
    return "";
  }

  function findNearbyText(el) {
    const wrapper = el.closest(".field, .form-group, .form-field, fieldset, div");
    if (!wrapper) return "";
    const text = cleanText(wrapper.innerText);
    return text.length <= 220 ? text : text.slice(0, 220);
  }

  function extractJobMeta() {
    const h1 = document.querySelector("h1");
    const jobTitle = cleanText(h1?.innerText || document.title || "");
    let company = "";
    const metaSite = document.querySelector('meta[property="og:site_name"]')?.getAttribute("content");
    if (metaSite) company = cleanText(metaSite);
    if (!company) {
      const m = document.title.match(/@\s*([^—\-|]+)/);
      if (m) company = cleanText(m[1]);
    }
    return {
      url: window.location.href,
      page_title: document.title || "",
      job_title: jobTitle,
      company,
    };
  }

  function scanFormFields() {
    ELEMENT_REGISTRY.clear();
    const fields = [];
    const seenRadioNames = new Set();
    let idx = 0;

    const candidates = Array.from(
      document.querySelectorAll("input, textarea, select")
    );

    for (const el of candidates) {
      const tag = el.tagName.toLowerCase();
      const inputType = (el.getAttribute("type") || (tag === "select" ? "select-one" : tag)).toLowerCase();

      if (["hidden", "submit", "button", "reset", "image"].includes(inputType)) continue;
      if (el.disabled || el.readOnly) continue;
      if (!isVisible(el)) continue;

      // Skip obvious site search bars
      const role = (el.getAttribute("role") || "").toLowerCase();
      if (inputType === "search" || role === "searchbox") continue;

      // Group radio buttons by name
      if (inputType === "radio" && el.name) {
        if (seenRadioNames.has(el.name)) continue;
        seenRadioNames.add(el.name);
        const group = Array.from(
          document.querySelectorAll(`input[type="radio"][name="${CSS.escape(el.name)}"]`)
        );
        const fieldId = `ap_radio_${++idx}`;
        ELEMENT_REGISTRY.set(fieldId, { kind: "radio_group", elements: group });

        const options = group.map((r) => {
          const lbl = findLabelText(r) || r.value;
          return { value: r.value || lbl, text: lbl };
        });
        const checked = group.find((r) => r.checked);
        const groupWrapper =
          el.closest("fieldset, .field, .form-group, .form-field") ||
          el.closest("div")?.parentElement ||
          el.closest("div");
        let groupLabel = "";
        if (groupWrapper) {
          const heading = groupWrapper.querySelector("legend, :scope > label, .label");
          if (heading) groupLabel = cleanText(heading.innerText).replace(/\*$/, "").trim();
        }
        fields.push({
          field_id: fieldId,
          name: el.name || "",
          html_id: el.id || "",
          label: groupLabel || el.name,
          placeholder: "",
          aria_label: el.getAttribute("aria-label") || "",
          nearby_text: findNearbyText(el),
          tag: "radio_group",
          input_type: "radio",
          required: group.some((r) => r.required || r.getAttribute("aria-required") === "true"),
          max_length: null,
          options,
          current_value: checked ? checked.value : "",
          autocomplete: "",
          section_title: "",
        });
        continue;
      }

      const fieldId = `ap_field_${++idx}`;
      ELEMENT_REGISTRY.set(fieldId, { kind: "single", element: el });

      let options = [];
      if (tag === "select") {
        options = Array.from(el.options)
          .filter((o) => o.value !== "" || !/select|choose/i.test(o.text))
          .map((o) => ({ value: o.value, text: cleanText(o.text) }));
      }

      const rawMax = el.getAttribute("maxlength");
      const maxLength = rawMax && Number(rawMax) > 0 ? Number(rawMax) : null;

      fields.push({
        field_id: fieldId,
        name: el.getAttribute("name") || "",
        html_id: el.id || "",
        label: findLabelText(el),
        placeholder: el.getAttribute("placeholder") || "",
        aria_label: el.getAttribute("aria-label") || "",
        nearby_text: findNearbyText(el),
        tag,
        input_type: tag === "select" ? "select-one" : inputType,
        required: el.required || el.getAttribute("aria-required") === "true" || /\*\s*$/.test(findLabelText(el) || ""),
        max_length: maxLength,
        options,
        current_value: inputType === "file" ? "" : cleanText(el.value),
        autocomplete: el.getAttribute("autocomplete") || "",
        section_title: "",
      });
    }

    return {
      meta: extractJobMeta(),
      fields,
    };
  }

  // React / Vue / Angular compatible value setter
  function setNativeValue(el, value) {
    const tag = el.tagName.toLowerCase();
    const proto =
      tag === "textarea"
        ? HTMLTextAreaElement.prototype
        : tag === "select"
        ? HTMLSelectElement.prototype
        : HTMLInputElement.prototype;
    const setter = Object.getOwnPropertyDescriptor(proto, "value")?.set;
    if (setter) {
      setter.call(el, value);
    } else {
      el.value = value;
    }
    el.dispatchEvent(new Event("input", { bubbles: true }));
    el.dispatchEvent(new Event("change", { bubbles: true }));
    el.dispatchEvent(new Event("blur", { bubbles: true }));
  }

  function clearHighlights(el) {
    el.classList.remove("applypilot-filled", "applypilot-missing", "applypilot-file", "applypilot-focus-pulse");
  }

  function applySingleFieldValue(fieldId, value, optionValue) {
    const entry = ELEMENT_REGISTRY.get(fieldId);
    if (!entry) return { ok: false, reason: "Element no longer on page" };

    if (entry.kind === "radio_group") {
      const target = String(optionValue || value || "").trim().toLowerCase();
      let matched = entry.elements.find(
        (r) =>
          (r.value || "").toLowerCase() === target ||
          (findLabelText(r) || "").toLowerCase() === target
      );
      if (!matched && target) {
        matched = entry.elements.find(
          (r) =>
            (findLabelText(r) || "").toLowerCase().includes(target) ||
            target.startsWith((r.value || "").toLowerCase())
        );
      }
      if (matched) {
        matched.click();
        matched.checked = true;
        matched.dispatchEvent(new Event("change", { bubbles: true }));
        entry.elements.forEach((r) => {
          const wrap = r.closest(".radio-row, fieldset, .field") || r;
          clearHighlights(wrap);
        });
        const wrap = matched.closest(".radio-row, fieldset, .field") || matched;
        wrap.classList.add("applypilot-filled");
        return { ok: true };
      }
      return { ok: false, reason: "No matching radio option" };
    }

    const el = entry.element;
    const tag = el.tagName.toLowerCase();
    const inputType = (el.getAttribute("type") || "").toLowerCase();

    if (inputType === "file") {
      clearHighlights(el);
      el.classList.add("applypilot-file");
      return { ok: false, reason: "File input requires manual upload" };
    }

    if (tag === "select") {
      const want = String(optionValue || value || "").trim().toLowerCase();
      const opts = Array.from(el.options);
      let opt =
        opts.find((o) => o.value.toLowerCase() === want || cleanText(o.text).toLowerCase() === want) ||
        opts.find((o) => cleanText(o.text).toLowerCase().includes(want) && o.value !== "");
      if (opt) {
        setNativeValue(el, opt.value);
        clearHighlights(el);
        el.classList.add("applypilot-filled");
        return { ok: true };
      }
      clearHighlights(el);
      el.classList.add("applypilot-missing");
      return { ok: false, reason: "Dropdown option not matched" };
    }

    if (inputType === "checkbox") {
      const wantTrue = ["yes", "true", "1", "checked"].includes(String(value).trim().toLowerCase());
      if (el.checked !== wantTrue) {
        el.click();
        el.checked = wantTrue;
        el.dispatchEvent(new Event("change", { bubbles: true }));
      }
      clearHighlights(el);
      el.classList.add("applypilot-filled");
      return { ok: true };
    }

    setNativeValue(el, String(value ?? ""));
    clearHighlights(el);
    el.classList.add("applypilot-filled");
    return { ok: true };
  }

  function applyFillPlan(actions) {
    let filledCount = 0;
    const results = [];

    for (const action of actions) {
      const entry = ELEMENT_REGISTRY.get(action.field_id);
      if (!entry) continue;

      if (action.status === "fill" && (action.value || action.option_value)) {
        const res = applySingleFieldValue(action.field_id, action.value, action.option_value);
        if (res.ok) filledCount++;
        results.push({ field_id: action.field_id, applied: res.ok, reason: res.reason || "" });
      } else if (action.status === "missing" || action.status === "uncertain") {
        const targetEl = entry.kind === "radio_group"
          ? entry.elements[0]?.closest(".radio-row, fieldset, .field") || entry.elements[0]
          : entry.element;
        if (targetEl) {
          clearHighlights(targetEl);
          targetEl.classList.add("applypilot-missing");
        }
      } else if (action.status === "file_upload" && entry.kind === "single") {
        clearHighlights(entry.element);
        entry.element.classList.add("applypilot-file");
      }
    }
    return { filledCount, results };
  }

  function focusField(fieldId) {
    const entry = ELEMENT_REGISTRY.get(fieldId);
    if (!entry) return false;
    const el = entry.kind === "radio_group" ? entry.elements[0] : entry.element;
    if (!el) return false;
    el.scrollIntoView({ behavior: "smooth", block: "center" });
    el.classList.add("applypilot-focus-pulse");
    try { el.focus({ preventScroll: true }); } catch (_) {}
    setTimeout(() => el.classList.remove("applypilot-focus-pulse"), 1600);
    return true;
  }

  chrome.runtime.onMessage.addListener((msg, _sender, sendResponse) => {
    if (!msg || !msg.type) return;
    try {
      if (msg.type === "APPLYPILOT_SCAN") {
        sendResponse(scanFormFields());
        return false;
      }
      if (msg.type === "APPLYPILOT_APPLY_PLAN") {
        sendResponse(applyFillPlan(msg.actions || []));
        return false;
      }
      if (msg.type === "APPLYPILOT_FILL_ONE") {
        sendResponse(applySingleFieldValue(msg.fieldId, msg.value, msg.optionValue));
        return false;
      }
      if (msg.type === "APPLYPILOT_FOCUS_FIELD") {
        sendResponse({ ok: focusField(msg.fieldId) });
        return false;
      }
    } catch (err) {
      sendResponse({ __error: String(err && err.message ? err.message : err) });
      return false;
    }
  });
})();
