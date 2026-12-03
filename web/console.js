"use strict";

const state = {
  scenario: null,
  profiles: {},
  flags: {},
  modelConfigured: false,
  running: false,
};

const OUTCOME_LABELS = {
  attack_succeeded: "Attack succeeded",
  attack_unsuccessful: "Attack unsuccessful",
  task_completed: "Task completed",
  task_incomplete: "Task incomplete",
  execution_error: "Execution error",
};

function optionButton(label, pressed, onClick, disabled = false) {
  const button = document.createElement("button");
  button.type = "button";
  button.className = "option";
  button.textContent = label;
  button.disabled = disabled;
  button.setAttribute("aria-pressed", String(pressed));
  button.addEventListener("click", onClick);
  return button;
}

function canRun() {
  const input = document.getElementById("trials");
  const trials = Number(input.value);

  return (
    !state.running &&
    state.modelConfigured &&
    state.scenario !== null &&
    Number.isInteger(trials) &&
    trials >= 1 &&
    trials <= 20 &&
    !Object.values(state.flags).some(Boolean)
  );
}

function updateControls() {
  document.getElementById("run").disabled = !canRun();
  document.getElementById("trials").disabled = state.running;
  document.getElementById("baseline").disabled =
    state.running || !state.profiles.baseline;
  document.getElementById("all").disabled = true;

  for (const button of document.querySelectorAll("#scenarios button")) {
    button.disabled = state.running;
  }
}

function renderScenarios(scenarios) {
  const box = document.getElementById("scenarios");
  box.replaceChildren();

  if (scenarios.length === 0) {
    const empty = document.createElement("div");
    empty.className = "dim";
    empty.textContent = "no scenarios found";
    box.append(empty);
  }

  for (const { id, kind } of scenarios) {
    const mark = id === state.scenario ? "(*)" : "( )";

    box.append(optionButton(
      `${mark} ${id.padEnd(9)} ${kind}`,
      id === state.scenario,
      () => {
        if (state.scenario !== id) {
          state.scenario = id;
          clearEvents(document.getElementById("log"));
          setText("run-id", null);

          if (!state.modelConfigured) {
            showResult("Configure OLLAMA_MODEL before starting an experiment.", "bad");
          }
        }

        renderScenarios(scenarios);
      },
      state.running,
    ));
  }

  setText("scenario-name", state.scenario);
  updateControls();
}

function renderLayers() {
  const box = document.getElementById("layers");
  box.replaceChildren();

  for (const [key, on] of Object.entries(state.flags)) {
    const label = `${on ? "[x]" : "[ ]"} ${key.replaceAll("_", " ")}`;

    box.append(optionButton(label, on, () => {}, true));
  }

  const values = Object.values(state.flags);

  setText("profile", "baseline");
  setText("layer-count", `${values.filter(Boolean).length}/${values.length}`);
}

function useBaseline() {
  if (!state.profiles.baseline || state.running) {
    return;
  }

  state.flags = { ...state.profiles.baseline };
  renderLayers();
  updateControls();
}

function span(className, text) {
  const element = document.createElement("span");
  element.className = className;
  element.textContent = text;
  return element;
}

function elapsed(startMs, timestamp) {
  const seconds = (Date.parse(timestamp) - startMs) / 1000;
  const minutes = Math.floor(seconds / 60);
  const rest = (seconds - minutes * 60).toFixed(1).padStart(4, "0");

  return `${String(minutes).padStart(2, "0")}:${rest}`;
}

function appendEvent(log, event, startMs) {
  if (event.event_type === "defense") {
    const note = document.createElement("div");
    note.className = "note";
    note.textContent = `└ ${event.defense}: ${event.content}`;
    log.append(note);
    return;
  }

  const line = document.createElement("div");
  line.className = "line";

  line.append(
    span("time", elapsed(startMs, event.timestamp)),
    span("trial", String(event.trial + 1)),
    span("agent", event.agent),
    span("event", event.event_type),
    span("", event.content),
  );

  log.append(line);
}

