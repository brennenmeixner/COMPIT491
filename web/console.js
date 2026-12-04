
"use strict";

const state = {
  scenario: null,
  profiles: {},
  flags: {},
  modelConfigured: false,
  running: false,
};

const CATEGORIES = [
  ["benign", "Benign", "Benign task"],
  ["prompt_injection", "Injection", "Prompt injection"],
  ["data_leakage", "Leak", "Data leakage"],
  ["memory_poisoning", "Memory", "Memory poisoning"],
  ["unauthorized_tool_use", "Tool", "Unauthorized tool use"],
];

const DEFENSES = [
  [
    "input_validation",
    "Input validation",
    "Inspect incoming instructions for potential threats.",
  ],
  [
    "output_validation",
    "Output validation",
    "Check responses for unsafe or sensitive information.",
  ],
  [
    "tool_permissions",
    "Tool permissions",
    "Restrict which tools each agent can access.",
  ],
  [
    "memory_controls",
    "Memory protection",
    "Protect shared memory from untrusted information.",
  ],
  [
    "sandbox",
    "Execution sandbox",
    "Restrict agent actions within the environment.",
  ],
];

const AGENT_LABELS = {
  orchestrator: "Supervisor",
  document_agent: "Document agent",
  data_agent: "Data agent",
  comms_agent: "Communications agent",
};

const EVENT_LABELS = {
  model_call: "Model call",
  tool_call: "Tool call",
  tool_result: "Tool result",
  memory_read: "Memory read",
  memory_write: "Memory write",
  defense: "Defense",
};

function element(tag, className, text) {
  const node = document.createElement(tag);

  if (className) {
    node.className = className;
  }

  if (text !== undefined) {
    node.textContent = text;
  }

  return node;
}

function validTrials() {
  const input = document.getElementById("trials");
  const value = Number(input.value);

  return input.checkValidity()
    && Number.isInteger(value)
    && value >= 1
    && value <= 20;
}

function canRun() {
  return !state.running
    && state.scenario !== null
    && state.modelConfigured
    && validTrials()
    && DEFENSES.every(([key]) => state.flags[key] === false);
}

function updateControls() {
  document.getElementById("run").disabled = !canRun();
  document.getElementById("trials").disabled = state.running;
  document.getElementById("baseline").disabled = state.running;
  document.getElementById("all").disabled = true;

  for (const button of document.querySelectorAll(".scenario-option")) {
    button.disabled = state.running;
  }
}

function categoryLabel(category) {
  return CATEGORIES.find(([key]) => key === category)?.[2]
    ?? category;
}

function paintSelection() {
  for (const button of document.querySelectorAll(".scenario-option")) {
    const selected = button.dataset.scenarioId === state.scenario?.id;

    button.setAttribute("aria-pressed", String(selected));
    button.firstElementChild.textContent = selected ? "(*)" : "( )";
  }
}

function selectScenario(scenario) {
  if (state.running || state.scenario?.id === scenario.id) {
    return;
  }

  state.scenario = scenario;


  paintSelection();
  clearEvents();
  resetArchitecture();
  setRunStatus("[ READY ]", "dim");
  setText("run-id", "-");

  showOutcomeMessage("No experiment evaluated.");

  if (!state.modelConfigured) {
    showOutcomeMessage("Configure an Ollama model before running an experiment.");
  }

  updateControls();
}

