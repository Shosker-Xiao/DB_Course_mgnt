(function () {
  const palette = ["#163d33", "#b33b2b", "#a87936", "#2b5d6b", "#7d9b8a", "#8e2b20"];
  function initCharts() {
    if (!window.echarts) { return; }
    document.querySelectorAll("[data-chart]").forEach(function (el) {
      if (el.dataset.ready === "1") { return; }
      let option;
      try { option = JSON.parse(el.dataset.chart); } catch (err) { return; }
      option.color = option.color || palette;
      option.textStyle = Object.assign(
        { fontFamily: "LXGW WenKai, Kaiti SC, Microsoft YaHei, serif", color: "#2b3d35" },
        option.textStyle || {}
      );
      const chart = echarts.init(el, null, { renderer: "canvas" });
      chart.setOption(option);
      el.dataset.ready = "1";
      if (window.ResizeObserver) {
        new ResizeObserver(function () { chart.resize(); }).observe(el);
      }
    });
  }
  window.initCharts = initCharts;
  if (document.readyState === "loading") {
    document.addEventListener("DOMContentLoaded", initCharts);
  } else {
    initCharts();
  }
})();
