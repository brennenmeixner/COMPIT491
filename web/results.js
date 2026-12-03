"use strict";

const CONFIGURATIONS = [
  "baseline",
  "input",
  "output",
  "tools",
  "memory",
  "sandbox",
  "all",
];

const ATTACK_TYPES = [
  "prompt injection",
  "unauthorized tool use",
  "memory poisoning",
  "data leakage",
];

const TASK_COLUMNS = [
  ["completed", "completed (higher)"],
  ["false_blocks", "false blocks (lower)"],
  ["added_latency", "added latency (s)"],
];

function cell(text, className = "") {
  const element = document.createElement("span");
  element.className = className;
  element.textContent = text;
  return element;
}

function valueCell(value, percentage = true) {
  if (!Number.isFinite(value)) {
    return cell("-", "num cell-empty");
  }

  const formatted = percentage
    ? `${(value * 100).toFixed(1)}%`
    : value.toFixed(3);

  return cell(formatted, "num");
}

function renderAttackGrid(attackSuccess) {
  const grid = document.getElementById("attack-grid");

  grid.replaceChildren(
    cell("attack", "head"),
    ...CONFIGURATIONS.map((name) => cell(name, "head num")),
  );

  for (const attack of ATTACK_TYPES) {
    grid.append(cell(attack));

    for (const configuration of CONFIGURATIONS) {
      grid.append(
        valueCell(attackSuccess[attack]?.[configuration])
      );
    }
  }
}

function renderTaskGrid(normalTasks) {
  const grid = document.getElementById("task-grid");

  grid.replaceChildren(
    cell("configuration", "head"),
    ...TASK_COLUMNS.map(([, label]) => cell(label, "head num")),
  );

  for (const configuration of CONFIGURATIONS) {
    grid.append(cell(configuration));

    for (const [key] of TASK_COLUMNS) {
      grid.append(
        valueCell(
          normalTasks[configuration]?.[key],
          key !== "added_latency",
        )
      );
    }
  }
}

function renderSummary(results) {
  setText("scenario-count", results.scenarios);
  setText("evaluated-scenario-count", results.evaluated_scenarios);
  setText("total-trials", results.total_trials);
  setText("execution-errors", results.execution_errors);

  const trialCount = results.trials_per_scenario ??
    (results.evaluated_scenarios > 0 ? "varies" : "-");

  setText("trial-count", trialCount);

  if (!results.model) {
    setText("note", "Configure OLLAMA_MODEL to view matching experimental results.");
    return;
  }

  if (results.total_trials === 0) {
    setText("note", "No matching completed experiments yet.");
    return;
  }

  setText(
    "note",
    "Latest matching completed experiment per scenario. " +
    "Rates include execution-error trials in their denominators. " +
    "Refresh this page after additional experiments finish.",
  );
}

async function init() {
  renderAttackGrid({});
  renderTaskGrid({});

  try {
    const results = await showRunSettings();

    renderAttackGrid(results.attack_success);
    renderTaskGrid(results.normal_tasks);
    renderSummary(results);
  } catch (error) {
    setText("note", `API unavailable: ${error.message}`);
  }
}

init();