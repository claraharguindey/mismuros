(function () {
  const PAGE_KEY = (id) => `archivo_last_visit_${id}`;
  const now = new Date().toISOString();

  const items = document.querySelectorAll(".item[data-content-id]");
  const currentPageId =
    document.querySelector("#page-select")?.dataset.currentPage;

  if (currentPageId) {
    const lastVisit = localStorage.getItem(PAGE_KEY(currentPageId));
    if (lastVisit) {
        items.forEach((item) => {
          const createdAt = item.dataset.createdAt;
          const updatedAt = item.dataset.updatedAt;
          const latest = updatedAt > createdAt ? updatedAt : createdAt;
          if (latest && latest > lastVisit) {
            item.classList.add("item-new");
          }
        });
    }
    localStorage.setItem(PAGE_KEY(currentPageId), now);
  }

  const select = document.getElementById("page-select");
  if (select) {
    const options = select.querySelectorAll("option[data-page-id]");
    options.forEach((opt) => {
      const pid = opt.dataset.pageId;
      if (pid === currentPageId) return;
      const last = localStorage.getItem(PAGE_KEY(pid));
      if (!last) return;
      fetch(`/p/${pid}/latest`)
        .then((r) => r.json())
        .then((data) => {
          if (data.latest_id && data.latest_at && data.latest_at > last) {
            opt.classList.add("option-new");
            select.classList.add("has-new");
          }
        })
        .catch(() => {});
    });
  }
})();
