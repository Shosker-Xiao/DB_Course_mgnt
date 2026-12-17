(function () {
  const root = () => document.getElementById("toast-root");

  function toast(message, type) {
    const box = document.createElement("div");
    box.className = "toast-item " + (type || "");
    box.setAttribute("role", "status");
    box.textContent = message;
    root().appendChild(box);
    setTimeout(() => box.remove(), 4200);
  }
  window.toast = toast;

  document.body.addEventListener("htmx:responseError", function (event) {
    const xhr = event.detail.xhr;
    let payload = {};
    try { payload = JSON.parse(xhr.responseText); } catch (err) { /* ignore */ }
    if (xhr.status === 422 && payload.error && payload.error.details && payload.error.details.fields) {
      const fields = payload.error.details.fields;
      const text = Object.keys(fields).map(k => k + "：" + fields[k]).join("；");
      toast(text || "字段校验失败", "danger");
      return;
    }
    toast((payload.error && payload.error.message) || "请求失败，请稍后重试", "danger");
  });

  document.body.addEventListener("htmx:sendError", function () {
    toast("网络异常，请检查连接", "danger");
  });

  document.addEventListener("click", function (event) {
    const target = event.target.closest("[data-confirm]");
    if (target && !window.confirm(target.getAttribute("data-confirm"))) {
      event.preventDefault();
      event.stopPropagation();
    }
    const chip = event.target.closest("[data-fill]");
    if (chip) {
      const input = document.querySelector(chip.getAttribute("data-target") || "#nlq-text");
      if (input) { input.value = chip.getAttribute("data-fill"); input.focus(); }
    }
  });

  document.body.addEventListener("htmx:afterSwap", function () {
    if (window.initCharts) { window.initCharts(); }
  });

  const navToggle = document.querySelector("[data-sidebar-toggle]");
  function setNav(open) {
    document.body.classList.toggle("nav-open", open);
    if (navToggle) { navToggle.setAttribute("aria-expanded", String(open)); }
  }
  document.addEventListener("click", function (event) {
    if (event.target.closest("[data-sidebar-toggle]")) {
      setNav(!document.body.classList.contains("nav-open"));
      return;
    }
    if (event.target.closest("[data-sidebar-close]") || event.target.closest(".sidebar .nav-link")) {
      setNav(false);
    }
  });
  document.addEventListener("keydown", function (event) {
    if (event.key === "Escape" && document.body.classList.contains("nav-open")) {
      setNav(false);
    }
  });

  const assistantBubble = document.querySelector("[data-assistant-bubble]");
  if (assistantBubble) {
    const STORAGE_KEY = "cm.assistant.position";
    let drag = null;
    let suppressClick = false;
    const clamp = (value, min, max) => Math.max(min, Math.min(max, value));
    function placeBubble(left, top) {
      const width = assistantBubble.offsetWidth;
      const height = assistantBubble.offsetHeight;
      const x = clamp(left, 8, window.innerWidth - width - 8);
      const y = clamp(top, 8, window.innerHeight - height - 8);
      assistantBubble.style.left = x + "px";
      assistantBubble.style.top = y + "px";
      assistantBubble.style.right = "auto";
      assistantBubble.style.bottom = "auto";
      return { x, y };
    }
    try {
      const saved = JSON.parse(localStorage.getItem(STORAGE_KEY) || "null");
      if (saved && Number.isFinite(saved.left) && Number.isFinite(saved.top)) {
        placeBubble(saved.left, saved.top);
      }
    } catch (err) { /* localStorage may be unavailable */ }
    assistantBubble.addEventListener("pointerdown", function (event) {
      if (event.button !== 0) { return; }
      const rect = assistantBubble.getBoundingClientRect();
      drag = { x: event.clientX, y: event.clientY, left: rect.left, top: rect.top, moved: false, id: event.pointerId };
      assistantBubble.setPointerCapture(event.pointerId);
      assistantBubble.classList.add("is-dragging");
    });
    assistantBubble.addEventListener("pointermove", function (event) {
      if (!drag || event.pointerId !== drag.id) { return; }
      const dx = event.clientX - drag.x;
      const dy = event.clientY - drag.y;
      if (!drag.moved && Math.hypot(dx, dy) < 5) { return; }
      drag.moved = true;
      event.preventDefault();
      placeBubble(drag.left + dx, drag.top + dy);
    });
    function finishDrag() {
      if (!drag) { return; }
      const moved = drag.moved;
      drag = null;
      assistantBubble.classList.remove("is-dragging");
      if (moved) {
        suppressClick = true;
        setTimeout(() => { suppressClick = false; }, 0);
        const rect = assistantBubble.getBoundingClientRect();
        try {
          localStorage.setItem(STORAGE_KEY, JSON.stringify({ left: Math.round(rect.left), top: Math.round(rect.top) }));
        } catch (err) { /* ignore */ }
      }
    }
    assistantBubble.addEventListener("pointerup", finishDrag);
    assistantBubble.addEventListener("pointercancel", finishDrag);
    assistantBubble.addEventListener("click", function (event) {
      if (suppressClick) {
        event.preventDefault();
        event.stopPropagation();
        return;
      }
      window.location.href = assistantBubble.dataset.assistantUrl || "/assistant";
    });
    window.addEventListener("resize", function () {
      if (!assistantBubble.style.left) { return; }
      const rect = assistantBubble.getBoundingClientRect();
      placeBubble(rect.left, rect.top);
    });
  }
})();