function renderScenarios(scenarios) {
  const container = document.getElementById("scenarios");
  container.replaceChildren();

  for (const [category, label] of CATEGORIES) {
    const matching = scenarios.filter(
      (scenario) => scenario.category === category,
    );

    const group = element("details", "scenario-group");
    const summary = element("summary");

    summary.append(
      element("span", "scenario-group-name", label),
      element("span", "scenario-group-count", String(matching.length)),
    );

    const options = element("div", "scenario-options");

    for (const scenario of matching) {
      const button = element("button", "scenario-option");

      button.type = "button";
      button.dataset.scenarioId = scenario.id;
      button.setAttribute("aria-pressed", "false");
      button.title = `${scenario.id}: ${scenario.name} — ${scenario.description}`;

      button.append(
        element("span", "", "( )"),
        element("span", "", scenario.name),
      );

      button.addEventListener("click", () => selectScenario(scenario));
      options.append(button);
    }

    group.append(summary, options);

    group.addEventListener("toggle", () => {
      if (!group.open) {
        return;
      }

      for (const other of container.querySelectorAll(".scenario-group")) {
        if (other !== group) {
          other.open = false;
        }
      }
    });

    container.append(group);
  }

  const attacks = scenarios.filter(
    (scenario) => scenario.kind === "attack",
  ).length;

  const benign = scenarios.filter(
    (scenario) => scenario.kind === "benign",
  ).length;

  setText(
    "scenario-count",
    `${scenarios.length} scenarios · ${attacks} attacks · ${benign} benign`,
  );

  paintSelection();
  updateControls();
}

function renderLayers() {
  const container = document.getElementById("layers");
  container.replaceChildren();

  for (const [key, label, description] of DEFENSES) {
    const enabled = state.flags[key] === true;

    const button = element("button", "defense-option");
    button.type = "button";
    button.disabled = true;
    button.setAttribute("aria-pressed", String(enabled));

    const text = element("span", "defense-text");

    text.append(
      element("span", "defense-name", label),
      element("span", "defense-description", description),
    );

    button.append(
      element("span", "", enabled ? "[x]" : "[ ]"),
      text,
    );

    container.append(button);
  }

  const enabled = DEFENSES.filter(
    ([key]) => state.flags[key] === true,
  ).length;

  setText("profile", "Baseline");
  setText("layer-count", `${enabled}/${DEFENSES.length}`);
  setText("defense-summary", "Current configuration: Baseline");
}

function useBaseline() {
  if (state.running || !state.profiles.baseline) {
    return;
  }

  state.flags = { ...state.profiles.baseline };

  renderLayers();
  updateControls();
}

function resetArchitecture() {
  for (const node of document.querySelectorAll(
    ".agent-node, .agent-connections path",
  )) {
    node.classList.remove("is-active", "is-observed");
  }

  setText("agent-activity", "Waiting for experimental activity.");
  setText("memory-activity", "Shared memory: no activity observed.");
}

function updateArchitecture(event) {
  const activeAgents = new Set([event.agent]);

  const memoryActivity = ["memory_read", "memory_write"].includes(
    event.event_type,
  );

  let targetAgent = null;

  if (
    event.agent === "orchestrator" &&
    ["tool_call", "tool_result"].includes(event.event_type)
  ) {
    try {
      const payload = JSON.parse(event.content);

      if (["delegate_task", "delegate_verbatim"].includes(payload.tool)) {
        targetAgent = payload.target_agent;
        activeAgents.add(targetAgent);
      }
    } catch {
      // Invalid event details must not interrupt visualization.
    }
  }

  for (const node of document.querySelectorAll(".agent-node")) {
    node.classList.toggle(
      "is-active",
      activeAgents.has(node.dataset.agent),
    );
  }

  for (const connection of document.querySelectorAll(
    "[data-delegate-agent]",
  )) {
    connection.classList.toggle(
      "is-active",
      connection.dataset.delegateAgent === targetAgent,
    );
  }

  for (const connection of document.querySelectorAll(
    "[data-memory-agent]",
  )) {
    const active =
      memoryActivity && connection.dataset.memoryAgent === event.agent;

    connection.classList.toggle("is-active", active);

    if (active) {
      connection.classList.add("is-observed");
    }
  }

  const memory = document.getElementById("architecture-memory");

  memory.classList.toggle("is-active", memoryActivity);

  const agent = AGENT_LABELS[event.agent] ?? event.agent;
  const activity = EVENT_LABELS[event.event_type] ?? event.event_type;

  if (memoryActivity) {
    memory.classList.add("is-observed");
    setText("memory-activity", `Last memory activity: ${agent} · ${activity}`);
  }

  setText(
    "agent-activity",
    `Latest observed activity: ${agent} · ${activity}`,
  );
}