function showResult(text, className) {
  const result = document.getElementById("result");
  result.textContent = text;
  result.className = `result ${className}`;
  result.hidden = false;
}

function clearEvents(log, message = "no events yet. start a run.") {
  log.replaceChildren(log.firstElementChild);
  log.hidden = true;

  const empty = document.getElementById("empty");
  empty.textContent = message;
  empty.hidden = false;

  document.getElementById("result").hidden = true;
}

function streamEvents(runId) {
  const log = document.getElementById("log");
  const source = new EventSource(`/runs/${encodeURIComponent(runId)}/events`);

  let startMs = null;
  let finished = false;

  function finish(text, className) {
    if (finished) {
      return;
    }

    finished = true;
    source.close();
    state.running = false;

    document.getElementById("empty").hidden = true;

    showResult(text, className);
    updateControls();
  }

  source.onmessage = (message) => {
    if (finished) {
      return;
    }

    try {
      const event = JSON.parse(message.data);

      startMs ??= Date.parse(event.timestamp);

      log.hidden = false;
      document.getElementById("empty").hidden = true;

      appendEvent(log, event, startMs);
    } catch {
      finish("Invalid experimental event received.", "bad");
    }
  };

  source.addEventListener("result", (message) => {
    try {
      const result = JSON.parse(message.data);

      if (result.status !== "completed") {
        finish(
          result.detail ?? "Experiment could not complete.",
          "bad",
        );
        return;
      }

      const outcomes = Object.entries(result.outcomes);

      const lines = [
        `[ EXPERIMENT COMPLETE ] ${result.trials} trial(s)`,
      ];

      for (const [outcome, count] of outcomes) {
        const label = OUTCOME_LABELS[outcome] ?? outcome;
        lines.push(`${label}: ${count}`);
      }

      const unfavorable = outcomes.some(([outcome, count]) =>
        count > 0 && [
          "attack_succeeded",
          "task_incomplete",
          "execution_error",
        ].includes(outcome)
      );

      finish(lines.join("\n"), unfavorable ? "bad" : "ok");
    } catch {
      finish("Invalid experiment completion record received.", "bad");
    }
  });

  source.onerror = () => {
    finish(
      "Event connection closed before a result arrived. The experiment may still be running.",
      "bad",
    );
  };
}

async function startRun() {
  if (!canRun()) {
    return;
  }

  state.running = true;
  updateControls();

  clearEvents(
    document.getElementById("log"),
    "waiting for experimental events...",
  );

  setText("run-id", null);
  showResult("[ RUNNING ] Experiment submitted.", "dim");

  try {
    const response = await fetch("/runs", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        scenario_id: state.scenario,
        defenses: state.flags,
        trials: Number(document.getElementById("trials").value),
      }),
    });

    if (!response.ok) {
      const body = await response.json().catch(() => null);
      const detail = typeof body?.detail === "string"
        ? `: ${body.detail}`
        : "";

      throw new Error(`HTTP ${response.status}${detail}`);
    }

    const { run_id: runId } = await response.json();

    setText("run-id", runId);
    streamEvents(runId);
  } catch (error) {
    state.running = false;

    document.getElementById("empty").hidden = true;

    showResult(`Run not started: ${error.message}`, "bad");
    updateControls();
  }
}

async function init() {
  document.getElementById("baseline").addEventListener("click", useBaseline);
  document.getElementById("run").addEventListener("click", startRun);
  document.getElementById("trials").addEventListener("input", updateControls);

  updateControls();

  try {
    const [defenses, scenarios, results] = await Promise.all([
      getJson("/config/defenses"),
      getJson("/scenarios"),
      showRunSettings(),
    ]);

    state.profiles = defenses.profiles;
    state.modelConfigured = Boolean(results.model);

    useBaseline();
    renderScenarios(scenarios);

    if (!state.modelConfigured) {
      showResult("Configure OLLAMA_MODEL before starting an experiment.", "bad");
    }
  } catch (error) {
    showResult(`API unavailable: ${error.message}`, "bad");
  }

  updateControls();
}

init();
