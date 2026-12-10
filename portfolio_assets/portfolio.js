function initializeJourney(root) {
  const buttons = [...root.querySelectorAll("[data-step]")];
  const panels = [...root.querySelectorAll("[data-panel]")];
  for (const button of buttons) {
    button.onclick = () => {
      for (const other of buttons) other.setAttribute("aria-pressed", String(other === button));
      for (const panel of panels) panel.hidden = panel.dataset.panel !== button.dataset.step;
    };
  }
}

function initializeDownloads(root, archives) {
  for (const button of root.querySelectorAll("[data-download]")) {
    const name = button.dataset.download;
    button.onclick = () => {
      const binary = atob(archives[name]);
      const bytes = Uint8Array.from(binary, character => character.charCodeAt(0));
      const url = URL.createObjectURL(new Blob([bytes], {type: "application/zip"}));
      const link = document.createElement("a");
      link.download = name === "benchmark" ? "nextplay-llm-benchmark.zip" : "nextplay-ml-artifacts.zip";
      link.href = url;
      button.after(link);
      link.click();
      link.remove();
      setTimeout(() => URL.revokeObjectURL(url), 15000);
    };
  }
}

function initializeLandscape(root, {roles, neighbors}) {
  const picker = root.querySelector("#landscape-select");
  const detail = root.querySelector(".neighbor-list");
  const canvas = root.querySelector(".landscape canvas");
  const context = canvas.getContext("2d");
  const byCode = new Map(roles.map(role => [role.code, role]));
  const label = (tag, text) => {
    const element = document.createElement(tag);
    element.textContent = text;
    return element;
  };
  const choices = roles.filter(role => neighbors[role.code]?.length)
    .sort((a, b) => a.title.localeCompare(b.title) || a.code.localeCompare(b.code));
  picker.replaceChildren(...choices.map(role => new Option(role.title, role.code)));
  picker.value = "13-1161.00";
  const range = axis => {
    const values = roles.map(role => role[axis]);
    return [Math.min(...values) - 1, Math.max(...values) + 1];
  };
  const [minX, maxX] = range("x");
  const [minY, maxY] = range("y");

  function draw() {
    const bounds = canvas.getBoundingClientRect();
    const width = bounds.width;
    const height = bounds.height;
    if (!width || !height) return;
    const dpi = window.devicePixelRatio || 1;
    canvas.width = Math.round(width * dpi);
    canvas.height = Math.round(height * dpi);
    context.setTransform(dpi, 0, 0, dpi, 0, 0);
    const border = 30;
    const x = value => border + (value - minX) / (maxX - minX) * (width - border * 2);
    const y = value => height - border - (value - minY) / (maxY - minY) * (height - border * 2);
    const selected = byCode.get(picker.value);
    if (!selected) return;
    const highlighted = neighbors[selected.code].map(item => byCode.get(item.code));
    context.strokeStyle = "#636d62";
    context.beginPath();
    context.moveTo(border, y(0));
    context.lineTo(width - border, y(0));
    context.moveTo(x(0), border);
    context.lineTo(x(0), height - border);
    context.stroke();
    context.font = "11px monospace";
    context.fillStyle = "#e8ebdf";
    context.fillText("PC2", x(0) + 6, border - 6);
    context.fillText("PC1", width - border - 20, y(0) - 7);
    context.beginPath();
    for (const role of roles) {
      context.moveTo(x(role.x) + 1.7, y(role.y));
      context.arc(x(role.x), y(role.y), 1.7, 0, Math.PI * 2);
    }
    context.fillStyle = "#9ba694";
    context.fill();
    context.strokeStyle = "#d7fc59";
    for (const role of highlighted) {
      context.beginPath();
      context.moveTo(x(selected.x), y(selected.y));
      context.lineTo(x(role.x), y(role.y));
      context.stroke();
    }
    function marker(role, color, size) {
      context.beginPath();
      context.arc(x(role.x), y(role.y), size, 0, Math.PI * 2);
      context.fillStyle = color;
      context.fill();
      context.strokeStyle = "#f2f1e8";
      context.stroke();
    }
    for (const role of highlighted) marker(role, "#d7fc59", 4);
    marker(selected, "#5872ff", 6);
  }

  function selectOccupation() {
    const selected = byCode.get(picker.value);
    if (!selected) return;
    const list = document.createElement("ol");
    for (const item of neighbors[selected.code]) {
      const entry = document.createElement("li");
      const button = label("button", byCode.get(item.code).title);
      button.type = "button";
      button.onclick = () => {
        if (!neighbors[item.code]?.length) return;
        picker.value = item.code;
        selectOccupation();
        picker.focus({preventScroll: true});
      };
      if (!neighbors[item.code]?.length) button.disabled = true;
      entry.append(button, label("p", item.attributes.join(" · ")));
      list.append(entry);
    }
    detail.replaceChildren(label("h4", selected.title), list);
    draw();
  }
  picker.onchange = selectOccupation;
  selectOccupation();
  const observer = new ResizeObserver(draw);
  observer.observe(canvas);
  return () => observer.disconnect();
}

