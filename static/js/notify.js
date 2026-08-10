(function notify() {
  const pageId = window.__PAGE_ID__;
  const btn = document.getElementById("enable-notifications");
  if (!pageId || !("Notification" in window)) return;

  const storageKey = `archivo_seen_page_${pageId}`;

  function updateButton() {
    if (!btn) return;
    if (Notification.permission === "granted") {
      btn.style.display = "none";
    } else if (Notification.permission === "denied") {
      btn.style.display = "none";
    } else {
      btn.style.display = "inline";
    }
  }

  if (btn) {
    btn.addEventListener("click", async () => {
      await Notification.requestPermission();
      updateButton();
    });
  }
  updateButton();

  async function checkNew() {
    try {
      const res = await fetch(`/p/${pageId}/latest`);
      const data = await res.json();
      if (!data.latest_id) return;

      const seenRaw = localStorage.getItem(storageKey);
      const seen = seenRaw ? parseInt(seenRaw, 10) : null;

      if (seen === null) {
        localStorage.setItem(storageKey, data.latest_id);
        return;
      }

      if (data.latest_id > seen) {
        if (Notification.permission === "granted") {
          new Notification("Nuevo contenido publicado", {
            body: data.title || "",
          });
        }
        localStorage.setItem(storageKey, data.latest_id);
      }
    } catch (e) {}
  }

  checkNew();
  setInterval(checkNew, 25000);
})();
