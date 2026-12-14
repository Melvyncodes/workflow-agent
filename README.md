# Handoff Desk

Route a sample support request, review its queue, and record a local handoff.

A deterministic workflow agent suggests billing, service or general based on whole words. Billing takes precedence over service. A human reviews the suggestion, may change the queue and records the handoff. A three-entry decision history explains the outcome. One case persists in browser local storage across reloads. Validation replays the expected transitions before accepting a saved case. Storage errors produce a visible warning. Try “Printer offline”, override service to general, approve, reload and record the local handoff. Clearing a closed case removes its saved snapshot. No real tickets are sent. Use one tab per demo. No hosted model or credentials are required.

## Run locally

From the repository folder, run `python -m http.server 8000 --bind 127.0.0.1` and open http://localhost:8000/. The same relative assets work under a GitHub Pages repository path.

## Test

Run `node --test` with Node 22 or later. The four tests cover routing, input validation, approval and persistence across stages, and rejection of damaged snapshots.

## Design reference

[Wekan](https://github.com/wekan/wekan) informed the stage-based board. The local case moves from Review to Ready to Closed when the corresponding action is completed.
