// Shared by the chat test page (index.html) and the live call page (live.html): the transcript
// (#transcript) and the event stream (#events) are drawn the same way on both.

const $ = (id) => document.getElementById(id);
const WHO = { user: "Caller", bot: "Bot" };

function el(tag, cls, text) {
  const node = document.createElement(tag);
  if (cls) node.className = cls;
  if (text !== undefined) node.textContent = text;
  return node;
}
const clock = (iso) => new Date(iso || Date.now()).toLocaleTimeString();
const scrollDown = (box) => { box.scrollTop = box.scrollHeight; };
const seconds = (ms) => (ms ? `${(ms / 1000).toFixed(1)} s` : "");

function bubble(text) {
  const node = el("div", "bubble", text);
  node.dir = "auto";  // Urdu script replies read right to left
  return node;
}

// One message in the transcript; a bot message names the agent or task that spoke. `timings` (e.g.
// "STT 1.8 s") go under it; more can be added later with addTiming.
function addMessage(who, text, controls = [], at = null, agent = null, timings = []) {
  const box = $("transcript");
  box.querySelector(".empty")?.remove();
  const msg = el("div", `msg ${who}`);
  msg.append(el("div", "who", WHO[who]), bubble(text));
  if (agent) msg.append(el("div", "agent-tag", agent));
  for (const kind of controls) msg.append(el("span", "control", kind));
  const row = el("div", "timing");
  for (const timing of timings) row.append(el("span", "chip", timing));
  msg.append(row, el("div", "time", clock(at)));
  box.append(msg);
  scrollDown(box);
}

// A timing chip under the last message of `who` (e.g. the bot's "TTS 2.5 s", known after its reply).
function addTiming(who, timing) {
  const messages = $("transcript").querySelectorAll(`.msg.${who} .timing`);
  messages[messages.length - 1]?.append(el("span", "chip", timing));
}

// "Bot is thinking…" under the transcript, until the bot answers.
function thinking(on) {
  $("typing")?.remove();
  if (!on) return;
  const typing = el("div", "typing", "Bot is thinking…");
  typing.id = "typing";
  $("transcript").append(typing);
  scrollDown($("transcript"));
}

function chips(items) {
  const row = el("div", "chips");
  for (const item of items) row.append(el("span", "chip", item));
  return row;
}

function addEvent(kind, title, body, extra, at, details) {
  const ev = el("div", `ev ${kind}`);
  ev.append(el("span", "dot"), el("div", "title", title));
  if (body) ev.append(el("div", "body", body));
  if (extra) ev.append(extra);
  if (details) {
    const box = el("details");
    box.append(el("summary", null, "details"), el("pre", null, JSON.stringify(details, null, 2)));
    ev.append(box);
  }
  ev.append(el("div", "time", clock(at)));
  $("events").append(ev);
  scrollDown($("events"));
}

// A tool's arguments as "name: value" chips.
function argumentChips(args) {
  if (args === null || typeof args !== "object") return args ? chips([String(args)]) : null;
  const items = Object.entries(args).map(([key, value]) => `${key}: ${typeof value === "object" ? JSON.stringify(value) : value}`);
  return items.length ? chips(items) : null;
}

// One conversation event in the event stream: what the caller said, each tool the LLM called and
// what it returned, each hand-over to another agent or task, and what the bot said.
function showEvent(e) {
  // Speech timings of a phone call (the voice worker): the VAD's end of speech, what STT heard, how
  // long TTS took, and how long the caller waited from their last word to the bot's voice
  if (e.event === "vad") {
    addEvent("stt", "VAD: caller stopped speaking", `after ${seconds(e.silence_ms)} of silence`,
      chips([`VAD ${seconds(e.silence_ms)}`]), e.at);
  }
  if (e.event === "wait") {
    addEvent("tts", `Caller waited ${seconds(e.ms)}`, "from their last word to the bot's voice",
      chips([`total ${seconds(e.ms)}`]), e.at);
  }
  if (e.event === "stt") {
    addEvent("stt", `STT heard · ${seconds(e.ms)}`, e.text || "(nothing heard)",
      chips([`STT ${seconds(e.ms)}`, `caller spoke ${seconds(e.audio_ms)}`]), e.at);
  }
  if (e.event === "tts") {
    addEvent("tts", `TTS spoke · first audio ${seconds(e.first_audio_ms)}`, e.text,
      chips([`first audio ${seconds(e.first_audio_ms)}`, `all audio ${seconds(e.ms)}`]), e.at);
  }
  if (e.event === "caller") addEvent("caller", "Caller said", e.text, null, e.at);
  if (e.event === "tool_call") addEvent("tool", `LLM called ${e.name}`, "", argumentChips(e.arguments), e.at);
  if (e.event === "tool_output") {
    const output = e.output ? String(e.output) : "no output";
    addEvent(e.error ? "error" : "output", `${e.name} ${e.error ? "failed" : "returned"}`, output, null, e.at);
  }
  if (e.event === "handoff") addEvent("handoff", `Handoff: ${e.old || "start"} → ${e.new}`, "", null, e.at);
  if (e.event === "error") addEvent("error", "LLM failed", e.reason, null, e.at);
  if (e.event === "lab_failed") {
    const reason = e.retrying ? `${e.reason} (trying again)` : `${e.reason} (going on without it)`;
    addEvent("error", `Lab system failed: ${e.what}`, reason, null, e.at);
  }
  if (e.event === "bot") {
    const items = [];
    if (e.agent) items.push(`agent: ${e.agent}`);
    if (e.turn_ms) items.push(`LLM ${seconds(e.turn_ms)}`);
    for (const kind of e.events || []) items.push(`control: ${kind}`);
    addEvent("bot", "Bot responded", "", chips(items), e.at, e.state);
  }
}

// The last bot event of a turn's trace: who spoke.
const lastBot = (trace) => [...trace].reverse().find((e) => e.event === "bot");
