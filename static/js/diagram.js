(function d3Diagram() {
  const data = window.__DIAGRAM_DATA__;
  const root = document.getElementById("diagram-root");
  if (!data || !root || typeof d3 === "undefined" || !data.nodes.length) return;

  const featured = window.__FEATURED_TAGS__ || [];
  const width = root.clientWidth || 800;
  const height = Math.max(320, window.innerHeight - root.getBoundingClientRect().top - 64);
  const MARGIN = 24;

  const tagNodes = data.nodes.filter(d => d.kind === "tag");

  const contentsByTag = new Map();
  data.edges.forEach(e => {
    const sourceId = typeof e.source === "object" ? e.source.id : e.source;
    const targetId = typeof e.target === "object" ? e.target.id : e.target;
    if (!contentsByTag.has(sourceId)) contentsByTag.set(sourceId, new Set());
    contentsByTag.get(sourceId).add(targetId);
  });

  const tagEdges = [];
  const seenPairs = new Set();
  tagNodes.forEach(tagA => {
    tagNodes.forEach(tagB => {
      if (tagA.id === tagB.id) return;
      const pairKey = [tagA.id, tagB.id].sort().join("--");
      if (seenPairs.has(pairKey)) return;

      const contentsA = contentsByTag.get(tagA.id) || new Set();
      const contentsB = contentsByTag.get(tagB.id) || new Set();
      const shared = [...contentsA].filter(c => contentsB.has(c));

      if (shared.length > 0) {
        seenPairs.add(pairKey);
        tagEdges.push({ source: tagA.id, target: tagB.id, weight: shared.length });
      }
    });
  });

  const svg = d3.select(root)
    .append("svg")
    .attr("viewBox", `0 0 ${width} ${height}`)
    .attr("width", "100%")
    .attr("height", height)
    .attr("class", "graph");

  const container = svg.append("g");

  const zoom = d3.zoom()
    .scaleExtent([0.2, 4])
    .on("zoom", (event) => {
      container.attr("transform", event.transform);
    });

  svg.call(zoom);

  const simulation = d3.forceSimulation(tagNodes)
    .force("link", d3.forceLink(tagEdges).id(d => d.id).distance(140).strength(d => Math.min(0.8, 0.2 * d.weight)))
    .force("charge", d3.forceManyBody().strength(-250))
    .force("center", d3.forceCenter(width / 2, height / 2))
    .force("collide", d3.forceCollide(d => Math.max(40, (d.label || "").length * 5)));

  simulation.tick(100);

  let currentHeight = height;

  const linkG = container.append("g");
  const nodeG = container.append("g");

  const linkElements = linkG.selectAll("line.tag-edge")
    .data(tagEdges)
    .join("line")
    .attr("class", "edge tag-edge")
    .style("stroke", "#ccc")
    .style("stroke-width", d => Math.min(4, 1 + d.weight * 0.5))
    .style("stroke-opacity", 0.4);

  const dragHandler = d3.drag()
    .on("start", (event, d) => {
      if (!d) return;
      if (!event.active) simulation.alphaTarget(0.15).restart();
      d.fx = d.x ?? 0;
      d.fy = d.y ?? 0;
    })
    .on("drag", (event, d) => {
      if (!d) return;
      d.fx = event.x;
      d.fy = event.y;
    })
    .on("end", (event, d) => {
      if (!d) return;
      if (!event.active) simulation.alphaTarget(0);
      d.fx = null;
      d.fy = null;
    });

  const tagNodeEls = nodeG.selectAll("g.tag-node")
    .data(tagNodes)
    .join("g")
    .attr("class", "node node-tag tag-node")
    .style("cursor", "pointer")
    .on("click", (event, d) => {
      console.log("Tag seleccionado:", d.label);
    });

  tagNodeEls.append("circle")
    .attr("r", 5)
    .style("fill", d => featured.includes(d.label.toLowerCase()) ? "#4f5cd6" : "#000");

  tagNodeEls.append("text")
    .attr("x", 8)
    .attr("y", 4)
    .text(d => d.label)
    .style("fill", d => featured.includes(d.label.toLowerCase()) ? "#4f5cd6" : "#000");

  tagNodeEls.call(dragHandler);

  simulation.on("tick", () => {
    simulation.nodes().forEach(d => {
      d.x = Math.max(MARGIN, Math.min(width - MARGIN, d.x));
      d.y = Math.max(MARGIN, Math.min(currentHeight - MARGIN, d.y));
    });

    linkElements
      .attr("x1", d => typeof d.source === "object" ? d.source.x : 0)
      .attr("y1", d => typeof d.source === "object" ? d.source.y : 0)
      .attr("x2", d => typeof d.target === "object" ? d.target.x : 0)
      .attr("y2", d => typeof d.target === "object" ? d.target.y : 0);

    tagNodeEls
      .attr("transform", d => `translate(${d.x ?? 0},${d.y ?? 0})`);
  });

  let resizeTimer = null;
  window.addEventListener("resize", () => {
    clearTimeout(resizeTimer);
    resizeTimer = setTimeout(() => {
      currentHeight = Math.max(320, window.innerHeight - root.getBoundingClientRect().top - 64);
      svg.attr("viewBox", `0 0 ${width} ${currentHeight}`).attr("height", currentHeight);
      simulation.force("center", d3.forceCenter(width / 2, currentHeight / 2)).alpha(0.3).restart();
    }, 200);
  });
})();