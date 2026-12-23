const BOARD_SIZE = 4;
const MAX_STEPS = 100;
const GRAPH_NODE_WIDTH = 150;
const GRAPH_NODE_HEIGHT = 143;
const GRAPH_SCALE_MIN = 0.5;
const GRAPH_SCALE_MAX = 2;
const GRAPH_SCALE_STEP = 0.1;
const GOAL_BOARD = [1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12, 13, 14, 15, 0];
const RED_TILES = new Set([1, 3, 6, 8, 9, 11, 14]);
const PLAY_DELAY_MS = 500;

let graphScale = 1;
let latestGraphNodes = [];
let latestGraphPath = [];

function createRandomBoard(previousBoard = null) {
  for (let attempt = 0; attempt < 8; attempt += 1) {
    const shuffled = [...GOAL_BOARD];
    let blank = shuffled.length - 1;
    let previousBlank = -1;

    for (let step = 0; step < 28; step += 1) {
      const row = Math.floor(blank / BOARD_SIZE);
      const column = blank % BOARD_SIZE;
      const neighbors = [
        row > 0 ? blank - BOARD_SIZE : -1,
        row < BOARD_SIZE - 1 ? blank + BOARD_SIZE : -1,
        column > 0 ? blank - 1 : -1,
        column < BOARD_SIZE - 1 ? blank + 1 : -1,
      ].filter((index) => index >= 0 && index !== previousBlank);
      const nextBlank = neighbors[Math.floor(Math.random() * neighbors.length)];
      [shuffled[blank], shuffled[nextBlank]] = [shuffled[nextBlank], shuffled[blank]];
      previousBlank = blank;
      blank = nextBlank;
    }

    if (
      shuffled.some((tile, index) => tile !== GOAL_BOARD[index]) &&
      (!previousBoard || shuffled.some((tile, index) => tile !== previousBoard[index]))
    ) {
      return shuffled;
    }
  }

  const alternatives = [11, 14].map((index) => {
    const board = [...GOAL_BOARD];
    [board[index], board[15]] = [board[15], board[index]];
    return board;
  });
  return alternatives.find((candidate) =>
    !previousBoard || candidate.some((tile, index) => tile !== previousBoard[index])
  );
}

let board = createRandomBoard();
let moveCount = 0;
let busy = false;
let solution = [];

const boardElement = document.querySelector("#board");
const statusElement = document.querySelector("#status");
const solveButton = document.querySelector("#solve-button");
const playButton = document.querySelector("#play-button");
const resetButton = document.querySelector("#reset-button");
const maxStepsInput = document.querySelector("#max-steps");
const searchPanel = document.querySelector("#search-panel");
const graphElement = document.querySelector("#search-graph");
const graphScaleValue = document.querySelector("#graph-scale-value");
const decreaseGraphScaleButton = document.querySelector("#decrease-graph-scale");
const increaseGraphScaleButton = document.querySelector("#increase-graph-scale");
const searchResultElement = document.querySelector("#search-result");

function renderBoard() {
  boardElement.replaceChildren();
  board.forEach((value, index) => {
    if (value === 0) {
      const empty = document.createElement("div");
      empty.className = "tile-empty";
      empty.setAttribute("role", "gridcell");
      empty.setAttribute("aria-label", "Espacio vacío");
      boardElement.append(empty);
      return;
    }

    const tile = document.createElement("button");
    tile.type = "button";
    tile.className = `tile ${RED_TILES.has(value) ? "tile-red" : "tile-light"}`;
    tile.textContent = String(value);
    tile.setAttribute("aria-label", `Ficha ${value}`);
    tile.disabled = busy || !canMove(index);
    tile.addEventListener("click", () => moveTile(index));
    boardElement.append(tile);
  });
  document.querySelector("#step-counter").textContent =
    `${moveCount} ${moveCount === 1 ? "movimiento" : "movimientos"}`;
}

function canMove(index) {
  const blank = board.indexOf(0);
  return Math.abs(Math.floor(index / BOARD_SIZE) - Math.floor(blank / BOARD_SIZE)) +
    Math.abs(index % BOARD_SIZE - blank % BOARD_SIZE) === 1;
}

