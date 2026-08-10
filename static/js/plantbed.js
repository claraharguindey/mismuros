(function layoutPlantbed() {
  const bed = document.getElementById("plantbed");
  if (!bed) return;
  const items = Array.from(bed.querySelectorAll(".item"));
  if (!items.length) return;

  const GAP_X = 24;
  const GAP_Y = 24;

  function layout() {
    const bedWidth = bed.parentElement.clientWidth || window.innerWidth;
    const colWidth = 300; 
    const columns = Math.max(1, Math.floor((bedWidth + GAP_X) / (colWidth + GAP_X)));
    const colHeights = new Array(columns).fill(0);

    items.forEach((item) => {
      let col = 0;
      for (let i = 1; i < columns; i++) {
        if (colHeights[i] < colHeights[col]) col = i;
      }
      const x = col * (colWidth + GAP_X);
      const y = colHeights[col];

      item.style.left = x + "px";
      item.style.top = y + "px";

      colHeights[col] = y + item.offsetHeight + GAP_Y;
    });

    const maxHeight = Math.max(...colHeights, 0);
    bed.style.height = maxHeight + "px";
    bed.style.minWidth = columns * (colWidth + GAP_X) + "px";
  }

  const images = bed.querySelectorAll("img");
  let pending = images.length;
  if (pending === 0) {
    layout();
  } else {
    images.forEach((img) => {
      if (img.complete) {
        pending--;
      } else {
        img.addEventListener("load", () => { pending--; if (pending <= 0) layout(); });
        img.addEventListener("error", () => { pending--; if (pending <= 0) layout(); });
      }
    });
    layout(); 
    if (pending <= 0) layout();
  }

  let resizeTimer = null;
  window.addEventListener("resize", () => {
    clearTimeout(resizeTimer);
    resizeTimer = setTimeout(layout, 150);
  });
})();
