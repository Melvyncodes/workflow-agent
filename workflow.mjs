const lanes = ["general", "billing", "service"];
export function startCase(text) {
  const request = text.trim();
  if (!request || request.length > 500) throw new Error("Enter a request between 1 and 500 characters.");
  const lane = /\b(invoice|refund|charge|billing)\b/i.test(request) ? "billing"
    : /\b(outage|offline|broken)\b/i.test(request) ? "service" : "general";
  return { version: 1, request, lane, stage: "review", history: ["Suggested " + lane] };
}
export function advance(state, lane = state.lane) {
  if (!lanes.includes(lane)) throw new Error("Choose a listed queue.");
  if (state.stage === "review")
    return { ...state, lane, stage: "ready", history: [...state.history, "Approved " + lane] };
  if (state.stage === "ready")
    return { ...state, stage: "closed", history: [...state.history, "Recorded local handoff"] };
  return state;
}
export function restore(raw) {
  try {
    const s = JSON.parse(raw);
    const original = startCase(s.request);
    if (s.version !== 1 || !lanes.includes(s.lane)) return null;
    let expected = original;
    if (s.stage === "ready" || s.stage === "closed") expected = advance(original, s.lane);
    if (s.stage === "closed") expected = advance(expected);
    return expected.stage === s.stage && expected.lane === s.lane &&
      JSON.stringify(expected.history) === JSON.stringify(s.history) ? expected : null;
  } catch { return null; }
}
