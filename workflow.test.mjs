import { test } from "node:test";
import assert from "node:assert/strict";
import { startCase, advance, restore } from "./workflow.mjs";
test("routing includes fallback, word boundaries and billing priority", () => {
  for (const [text, expected] of [["refund overdue","billing"],["offline","service"],["recharged","general"],["invoice broken","billing"]])
    assert.equal(startCase(text).lane, expected);
});
test("invalid requests and queues are rejected", () => {
  for (const s of [" ", "x".repeat(501)]) assert.throws(() => startCase(s));
  assert.throws(() => advance(startCase("Help"), "absent"));
});
test("reviewer override survives reload through all stages", () => {
  let state = startCase("Printer offline");
  for (const stage of ["review", "ready", "closed"]) {
    assert.equal(state.stage, stage);
    assert.deepEqual(restore(JSON.stringify(state)), state);
    if (stage !== "closed") state = advance(state, "general");
  }
  assert.deepEqual(state.history, ["Suggested service", "Approved general", "Recorded local handoff"]);
  assert.equal(advance(state), state);
});
test("damaged or obsolete snapshots are ignored", () => {
  const s = startCase("help");
  for (const raw of ["bad", "null", JSON.stringify({...s,version:0}), JSON.stringify({...s,history:[]}), JSON.stringify({...s,lane:"billing"})])
    assert.equal(restore(raw), null);
});
