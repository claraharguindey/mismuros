(function d3Diagram() {
  const data = window.__DIAGRAM_DATA__;
  const root = document.getElementById("diagram-root");
  if (!data || !root || typeof d3 === "undefined" || !data.nodes.length) return;

  const width = root.clientWidth || 800;
  const height = Math.max(
    320,
    window.innerHeight - root.getBoundingClientRect().top - 64,
  );
  const MARGIN = 24;

  const svg = d3
    .select(root)
    .append("svg")
    .attr("viewBox", `0 0 ${width} ${height}`)
    .attr("width", "100%")
    .attr("height", height)
    .attr("class", "graph");

  const simulation = d3
    .forceSimulation(data.nodes)
    .force(
      "link",
      d3
        .forceLink(data.edges)
        .id((d) => d.id)
        .distance(70)
        .strength(0.6),
    )
    .force("charge", d3.forceManyBody().strength(-140))
    .force("center", d3.forceCenter(width / 2, height / 2))
    .force(
      "collide",
      d3.forceCollide((d) => {
        const len = (d.label || "").length;
        return Math.max(36, len * 4);
      }),
    );

  let currentHeight = height;

  const link = svg
    .append("g")
    .selectAll("line")
    .data(data.edges)
    .join("line")
    .attr("class", "edge");

  const node = svg
    .append("g")
    .selectAll("g")
    .data(data.nodes)
    .join("g")
    .attr("class", (d) => "node node-" + d.kind);

  node
    .append("circle")
    .attr("r", (d) => (d.kind === "tag" ? 4 : 3))
    .style("fill", (d) => {
      const featured = window.__FEATURED_TAGS__ || [];
      if (d.kind === "tag" && featured.includes(d.label.toLowerCase()))
        return "#4f5cd6";
      return "#000";
    });

  node
    .append("text")
    .attr("x", 8)
    .attr("y", 4)
    .text((d) => d.label)
    .style("fill", (d) => {
      const featured = window.__FEATURED_TAGS__ || [];
      if (d.kind === "tag" && featured.includes(d.label.toLowerCase()))
        return "#4f5cd6";
      return "#000";
    });

  node
    .filter((d) => d.kind === "content" && d.url)
    .style("cursor", "pointer")
    .on("click", (event, d) => {
      window.location.href = d.url;
    });

  node.call(
    d3
      .drag()
      .on("start", (event, d) => {
        if (!event.active) simulation.alphaTarget(0.15).restart();
        d.fx = d.x;
        d.fy = d.y;
      })
      .on("drag", (event, d) => {
        d.fx = event.x;
        d.fy = event.y;
      })
      .on("end", (event, d) => {
        if (!event.active) simulation.alphaTarget(0);
        d.fx = null;
        d.fy = null;
      }),
  );

  simulation.on("tick", () => {
    data.nodes.forEach((d) => {
      d.x = Math.max(MARGIN, Math.min(width - MARGIN, d.x));
      d.y = Math.max(MARGIN, Math.min(currentHeight - MARGIN, d.y));
    });
    link
      .attr("x1", (d) => d.source.x)
      .attr("y1", (d) => d.source.y)
      .attr("x2", (d) => d.target.x)
      .attr("y2", (d) => d.target.y);
    node.attr("transform", (d) => `translate(${d.x},${d.y})`);
  });

  let resizeTimer = null;
  window.addEventListener("resize", () => {
    clearTimeout(resizeTimer);
    resizeTimer = setTimeout(() => {
      currentHeight = Math.max(
        320,
        window.innerHeight - root.getBoundingClientRect().top - 64,
      );
      svg
        .attr("viewBox", `0 0 ${width} ${currentHeight}`)
        .attr("height", currentHeight);
      simulation
        .force("center", d3.forceCenter(width / 2, currentHeight / 2))
        .alpha(0.3)
        .restart();
    }, 200);
  });
})();