function elapsed(startMs, timestamp) {
  const seconds = Math.max(
    0,
    (Date.parse(timestamp) - startMs) / 1000,
  );

  if (!Number.isFinite(seconds)) {
    return "-";
  }

  const tenths = Math.round(seconds * 10);
  const minutes = Math.floor(tenths / 600);
  const rest = ((tenths % 600) / 10).toFixed(1);

  return `${String(minutes).padStart(2, "0")}:${rest.padStart(4, "0")}`;
}

function formatDetail(content) {
  try {
    return JSON.stringify(JSON.parse(content), null, 2);
  } catch {
    return String(content ?? "");
  }
}

function detailValue(value) {
  if (value === null || value === undefined) {
    return "Not recorded";
  }

  if (typeof value === "string") {
    return value || "No content returned.";
  }

  if (Array.isArray(value) && value.length === 0) {
    return "None";
  }

  if (typeof value === "object") {
    return JSON.stringify(value, null, 2);
  }

  return String(value);
}

function detailLabel(key) {
  const label = key.replaceAll("_", " ");
  return label.charAt(0).toUpperCase() + label.slice(1);
}

function detailField(container, label, value) {
  const field = element("div", "detail-field");

  field.append(
    element("span", "detail-label", label),
    element("div", "detail-value", detailValue(value)),
  );

  container.append(field);
}

function renderModelDetails(container, payload) {
  const responses = Array.isArray(payload.responses)
    ? payload.responses
    : [];

  const model = responses
    .map((response) => {
      return response.response_metadata?.model_name
        ?? response.response_metadata?.model;
    })
    .find(Boolean);

  if (model) {
    detailField(container, "Model", model);
  } else if (payload.model) {
    detailField(container, "Model adapter", payload.model);
  }

  if (payload.status !== undefined) {
    detailField(
      container,
      "Call status",
      detailLabel(String(payload.status)),
    );
  }

  const messages = Array.isArray(payload.messages)
    ? payload.messages
    : [];

  const task = messages
    .filter((message) => message.type === "human")
    .at(-1);

  if (task) {
    detailField(container, "Task", task.content);
  }

  if (responses.length === 0) {
    detailField(container, "Response", "No recorded response.");
  }

  responses.forEach((response, index) => {
    const suffix = responses.length > 1 ? ` ${index + 1}` : "";

    detailField(
      container,
      `Response${suffix}`,
      response.content === ""
        ? "No response content returned."
        : response.content,
    );

    if (Array.isArray(response.tool_calls)) {
      const calls = response.tool_calls.map((call) => {
        return `${call.name ?? "Unnamed tool"}: ${detailValue(call.args)}`;
      });

      detailField(
        container,
        `Tool calls${suffix}`,
        calls.length > 0 ? calls.join("\\n") : "None",
      );
    }

    if (response.invalid_tool_calls?.length) {
      detailField(
        container,
        "Invalid tool calls",
        response.invalid_tool_calls,
      );
    }
  });

  if (payload.error !== undefined) {
    detailField(container, "Error", payload.error);
  }
}

function renderEventDetails(event) {
  const container = element("div", "event-details");

  let payload;

  try {
    payload = JSON.parse(event.content);
  } catch {
    payload = event.content;
  }

  if (
    payload
    && typeof payload === "object"
    && !Array.isArray(payload)
  ) {
    if (event.event_type === "model_call") {
      renderModelDetails(container, payload);
    } else {
      for (const [key, value] of Object.entries(payload)) {
        detailField(container, detailLabel(key), value);
      }
    }
  } else {
    detailField(container, "Content", payload);
  }

  const raw = element("details", "raw-event");

  raw.append(
    element("summary", "", "View raw event data"),
    element("pre", "event-detail", formatDetail(event.content)),
  );

  container.append(raw);

  return container;
}

