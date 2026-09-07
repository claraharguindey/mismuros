(function () {
  const tags = document.querySelectorAll(".tag-filter");
  const items = document.querySelectorAll(".item");
  let active = null;

  tags.forEach((tag) => {
    tag.style.cursor = "pointer";
    tag.addEventListener("click", () => {
      const slug = tag.dataset.tag;
      if (active === slug) {
        active = null;
        items.forEach((item) => (item.style.opacity = "1"));
        tags.forEach((t) => (t.style.fontWeight = "normal"));
      } else {
        active = slug;
        items.forEach((item) => {
          const itemTags = Array.from(item.querySelectorAll(".tag-filter")).map(
            (t) => t.dataset.tag,
          );
          item.style.opacity = itemTags.includes(slug) ? "1" : "0.2";
        });
        tags.forEach(
          (t) =>
            (t.style.fontWeight = t.dataset.tag === slug ? "bold" : "normal"),
        );
      }
    });
  });

  const filtro = document.getElementById("filtro");
  if (!filtro) return;

  filtro.addEventListener("input", () => {
    const queries = filtro.value
      .toLowerCase()
      .split(",")
      .map((q) => q.trim())
      .filter((q) => q);

    // cajas
    items.forEach((item) => {
      if (!queries.length) {
        item.style.opacity = "1";
        return;
      }
      const title = item.querySelector("h2")?.textContent.toLowerCase() || "";
      const itemTags = Array.from(item.querySelectorAll(".tag-filter")).map(
        (t) => t.textContent.toLowerCase(),
      );
      const match = queries.some(
        (q) => title.includes(q) || itemTags.some((t) => t.includes(q)),
      );
      item.style.opacity = match ? "1" : "0.2";
    });

    // diagrama
    if (typeof d3 !== "undefined") {
      d3.selectAll(".node").each(function (d) {
        const label = (d.label || "").toLowerCase();
        const match = !queries.length || queries.some((q) => label.includes(q));
        d3.select(this).style("opacity", match ? "1" : "0.1");
      });
      d3.selectAll(".edge").style("opacity", !queries.length ? "1" : "0.1");
    }

    // glosario
    document.querySelectorAll(".glosario-entrada").forEach((entrada) => {
      if (!queries.length) {
        entrada.style.display = "";
        return;
      }
      const tag = entrada.querySelector("h3")?.textContent.toLowerCase() || "";
      const links = Array.from(entrada.querySelectorAll("li a")).map((a) =>
        a.textContent.toLowerCase(),
      );
      const match = queries.some(
        (q) => tag.includes(q) || links.some((l) => l.includes(q)),
      );
      entrada.style.display = match ? "" : "none";
    });

    // mapa
    document.querySelectorAll(".sin-ubicacion li").forEach((li) => {
      if (!queries.length) {
        li.style.display = "";
        return;
      }
      const match = queries.some((q) =>
        li.textContent.toLowerCase().includes(q),
      );
      li.style.display = match ? "" : "none";
    });
  });
})();