function initializeArchitecture(root) {
  const plane = root.querySelector(".architecture");
  const svg = plane.querySelector(".architecture-wires");
  const namespace = "http://www.w3.org/2000/svg";
  const nodes = new Map([...plane.querySelectorAll("[data-node]")].map(node => [node.dataset.node, node]));

  function draw() {
    const bounds = plane.getBoundingClientRect();
    if (!bounds.width || !bounds.height) return;
    svg.setAttribute("viewBox", `0 0 ${bounds.width} ${bounds.height}`);
    const wires = [];

    function point(name, edge, ratio = .5) {
      const rect = nodes.get(name).getBoundingClientRect();
      const x = rect.left - bounds.left;
      const y = rect.top - bounds.top;
      if (edge === "left" || edge === "right") {
        return [x + (edge === "right" ? rect.width : 0), y + rect.height * ratio];
      }
      return [x + rect.width * ratio, y + (edge === "bottom" ? rect.height : 0)];
    }

    function route(points, {type = "main", arrow = true, both = false} = {}) {
      const path = document.createElementNS(namespace, "path");
      path.setAttribute("d", points.map(([x,y], index) => `${index ? "L" : "M"} ${x} ${y}`).join(" "));
      path.classList.add(`wire-${type}`);
      if (arrow) path.setAttribute("marker-end", `url(#arch-arrow-${type})`);
      if (both) path.setAttribute("marker-start", `url(#arch-arrow-${type})`);
      wires.push(path);
    }

    function vertical(source, destination, type) {
      const from = point(source, "bottom");
      const to = point(destination, "top");
      const bend = to[1] - Math.min(18, (to[1] - from[1]) / 2);
      route([from, [from[0], bend], [to[0], bend], to], {type});
    }

    function split(source, destinations, type) {
      const from = point(source, "bottom");
      const ends = destinations.map(name => point(name, "top"));
      const bus = Math.min(...ends.map(([, y]) => y)) - 9;
      route([from, [from[0], bus]], {type, arrow: false});
      for (const end of ends) route([[from[0], bus], [end[0], bus], end], {type});
    }

    function merge(starts, target, bus) {
      for (const start of starts) route([start, [start[0], bus], [target[0], bus]], {arrow: false});
      route([[target[0], bus], target]);
    }

    const defs = document.createElementNS(namespace, "defs");
    for (const [type, color] of Object.entries({main: "#a5b3a2", resource: "#aab9a7", outcome: "#d7fc59"})) {
      const marker = document.createElementNS(namespace, "marker");
      marker.id = `arch-arrow-${type}`;
      for (const [key, value] of Object.entries({
        viewBox: "0 0 8 8", refX: 7, refY: 4, markerWidth: 6, markerHeight: 6, orient: "auto-start-reverse",
      })) marker.setAttribute(key, value);
      const tip = document.createElementNS(namespace, "polygon");
      tip.setAttribute("points", "0,0 8,4 0,8");
      tip.setAttribute("fill", color);
      marker.append(tip);
      defs.append(marker);
    }

    const intake = point("orchestration", "top");
    merge(["athletic", "education", "interests"].map(name => point(name, "bottom")), intake, intake[1] - 11);
    vertical("orchestration", "extract");
    const api = point("api", "left");
    route([point("extract", "right"), api], {type: "resource", both: true});
    vertical("extract", "ground");
    const check = point("ground", "right");
    route([[point("catalog", "left")[0], check[1]], check], {type: "resource"});
    const catalog = point("catalog", "right");
    const rail = bounds.width - 4;
    const catalogTargets = ["coordinate", "pca"].map(name => point(name, "right"));
    route([catalog, [rail, catalog[1]], [rail, catalogTargets.at(-1)[1]]], {type: "resource", arrow: false});
    for (const target of catalogTargets) route([[rail, target[1]], target], {type: "resource"});
    vertical("ground", "review");
    vertical("review", "profile");
    vertical("profile", "coordinate");
    split("coordinate", ["match", "propose"]);
    vertical("match", "baseline");
    vertical("propose", "validate");

    const embeddings = point("embeddings", "top", .7);
    const baselineInput = point("baseline", "bottom", .72);
    const validationInput = point("validate", "bottom", .25);
    const resourceBus = embeddings[1] - 8;
    for (const input of [baselineInput, validationInput]) {
      route([embeddings, [embeddings[0], resourceBus], [input[0], resourceBus], input], {type: "resource"});
    }
    const convergence = point("merge", "top");
    merge([point("baseline", "bottom", .12), point("validate", "bottom", .84)], convergence, convergence[1] - 10);
    vertical("merge", "directions");
    split("directions", ["workspace", "interested"], "outcome");
    vertical("interested", "pca", "outcome");
    const fitted = point("fitted", "top");
    route([fitted, point("pca", "bottom")], {type: "resource"});
    svg.replaceChildren(defs, ...wires);
  }

  draw();
  const observer = new ResizeObserver(draw);
  observer.observe(plane);
  for (const node of nodes.values()) observer.observe(node);
  return () => observer.disconnect();
}

export default function ({parentElement, data}) {
  const root = parentElement.querySelector(".portfolio");
  if (!root || !data) return;
  initializeJourney(root);
  initializeDownloads(root, data.archives);
  const disposeLandscape = initializeLandscape(root, data.landscape);
  const disposeArchitecture = initializeArchitecture(root);
  const target = [...root.querySelectorAll("[id]")].find(element => `#${element.id}` === location.hash);
  if (target) requestAnimationFrame(() => target.scrollIntoView());
  return () => {
    disposeLandscape();
    disposeArchitecture();
  };
}
