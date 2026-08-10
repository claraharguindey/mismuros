(function presence() {
  const el = document.getElementById("online-count");

  async function ping() {
    try {
      await fetch("/api/ping", { method: "POST" });
    } catch (e) { }
  }

  async function refresh() {
    try {
      const res = await fetch("/api/online");
      const data = await res.json();
      if (el) {
        el.textContent = data.count === 1 ? "1 persona conectada" : `${data.count} personas conectadas`;
      }
    } catch (e) { }
  }

  ping().then(refresh);
  setInterval(() => { ping(); refresh(); }, 20000);

  window.addEventListener("pagehide", () => {
    if (navigator.sendBeacon) {
      navigator.sendBeacon("/api/unping");
    }
  });
})();
