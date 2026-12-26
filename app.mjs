import { startCase, advance, restore } from "./workflow.mjs";
const el = id => document.getElementById(id);
const key = "workflow-agent.case.v1";
let state;
let warning = "";
try {
  const saved = localStorage.getItem(key);
  state = restore(saved);
  if (saved && !state) warning = "Saved case could not be read.";
} catch { warning = "Storage unavailable. This session is temporary."; }
function render() {
  el("create").hidden = !!state;
  el("case").hidden = !state;
  el("message").textContent = warning;
  if (!state) return;
  el("summary").textContent = state.request;
  el("lane-" + state.stage).append(el("case"));
  el("queue").value = state.lane;
  el("queue").disabled = state.stage !== "review";
  el("action").hidden = state.stage === "closed";
  el("reset").hidden = state.stage !== "closed";
  el("action").textContent = state.stage === "review" ? "Approve queue" : "Record local handoff";
  el("history").replaceChildren(...state.history.map(entry => {
    const item = document.createElement("li"); item.textContent = entry; return item;
  }));
}
function save(next) {
  state = next;
  try {
    if (state) localStorage.setItem(key, JSON.stringify(state));
    else localStorage.removeItem(key);
    warning = "";
  } catch { warning = "Could not save. This session is temporary."; }
  render();
}
el("create").onsubmit = event => {
  event.preventDefault();
  try { save(startCase(el("request").value)); el("queue").focus(); }
  catch (error) { el("message").textContent = error.message; }
};
el("action").onclick = () => {
  save(advance(state, el("queue").value));
  el(state.stage === "closed" ? "reset" : "action").focus();
};
el("reset").onclick = () => { el("create").reset(); save(null); el("request").focus(); };
render();


