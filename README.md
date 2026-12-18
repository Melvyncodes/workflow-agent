# Handoff Desk

A local support workflow that proposes a queue, waits for review and creates a durable assigned task. The decision-maker can override the recommendation or reject the request. This is rule-based automation, not an LLM. It does not send email or contact other services.

- [Try the static workflow walkthrough](https://melvyncodes.github.io/workflow-agent/). This version simulates one handoff in your browser.
- Run the working local workspace from the repo root with Python 3.10 or later:

```sh
python handoff.py
```

Open http://127.0.0.1:8000. Enter "Printer offline", review the suggested service queue, switch to General if appropriate, and choose **Approve and queue**. The case moves to Assigned and includes a next action. After you choose **Mark done**, open the decision history. Use **Reject** on a second case to see that no task is created.

## Implementation

- Python standard-library HTTP server; no account, API key, or package installation.
- SQLite stores requests, tasks, and decision history in `handoffs.sqlite3`. Use `--db` or `--port` to override the defaults.
- An approval creates the task, moves the case, and records history in one transaction. Scoped transitions prevent repeat approvals and invalid state changes.
- The app listens on IPv4 loopback; a per-session form token prevents unrelated pages submitting actions. This is a single-user demo, not a public or multi-user ticketing service. Use fictional requests.

## Tests

```sh
python -m unittest -v
node --test
```

The Python tests drive the HTTP form endpoints and check the rendered queue and decision history. The JS tests cover the static walkthrough. The [Wekan board](https://github.com/wekan/wekan) informed the stage layout.
