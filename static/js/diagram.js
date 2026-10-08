(function d3Diagram() {
  const data = window.__DIAGRAM_DATA__;
  const root = document.getElementById("diagram-root");
  if (!data || !root || typeof d3 === "undefined" || !data.nodes.length) return;

  const featured = (window.__FEATURED_TAGS__ || []).map(s => s.toLowerCase());
  const isFeatured = d => featured.includes((d.label || "").toLowerCase());
  const width = root.clientWidth || 800;
  const baseHeight = Math.max(320, window.innerHeight - root.getBoundingClientRect().top - 64);
  const MARGIN = 16;
  const LINE_H = 20; // alto aprox. de una etiqueta a 14px

  const tagNodes = data.nodes.filter(d => d.kind === "tag");
  const contentNodes = data.nodes.filter(d => d.kind === "content");
  const activeTagIds = new Set();
  const idOf = v => (typeof v === "object" ? v.id : v);

  let currentHeight = baseHeight;

  const svg = d3.select(root).append("svg")
    .attr("class", "graph")
    .attr("width", "100%");

  const linkG = svg.append("g");
  const nodeG = svg.append("g");

  // ---- Caja de cada nodo: punto + etiqueta a la derecha ----
  const box = d => ({
    x1: d.x - 6,
    x2: d.x + 10 + (d.w || 0),
    y1: d.y - LINE_H / 2,
    y2: d.y + LINE_H / 2,
  });

  // ---- Colisión rectangular (empuja por el eje de menor solape) ----
  function rectCollide(padding = 6, strength = 0.6) {
    let nodes = [];
    function force() {
      for (let i = 0; i < nodes.length; i++) {
        const a = nodes[i], A = box(a);
        for (let j = i + 1; j < nodes.length; j++) {
          const b = nodes[j], B = box(b);
          const ox = Math.min(A.x2, B.x2) - Math.max(A.x1, B.x1) + padding;
          const oy = Math.min(A.y2, B.y2) - Math.max(A.y1, B.y1) + padding;
          if (ox <= 0 || oy <= 0) continue;
          if (ox < oy) {
            const dir = (A.x1 + A.x2) < (B.x1 + B.x2) ? -1 : 1;
            const s = dir * ox * strength * 0.5;
            a.vx += s; b.vx -= s;
          } else {
            const dir = (A.y1 + A.y2) < (B.y1 + B.y2) ? -1 : 1;
            const s = dir * oy * strength * 0.5;
            a.vy += s; b.vy -= s;
          }
        }
      }
    }
    force.initialize = n => { nodes = n; };
    return force;
  }

  // ---- Altura según el área que ocupan las etiquetas ----
  function fitHeight(nodes) {
    const area = nodes.reduce((s, d) => s + ((d.w || 40) + 24) * (LINE_H + 10), 0);
    const needed = (area * 2.2) / (width - 2 * MARGIN); // 2.2 = aire entre nodos
    currentHeight = Math.max(baseHeight, Math.ceil(needed));
    svg.attr("viewBox", `0 0 ${width} ${currentHeight}`).attr("height", currentHeight);
    simulation
      .force("x", d3.forceX(width / 2).strength(0.04))
      .force("y", d3.forceY(currentHeight / 2).strength(0.06));
  }

  const measure = sel => sel.each(function (d) {
    d.w = this.querySelector("text").getComputedTextLength();
  });

  const simulation = d3.forceSimulation()
    .force("charge", d3.forceManyBody().strength(-40).distanceMax(200))
    .force("collide", rectCollide())
    .alphaDecay(0.03)
    .on("tick", ticked);

  const drag = d3.drag()
    .on("start", (event, d) => {
      if (!event.active) simulation.alphaTarget(0.15).restart();
      d.fx = d.x; d.fy = d.y;
    })
    .on("drag", (event, d) => { d.fx = event.x; d.fy = event.y; })
    .on("end", (event, d) => {
      if (!event.active) simulation.alphaTarget(0);
      d.fx = null; d.fy = null;
    });

  // ---- Tags ----
  const tagEls = nodeG.selectAll("g.tag-node")
    .data(tagNodes, d => d.id)
    .join("g")
    .attr("class", "node node-tag tag-node")
    .style("cursor", "pointer")
    .on("click", (event, d) => {
      activeTagIds.has(d.id) ? activeTagIds.delete(d.id) : activeTagIds.add(d.id);
      updateContents();
    })
    .call(drag);

  tagEls.append("circle").attr("r", 4)
    .style("fill", d => isFeatured(d) ? "#4f5cd6" : "#000");
  tagEls.append("text").attr("x", 8).attr("y", 4).text(d => d.label)
    .style("fill", d => isFeatured(d) ? "#4f5cd6" : "#000");
  measure(tagEls);

  simulation.nodes(tagNodes);
  fitHeight(tagNodes);
  // Posición inicial repartida, no amontonada en una esquina
  tagNodes.forEach(d => {
    d.x = MARGIN + Math.random() * (width - 2 * MARGIN - (d.w || 0));
    d.y = MARGIN + Math.random() * (currentHeight - 2 * MARGIN);
  });
  simulation.alpha(1).restart();

  function updateContents() {
    const activeEdges = data.edges.filter(e => activeTagIds.has(idOf(e.source)));
    const visibleIds = new Set(activeEdges.map(e => idOf(e.target)));
    const visibleContents = contentNodes.filter(d => visibleIds.has(d.id));

    // Los contenidos nuevos nacen junto a su tag
    const tagById = new Map(tagNodes.map(t => [t.id, t]));
    visibleContents.forEach(d => {
      if (d.x != null) return;
      const e = activeEdges.find(e => idOf(e.target) === d.id);
      const t = e && tagById.get(idOf(e.source));
      d.x = (t ? t.x : width / 2) + (Math.random() - 0.5) * 60;
      d.y = (t ? t.y : currentHeight / 2) + (Math.random() - 0.5) * 60;
    });
    // Los que se ocultan pierden la posición, para renacer junto a su tag
    contentNodes.forEach(d => { if (!visibleIds.has(d.id)) { d.x = d.y = d.vx = d.vy = undefined; } });

    linkG.selectAll("line")
      .data(activeEdges, e => idOf(e.source) + "→" + idOf(e.target))
      .join("line")
      .attr("class", "edge");

    const contentEls = nodeG.selectAll("g.content-node")
      .data(visibleContents, d => d.id)
      .join(enter => {
        const g = enter.append("g")
          .attr("class", "node node-content content-node")
          .style("cursor", "pointer")
          .on("click", (event, d) => { if (d.url) window.location.href = d.url; })
          .call(drag);
        g.append("circle").attr("r", 3).style("fill", "#000");
        g.append("text").attr("x", 8).attr("y", 4).text(d => d.label).style("fill", "#000");
        return g;
      });
    measure(contentEls);

    const allNodes = [...tagNodes, ...visibleContents];
    simulation.nodes(allNodes);
    simulation.force("link", d3.forceLink(activeEdges).id(d => d.id).distance(70).strength(0.3));
    fitHeight(allNodes);
    simulation.alpha(0.6).restart();
  }

  function ticked() {
    simulation.nodes().forEach(d => {
      d.x = Math.max(MARGIN, Math.min(width - MARGIN - 10 - (d.w || 0), d.x));
      d.y = Math.max(MARGIN, Math.min(currentHeight - MARGIN, d.y));
    });
    linkG.selectAll("line")
      .attr("x1", d => d.source.x).attr("y1", d => d.source.y)
      .attr("x2", d => d.target.x).attr("y2", d => d.target.y);
    nodeG.selectAll("g.node")
      .attr("transform", d => `translate(${d.x},${d.y})`);
  }

  let resizeTimer = null;
  window.addEventListener("resize", () => {
    clearTimeout(resizeTimer);
    resizeTimer = setTimeout(() => {
      fitHeight(simulation.nodes());
      simulation.alpha(0.3).restart();
    }, 200);
  });
})();