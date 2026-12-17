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
})();