function moveTile(index) {
  if (busy || !canMove(index)) return;
  const blank = board.indexOf(0);
  [board[index], board[blank]] = [board[blank], board[index]];
  moveCount += 1;
  solution = [];
  playButton.disabled = true;
  searchPanel.hidden = true;
  renderBoard();
  statusElement.textContent = board.every((value, position) => value === GOAL_BOARD[position])
    ? "¡Rompecabezas resuelto!"
    : "Movimiento manual aplicado.";
}

function setBusy(value) {
  busy = value;
  solveButton.disabled = value;
  resetButton.disabled = value;
  maxStepsInput.disabled = value;
  renderBoard();
}

function drawGraph(nodes, path = []) {
  latestGraphNodes = nodes;
  latestGraphPath = path;
  graphElement.style.setProperty("--mini-tile-font-size", `${10 * graphScale}px`);
  graphElement.style.setProperty("--node-score-font-size", `${9 * graphScale}px`);
  const graphViewport = graphElement.parentElement;
  const previousScrollLeft = graphViewport.scrollLeft;
  const previousScrollTop = graphViewport.scrollTop;
  const nodeWidth = GRAPH_NODE_WIDTH * graphScale;
  const nodeHeight = GRAPH_NODE_HEIGHT * graphScale;
  const nodeStepX = 166 * graphScale;
  const nodeStepY = 160 * graphScale;
  const visible = nodes.slice(0, 120).map((node) => ({ ...node }));
  const idByBoard = new Map(visible.map((node) => [node.board.join(","), node.id]));
  const byId = new Map(visible.map((node) => [node.id, node]));
  let nextId = visible.reduce((highest, node) => Math.max(highest, node.id), -1) + 1;
  let parentId = null;

  path.forEach((state, index) => {
    const key = state.join(",");
    let nodeId = idByBoard.get(key);
    if (nodeId === undefined) {
      nodeId = nextId++;
      const distance = state.reduce((sum, tile, position) => {
        if (tile === 0) return sum;
        const target = tile - 1;
        return sum +
          Math.abs(Math.floor(position / BOARD_SIZE) - Math.floor(target / BOARD_SIZE)) +
          Math.abs(position % BOARD_SIZE - target % BOARD_SIZE);
      }, 0);
      const node = {
        id: nodeId,
        parent: parentId,
        g: index,
        h: distance,
        board: state,
      };
      visible.push(node);
      byId.set(nodeId, node);
      idByBoard.set(key, nodeId);
    } else {
      const node = byId.get(nodeId);
      node.parent = parentId;
      node.g = index;
    }
    parentId = nodeId;
  });

  const pathStates = new Set(path.map((state) => state.join(",")));
  const byDepth = new Map();
  for (const node of visible) {
    if (!byDepth.has(node.g)) byDepth.set(node.g, []);
    byDepth.get(node.g).push(node);
  }

  const positions = new Map();
  let width = 700;
  let height = 220;
  for (const [depth, group] of byDepth) {
    width = Math.max(width, group.length * nodeStepX + nodeWidth + 90 - nodeStepX);
    height = Math.max(height, 22 + depth * nodeStepY + nodeHeight + 22);
    group.forEach((node, row) => {
      positions.set(node.id, {
        x: 45 + row * nodeStepX,
        y: 22 + depth * nodeStepY,
      });
    });
  }
  graphElement.setAttribute("viewBox", `0 0 ${width} ${height}`);
  graphElement.setAttribute("width", String(width));
  graphElement.setAttribute("height", String(height));
  graphElement.replaceChildren();

  const edges = document.createElementNS("http://www.w3.org/2000/svg", "g");
  for (const node of visible) {
    if (node.parent === null || !positions.has(node.parent)) continue;
    const parent = positions.get(node.parent);
    const child = positions.get(node.id);
    const line = document.createElementNS("http://www.w3.org/2000/svg", "line");
    line.setAttribute("x1", String(parent.x + nodeWidth / 2));
    line.setAttribute("y1", String(parent.y + nodeHeight));
    line.setAttribute("x2", String(child.x + nodeWidth / 2));
    line.setAttribute("y2", String(child.y));
    const parentBoard = byId.get(node.parent)?.board;
    const solutionEdge = pathStates.has(node.board.join(",")) &&
      parentBoard && pathStates.has(parentBoard.join(","));
    line.setAttribute("class", `graph-edge${solutionEdge ? " solution" : ""}`);
    edges.append(line);
  }
  graphElement.append(edges);

  for (const node of visible) {
    const position = positions.get(node.id);
    const group = document.createElementNS("http://www.w3.org/2000/svg", "g");
    const onPath = pathStates.has(node.board.join(","));
    group.setAttribute("class", `graph-node${onPath ? " solution" : ""}`);
    group.setAttribute("data-depth", String(node.g));
    group.setAttribute("transform", `translate(${position.x}, ${position.y})`);

    const frame = document.createElementNS("http://www.w3.org/2000/svg", "rect");
    frame.setAttribute("class", "node-frame");
    frame.setAttribute("width", String(nodeWidth));
    frame.setAttribute("height", String(nodeHeight));
    frame.setAttribute("rx", String(12 * graphScale));
    group.append(frame);
    node.board.forEach((tile, index) => {
      const row = Math.floor(index / BOARD_SIZE);
      const column = index % BOARD_SIZE;
      const x = (12 + column * 32) * graphScale;
      const y = (8 + row * 28) * graphScale;
      const cell = document.createElementNS("http://www.w3.org/2000/svg", "rect");
      cell.setAttribute("class", tile === 0 ? "mini-empty" : RED_TILES.has(tile) ? "mini-red" : "mini-light");
      cell.setAttribute("x", String(x));
      cell.setAttribute("y", String(y));
      cell.setAttribute("width", String(30 * graphScale));
      cell.setAttribute("height", String(25 * graphScale));
      const label = document.createElementNS("http://www.w3.org/2000/svg", "text");
      label.setAttribute("class", `mini-tile-label${tile !== 0 && !RED_TILES.has(tile) ? " mini-light" : ""}`);
      label.setAttribute("x", String(x + 15 * graphScale));
      label.setAttribute("y", String(y + 18 * graphScale));
      label.textContent = tile === 0 ? "" : String(tile);
      group.append(cell, label);
    });

    const score = document.createElementNS("http://www.w3.org/2000/svg", "text");
    score.setAttribute("class", "node-score");
    score.setAttribute("x", String(nodeWidth / 2));
    score.setAttribute("y", String(134 * graphScale));
    score.textContent = `g=${node.g}  h=${node.h}`;
    group.append(score);
    graphElement.append(group);
  }

  graphViewport.scrollLeft = previousScrollLeft;
  graphViewport.scrollTop = previousScrollTop;
}