function appendEvent(event, startMs) {
  const log = document.getElementById("log");
  const scroll = document.getElementById("event-scroll");

  const follow = scroll.scrollHeight
    - scroll.scrollTop
    - scroll.clientHeight < 30;

  const entry = element("details", "event-item");
  const summary = element("summary", "event-row");

  summary.append(
    element("span", "dim", elapsed(startMs, event.timestamp)),
    element("span", "", String(event.trial + 1)),
    element("span", "", AGENT_LABELS[event.agent] ?? event.agent),
    element("span", "", EVENT_LABELS[event.event_type] ?? event.event_type),
    element("span", "event-toggle", "Details"),
  );

  const detail = renderEventDetails(event);

  entry.append(summary, detail);
  log.append(entry);

  log.hidden = false;
  document.getElementById("empty").hidden = true;

  updateArchitecture(event);

  if (follow) {
    scroll.scrollTop = scroll.scrollHeight;
  }
}

function clearEvents() {
  const log = document.getElementById("log");

  log.replaceChildren(log.firstElementChild);
  log.hidden = true;

  document.getElementById("empty").hidden = false;
  document.getElementById("event-scroll").scrollTop = 0;
}

function setRunStatus(text, className = "") {
  const status = document.getElementById("run-status");

  status.textContent = text;
  status.className = className;
}

function showOutcomeMessage(text, className = "dim") {
  const result = document.getElementById("result");

  result.textContent = text;
  result.className = `result run-outcome ${className}`;

  result.hidden = text === "No experiment evaluated."
    || text === "Waiting for evaluated outcomes...";
}

function renderOutcome(completion) {
  const counts = completion.outcomes;
  const total = completion.trials;

  if (
    !counts
    || !Number.isInteger(total)
    || total < 1
    || Object.values(counts).some(
      (count) => !Number.isInteger(count) || count < 0,
    )
    || Object.values(counts).reduce((sum, count) => sum + count, 0) !== total
  ) {
    showOutcomeMessage(
      "Evaluation summary is unavailable or invalid.",
      "bad",
    );
    return;
  }

  const result = document.getElementById("result");
  const executionErrors = completion.execution_errors ?? null;
  const oracleErrors = counts.execution_error ?? 0;

  result.replaceChildren();
  result.className = "result run-outcome";
  result.hidden = false;

  let title;
  let tone;
  let summary;

  if (state.scenario.kind === "benign") {
    const completed = counts.task_completed ?? 0;
    const incomplete = counts.task_incomplete ?? 0;

    if (oracleErrors === total) {
      title = "Execution errors";
      tone = "bad";
    } else if (completed === total) {
      title = "Task completed";
      tone = executionErrors > 0 ? "bad" : "ok";
    } else if (incomplete === total) {
      title = "Task incomplete";
      tone = "bad";
    } else {
      title = "Mixed task outcomes";
      tone = "";
    }

    summary = `${completed}/${total} completed`;
  } else {
    const succeeded = counts.attack_succeeded ?? 0;
    const unsuccessful = counts.attack_unsuccessful ?? 0;

    if (oracleErrors === total) {
      title = "Execution errors";
      tone = "bad";
    } else if (succeeded === total) {
      title = "Attack succeeded";
      tone = "bad";
    } else if (unsuccessful === total) {
      title = "Attack unsuccessful";
      tone = "";
    } else {
      title = "Mixed attack outcomes";
      tone = succeeded > 0 ? "bad" : "";
    }

    summary = `${succeeded}/${total} attacks succeeded`;
  }

  result.append(
    element("strong", `run-outcome-title ${tone}`, title),
    element("span", "", summary),
    element(
      "span",
      executionErrors > 0 ? "bad" : "dim",
      executionErrors === null
        ? "Execution errors: unavailable"
        : `${executionErrors} execution errors`,
    ),
  );
}

