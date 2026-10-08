(function d3Diagram() {
  const data = window.__DIAGRAM_DATA__;
  const root = document.getElementById("diagram-root");
  if (!data || !root || typeof d3 === "undefined" || !data.nodes.length) return;

  const featured = window.__FEATURED_TAGS__ || [];
  const width = root.clientWidth || 800;
  const height = Math.max(320, window.innerHeight - root.getBoundingClientRect().top - 64);
  const MARGIN = 24;

  const tagNodes = data.nodes.filter(d => d.kind === "tag");
  const contentNodes = data.nodes.filter(d => d.kind === "content");
  const activeTagIds = new Set();

  // Calcular conexiones entre tags que comparten contenidos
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

  const simulation = d3.forceSimulation(tagNodes)
    .force("link", d3.forceLink(tagEdges).id(d => d.id).distance(120).strength(0.4))
    .force("charge", d3.forceManyBody().strength(-200))
    .force("center", d3.forceCenter(width / 2, height / 2))
    .force("collide", d3.forceCollide(d => Math.max(36, (d.label || "").length * 4)));

  simulation.tick(100);

  let currentHeight = height;

  const linkG = svg.append("g");
  const nodeG = svg.append("g");

  // Edges entre tags
  linkG.selectAll("line.tag-edge")
    .data(tagEdges)
    .join("line")
    .attr("class", "edge tag-edge")
    .style("stroke-opacity", 0.2);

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
      if (activeTagIds.has(d.id)) {
        activeTagIds.delete(d.id);
      } else {
        activeTagIds.add(d.id);
      }
      updateContents();
    });

  tagNodeEls.append("circle")
    .attr("r", 4)
    .style("fill", d => featured.includes(d.label.toLowerCase()) ? "#4f5cd6" : "#000");

  tagNodeEls.append("text")
    .attr("x", 8)
    .attr("y", 4)
    .text(d => d.label)
    .style("fill", d => featured.includes(d.label.toLowerCase()) ? "#4f5cd6" : "#000");

  tagNodeEls.call(dragHandler);

  // Posicionar tags con las posiciones ya calculadas
  tagNodeEls.attr("transform", d => `translate(${d.x ?? 0},${d.y ?? 0})`);

  // Posicionar edges de tags
  linkG.selectAll("line.tag-edge")
    .attr("x1", d => typeof d.source === "object" ? d.source.x : 0)
    .attr("y1", d => typeof d.source === "object" ? d.source.y : 0)
    .attr("x2", d => typeof d.target === "object" ? d.target.x : 0)
    .attr("y2", d => typeof d.target === "object" ? d.target.y : 0);

  function updateContents() {
    const activeEdges = data.edges.filter(e => {
      const sourceId = typeof e.source === "object" ? e.source.id : e.source;
      return activeTagIds.has(sourceId);
    });

    const visibleContentIds = new Set(activeEdges.map(e => {
      const targetId = typeof e.target === "object" ? e.target.id : e.target;
      return targetId;
    }));

    const visibleContents = contentNodes.filter(d => visibleContentIds.has(d.id));
    const allNodes = [...tagNodes, ...visibleContents];

    const nodeById = new Map(allNodes.map(d => [d.id, d]));
    const resolvedEdges = activeEdges.map(e => ({
      source: nodeById.get(typeof e.source === "object" ? e.source.id : e.source),
      target: nodeById.get(typeof e.target === "object" ? e.target.id : e.target),
    })).filter(e => e.source && e.target);

    simulation.nodes(allNodes);
    simulation.force("link", d3.forceLink([...tagEdges, ...resolvedEdges]).id(d => d.id).distance(80).strength(0.4));
    simulation.alpha(0.3).restart();

    linkG.selectAll("line.content-edge")
      .data(resolvedEdges)
      .join("line")
      .attr("class", "edge content-edge");

    const contentEls = nodeG.selectAll("g.content-node")
      .data(visibleContents, d => d.id)
      .join("g")
      .attr("class", "node node-content content-node")
      .style("cursor", "pointer")
      .on("click", (event, d) => { if (d.url) window.location.href = d.url; });

    contentEls.selectAll("circle").data(d => [d]).join("circle")
      .attr("r", 3)
      .style("fill", "#000");

    contentEls.selectAll("text").data(d => [d]).join("text")
      .attr("x", 8)
      .attr("y", 4)
      .text(d => d.label)
      .style("fill", "#000");

    contentEls.call(dragHandler);
  }

  simulation.on("tick", () => {
    simulation.nodes().forEach(d => {
      d.x = Math.max(MARGIN, Math.min(width - MARGIN, d.x));
      d.y = Math.max(MARGIN, Math.min(currentHeight - MARGIN, d.y));
    });
    linkG.selectAll("line")
      .attr("x1", d => typeof d.source === "object" ? d.source.x : 0)
      .attr("y1", d => typeof d.source === "object" ? d.source.y : 0)
      .attr("x2", d => typeof d.target === "object" ? d.target.x : 0)
      .attr("y2", d => typeof d.target === "object" ? d.target.y : 0);
    nodeG.selectAll("g.node")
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