function updateGraphScale() {
  graphScaleValue.textContent = `${graphScale.toFixed(1)}× · ${Math.round(graphScale * 100)}%`;
  decreaseGraphScaleButton.disabled = graphScale <= GRAPH_SCALE_MIN;
  increaseGraphScaleButton.disabled = graphScale >= GRAPH_SCALE_MAX;
}

function changeGraphScale(amount) {
  graphScale = Math.max(
    GRAPH_SCALE_MIN,
    Math.min(GRAPH_SCALE_MAX, Math.round((graphScale + amount) * 10) / 10),
  );
  updateGraphScale();
  if (!searchPanel.hidden && latestGraphNodes.length > 0) {
    drawGraph(latestGraphNodes, latestGraphPath);
  }
}

function updateSearch(data) {
  document.querySelector("#expanded-count").textContent = String(data.expanded);
  document.querySelector("#depth-count").textContent = String(data.depth);
  document.querySelector("#graph-count").textContent = String(data.nodes.length);
  if (data.status === "running") {
    document.querySelector("#search-indicator").innerHTML = `<i></i> IDA* · cota ${data.bound}`;
  }
  drawGraph(data.nodes, data.path);
}

async function solvePuzzle() {
  const maxSteps = Number(maxStepsInput.value);
  if (maxStepsInput.value.trim() === "" || !Number.isInteger(maxSteps) || maxSteps < 0 || maxSteps > MAX_STEPS) {
    statusElement.textContent = `El límite debe ser un entero entre 0 y ${MAX_STEPS}.`;
    maxStepsInput.focus();
    return;
  }

  solution = [];
  playButton.disabled = true;
  searchPanel.hidden = false;
  searchResultElement.textContent = "Buscando…";
  document.querySelector("#search-indicator").classList.remove("complete");
  document.querySelector("#search-indicator").innerHTML = "<i></i> Preparando IDA*";
  statusElement.textContent = "Preparando la búsqueda óptima IDA*…";
  setBusy(true);

  try {
    const response = await fetch("/api/solve", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ board, max_steps: maxSteps }),
    });
    const started = await response.json();
    if (!response.ok) throw new Error(started.error || "No se pudo iniciar la búsqueda.");

    let result;
    do {
      const poll = await fetch(`/api/solve/${started.job_id}`);
      result = await poll.json();
      if (!poll.ok) throw new Error(result.error || "No se pudo consultar la búsqueda.");
      updateSearch(result);
      if (result.status === "running") await new Promise((resolve) => setTimeout(resolve, 100));
    } while (result.status === "running");

    solution = result.path;
    document.querySelector("#search-indicator").classList.add("complete");
    document.querySelector("#search-indicator").innerHTML = "<i></i> Búsqueda terminada";
    if (result.status === "solved") {
      const steps = result.steps;
      searchResultElement.textContent = `${steps} ${steps === 1 ? "paso" : "pasos"} · óptima`;
      statusElement.textContent = steps > 0
        ? "Ruta lista. Pulsa Reproducir para verla."
        : "El tablero ya está resuelto.";
      playButton.disabled = steps === 0;
      drawGraph(result.nodes, result.path);
    } else if (result.status === "limit_exceeded") {
      searchResultElement.textContent = `Sin ruta en ${maxSteps} pasos`;
      statusElement.textContent = `No se encontró solución dentro del límite de ${maxSteps} ${maxSteps === 1 ? "paso" : "pasos"}.`;
    } else {
      searchResultElement.textContent = "Sin solución";
      statusElement.textContent = "Esta posición no tiene solución para el objetivo actual.";
    }
  } catch (error) {
    searchResultElement.textContent = "Error";
    statusElement.textContent = error.message;
  } finally {
    setBusy(false);
    if (solution.length > 1) playButton.disabled = false;
  }
}