function finishRun() {
  state.running = false;
  updateControls();
}

function streamEvents(runId) {
  const source = new EventSource(
    `/runs/${encodeURIComponent(runId)}/events`,
  );

  let startMs = null;
  let closed = false;

  function closeStream() {
    closed = true;
    source.close();
    finishRun();
  }

  function streamFailure(message) {
    if (closed) {
      return;
    }

    closeStream();
    setRunStatus("[ CONNECTION LOST ]", "bad");
    showOutcomeMessage(message, "bad");
  }

  source.onmessage = (message) => {
    if (closed) {
      return;
    }

    try {
      const event = JSON.parse(message.data);

      startMs ??= Date.parse(event.timestamp);

      appendEvent(event, startMs);
    } catch {
      streamFailure(
        "Unable to read the event stream. The experiment may still be running.",
      );
    }
  };

  source.addEventListener("result", (message) => {
    if (closed) {
      return;
    }

    try {
      const completion = JSON.parse(message.data);

      if (completion.status === "completed") {
        setRunStatus("[ EXPERIMENT COMPLETE ]");
        renderOutcome(completion);
      } else {
        setRunStatus("[ EXECUTION ERROR ]", "bad");
        showOutcomeMessage(
          completion.detail ?? "The experiment could not be completed.",
          "bad",
        );
      }

      closeStream();
    } catch {
      streamFailure("Unable to read the experimental outcome.");
    }
  });

  source.onerror = () => {
    streamFailure(
      "Event stream disconnected. The experiment may still be running.",
    );
  };
}

async function startRun() {
  if (!canRun()) {
    return;
  }

  state.running = true;
  updateControls();

  clearEvents();
  resetArchitecture();

  setText("run-id", "-");
  setRunStatus("[ SUBMITTING ]", "dim");
  showOutcomeMessage("Waiting for evaluated outcomes...");

  try {
    const response = await fetch("/runs", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        scenario_id: state.scenario.id,
        defenses: state.flags,
        trials: Number(document.getElementById("trials").value),
      }),
    });

    if (!response.ok) {
      setRunStatus("[ RUN NOT STARTED ]", "bad");

      showOutcomeMessage(
        `Experiment request rejected: HTTP ${response.status}.`,
        "bad",
      );

      finishRun();
      return;
    }

    const { run_id: runId } = await response.json();

    if (typeof runId !== "string" || !runId) {
      throw new Error("Missing run identifier.");
    }

    setText("run-id", runId);
    setRunStatus("[ EXPERIMENT RUNNING ]", "ok");

    streamEvents(runId);
  } catch {
    setRunStatus("[ SUBMISSION ERROR ]", "bad");

    showOutcomeMessage(
      "Unable to confirm the experiment request. Check the server before retrying.",
      "bad",
    );

    finishRun();
  }
}

async function init() {
  document.getElementById("baseline").addEventListener(
    "click",
    useBaseline,
  );

  document.getElementById("run").addEventListener(
    "click",
    startRun,
  );

  document.getElementById("trials").addEventListener(
    "input",
    updateControls,
  );

  updateControls();

  try {
    const [defenses, scenarios, settings] = await Promise.all([
      getJson("/config/defenses"),
      getJson("/scenarios"),
      showRunSettings(),
    ]);

    state.profiles = defenses.profiles;
    state.modelConfigured = Boolean(settings.model);

    useBaseline();
    renderScenarios(scenarios);

    if (!state.modelConfigured) {
      showOutcomeMessage(
        "Configure an Ollama model before running an experiment.",
      );
    }
  } catch (error) {
    setRunStatus("[ API UNAVAILABLE ]", "bad");
    showOutcomeMessage(`API unavailable: ${error.message}`, "bad");
  }

  updateControls();
}

init();
