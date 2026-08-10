(function errorModal() {
  const overlay = document.getElementById("error-modal");
  if (!overlay) return;

  function close() { overlay.remove(); }

  const closeBtn = document.getElementById("error-modal-close");
  if (closeBtn) closeBtn.addEventListener("click", close);

  overlay.addEventListener("click", (e) => {
    if (e.target === overlay) close();
  });

  document.addEventListener("keydown", (e) => {
    if (e.key === "Escape") close();
  });
})();