async function playSolution() {
  if (busy || solution.length < 2) return;
  setBusy(true);
  playButton.disabled = true;
  for (let index = 1; index < solution.length; index += 1) {
    await new Promise((resolve) => setTimeout(resolve, PLAY_DELAY_MS));
    board = [...solution[index]];
    moveCount = index;
    renderBoard();
    statusElement.textContent = `Reproduciendo paso ${index} de ${solution.length - 1}…`;
  }
  statusElement.textContent = "¡Solución reproducida!";
  setBusy(false);
  playButton.disabled = true;
}

function resetPuzzle() {
  if (busy) return;
  board = createRandomBoard(board);
  moveCount = 0;
  solution = [];
  searchPanel.hidden = true;
  searchResultElement.textContent = "";
  playButton.disabled = true;
  statusElement.textContent = "Mueve una ficha o busca una solución.";
  renderBoard();
}

solveButton.addEventListener("click", solvePuzzle);
playButton.addEventListener("click", playSolution);
resetButton.addEventListener("click", resetPuzzle);
decreaseGraphScaleButton.addEventListener("click", () => changeGraphScale(-GRAPH_SCALE_STEP));
increaseGraphScaleButton.addEventListener("click", () => changeGraphScale(GRAPH_SCALE_STEP));
updateGraphScale();
renderBoard();
