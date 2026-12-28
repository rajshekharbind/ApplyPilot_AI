// ApplyPilot AI — Top-to-Bottom Waterfall Flow Canvas & Home Page Interactivity

(() => {
  // ---- 1. Smooth Top-to-Bottom Waterfall Canvas ----
  const canvas = document.getElementById("waterfall-canvas");
  if (canvas) {
    const ctx = canvas.getContext("2d");
    const reduced = window.matchMedia && window.matchMedia("(prefers-reduced-motion: reduce)").matches;
    let width = 0;
    let height = 0;
    let streams = [];
    let droplets = [];
    let pointerX = 0.5;

    const paletteDark = [
      "rgba(56, 189, 248, ",  // cyan
      "rgba(59, 130, 246, ",  // electric blue
      "rgba(52, 211, 153, ",  // emerald
      "rgba(14, 165, 233, ",  // sky
    ];
    const paletteLight = [
      "rgba(37, 99, 235, ",
      "rgba(14, 165, 233, ",
      "rgba(16, 185, 129, ",
    ];

    function resize() {
      width = canvas.width = window.innerWidth;
      height = canvas.height = window.innerHeight;
      initParticles();
    }

    function initParticles() {
      const streamCount = Math.max(18, Math.min(44, Math.floor(width / 38)));
      streams = Array.from({ length: streamCount }, (_, i) => ({
        x: (i / streamCount) * width + Math.random() * 24,
        y: Math.random() * height,
        len: 90 + Math.random() * 220,
        speed: 0.7 + Math.random() * 1.9,
        width: 1 + Math.random() * 1.8,
        alpha: 0.14 + Math.random() * 0.28,
        colorIdx: Math.floor(Math.random() * 4),
      }));

      const dropCount = Math.max(26, Math.min(64, Math.floor(width / 26)));
      droplets = Array.from({ length: dropCount }, () => ({
        x: Math.random() * width,
        y: Math.random() * height,
        r: 1.1 + Math.random() * 2.2,
        speed: 0.45 + Math.random() * 1.4,
        alpha: 0.2 + Math.random() * 0.42,
        colorIdx: Math.floor(Math.random() * 4),
      }));
    }

    function drawFrame() {
      ctx.clearRect(0, 0, width, height);
      const isLight = document.documentElement.getAttribute("data-theme") === "light";
      const pal = isLight ? paletteLight : paletteDark;
      const drift = (pointerX - 0.5) * 14;

      // Flowing vertical waterfall streaks
      for (const s of streams) {
        const x = s.x + drift * (s.speed * 0.35);
        const col = pal[s.colorIdx % pal.length];
        const grad = ctx.createLinearGradient(x, s.y - s.len, x, s.y);
        grad.addColorStop(0, `${col}0)`);
        grad.addColorStop(0.6, `${col}${s.alpha})`);
        grad.addColorStop(1, `${col}0)`);

        ctx.strokeStyle = grad;
        ctx.lineWidth = s.width;
        ctx.beginPath();
        ctx.moveTo(x, s.y - s.len);
        ctx.lineTo(x, s.y);
        ctx.stroke();

        s.y += s.speed;
        if (s.y - s.len > height) {
          s.y = -Math.random() * 80;
          s.x = Math.random() * width;
        }
      }

      // Luminous falling water-light droplets
      for (const d of droplets) {
        const x = d.x + drift * 0.25;
        const col = pal[d.colorIdx % pal.length];
        ctx.fillStyle = `${col}${d.alpha})`;
        ctx.beginPath();
        ctx.arc(x, d.y, d.r, 0, Math.PI * 2);
        ctx.fill();

        d.y += d.speed;
        if (d.y > height + 8) {
          d.y = -8;
          d.x = Math.random() * width;
        }
      }

      if (!reduced) requestAnimationFrame(drawFrame);
    }

    window.addEventListener("resize", resize);
    window.addEventListener("mousemove", (e) => {
      pointerX = e.clientX / Math.max(1, window.innerWidth);
    });
    resize();
    drawFrame();
  }

  // ---- 2. Interactive Waterfall Pipeline Nodes ----
  document.querySelectorAll(".wf-node").forEach((node) => {
    node.addEventListener("click", () => {
      const wasActive = node.classList.contains("active");
      document.querySelectorAll(".wf-node").forEach((n) => n.classList.remove("active"));
      if (!wasActive) node.classList.add("active");
    });
  });

  // ---- 3. Interactive Platform Deep-Dive Tabs ----
  document.querySelectorAll(".dive-tab").forEach((tab) => {
    tab.addEventListener("click", () => {
      const target = tab.dataset.dive;
      document.querySelectorAll(".dive-tab").forEach((t) => t.classList.toggle("active", t === tab));
      document.querySelectorAll(".dive-pane").forEach((p) => p.classList.toggle("active", p.id === `dive-${target}`));
    });
  });

  // ---- 4. FAQ Accordion ----
  document.querySelectorAll(".faq-q").forEach((btn) => {
    btn.addEventListener("click", () => {
      const item = btn.closest(".faq-item");
      const wasOpen = item.classList.contains("open");
      document.querySelectorAll(".faq-item").forEach((x) => x.classList.remove("open"));
      if (!wasOpen) item.classList.add("open");
    });
  });

  // ---- 5. Subtle 3D Tilt Hover on Capability Cards ----
  document.querySelectorAll(".cap-card").forEach((card) => {
    card.addEventListener("mousemove", (e) => {
      const r = card.getBoundingClientRect();
      const x = (e.clientX - r.left) / r.width - 0.5;
      const y = (e.clientY - r.top) / r.height - 0.5;
      card.style.transform = `perspective(600px) rotateX(${(-y * 5).toFixed(2)}deg) rotateY(${(x * 5).toFixed(2)}deg) translateY(-3px)`;
    });
    card.addEventListener("mouseleave", () => {
      card.style.transform = "";
    });
  });

  // ---- 6. Scroll-Reveal Animations ----
  const reveals = document.querySelectorAll(".reveal");
  if ("IntersectionObserver" in window && reveals.length) {
    const obs = new IntersectionObserver(
      (entries) => {
        entries.forEach((entry) => {
          if (entry.isIntersecting) {
            entry.target.classList.add("is-visible");
            obs.unobserve(entry.target);
          }
        });
      },
      { threshold: 0.08 }
    );
    reveals.forEach((el) => obs.observe(el));
  } else {
    reveals.forEach((el) => el.classList.add("is-visible"));
  }

  // ---- 7. Home CTA buttons -> jump smoothly to studio tabs ----
  document.querySelectorAll("[data-goto-tab]").forEach((btn) => {
    btn.addEventListener("click", () => {
      const tab = btn.dataset.gotoTab;
      if (tab === "manual") {
        document.getElementById("manual-profile-btn")?.click();
        return;
      }
      const navBtn = document.querySelector(`.nav-item[data-tab="${tab}"]`);
      if (navBtn) {
        navBtn.click();
        window.scrollTo({ top: 0, behavior: "smooth" });
      }
    });
  });
})();
