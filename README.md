# VIREÁX Console

A phone chat app for talking to VIREÁX, plus a small AI gateway that routes provider-model requests through the MKONE router, meters usage and enforces spending limits. Provider API keys are not stored in this Console.

It runs on the machine that hosts VIREÁX and is reached from the phone over Tailscale. Python 3 standard library only, no dependencies.

## What it does

- **Chat with VIREÁX** with streaming replies, a context-window gauge that drops the oldest turns automatically, and conversations saved on the phone.
- **Talk to a provider's models.** Anthropic, OpenAI, Google Gemini, Mistral, xAI and DeepSeek. These chats always go through the MKONE router ([civ-intelligence-layer](https://github.com/Civilisation-one/civ-intelligence-layer)) with the chosen model as a route hint, so the router's policy, budgets and receipts apply. There is no direct-provider mode (ADR-001): provider API keys are set in the router, not in the Console. Model `vireax` goes to VIREÁX.
- **Token counter** for all providers: input, output, cached tokens, requests and cost, read from each provider's own usage reports.
- **Request cost calculator.** Tap the message box to see the estimated tokens and cost before sending, across 14 models.
- **Persistent memory.** Items you approve are kept on the server and sent with every VIREÁX chat, so it remembers you across sessions and devices. Type `/remember …` in the chat box to save something, and view, edit or delete items under Settings → Reasoner. Direct provider chats never get it; switch it off for VIREÁX chats there too.
- **Fast VIREÁX.** Chat model `vireax-fast` sends each message as one call through the MKONE router ([civ-intelligence-layer](https://github.com/Civilisation-one/civ-intelligence-layer)), which picks the model under its policy (Claude Sonnet 5.5 by default), enforces budgets and keeps a receipt. No provider keys in the Console. It can't run commands, and memory is only sent when the data class is personal. Switch under Settings → Reasoner → Fast VIREÁX.
- **Commands on this computer.** VIREÁX (on local Ollama) can run commands. Read-only ones, like listing, searching and viewing files, `git status/log/diff` and `ollama ps`, run straight away inside your project folders. Anything else appears in the chat as a card with the exact command and folder, and runs only when you tap **Run**. Set the folders and turn it off under Settings → Reasoner → Commands. The rules are in [`tools.py`](tools.py).
- **Reasoning protocol.** Chat with model `vireax-reason` to run the VIREÁX agent spec through the Civilisation.One intelligence layer: routed calls with receipts, calculations recomputed in code, an objection ledger, and memory that is only saved when you approve it. See [Reasoning protocol](#reasoning-protocol).
- **Research Mode.** Research tasks keep a question with its claims, evidence and runs. A claim's status follows one evidence standard enforced in code: only a confirmed source or a passing executed check makes it Established, and model agreement alone stays Model-reviewed only. Attach a task to `vireax-reason` chats and each run is recorded with its models, model families, receipts and objections; reports come out as Markdown. Read-only: it never runs commands or touches your repositories. See [Research Mode](#research-mode).
- **Live spending control.** Daily and monthly budgets per provider and overall, a per-request cap, an on/off switch per provider and one switch to stop all spending. Requests that would go over a limit are refused before they are sent.

## Run it

```bash
git clone https://github.com/CV1admin/viraex.git VIREAX
cd VIREAX
VIREAX_URL=http://127.0.0.1:8000 python3 serve.py
```

On first start the server prints a **console token**. On the phone, open `http://notyour:8080` (your machine's Tailscale name), go to **Settings → Chat**, enter the token, **Settings → Providers** controls provider availability and spend limits; provider credentials must be configured in the MKONE router secret store. In Chrome, use ⋮ → **Add to Home screen** to open it like an app.

### Windows

```powershell
git clone https://github.com/CV1admin/viraex.git $HOME\VIREAX
cd $HOME\VIREAX
powershell -ExecutionPolicy Bypass -File deploy\windows\start.ps1           # try it in a window
powershell -ExecutionPolicy Bypass -File deploy\windows\install-autostart.ps1   # as Administrator: start at sign-in
```

`install-autostart.ps1` opens the port to Tailscale devices only (100.64.0.0/10), registers a "VIREAX Console" task that starts at sign-in and restarts on failure, starts it, and prints the console token and phone link. Data and logs go to `%LOCALAPPDATA%\VIREAX-Console`. Add `-VireaxUrl http://127.0.0.1:PORT` if VIREÁX isn't on port 8000, and `-Uninstall` to remove the task and firewall rule.

### Linux

To keep it running, use the systemd unit in [`deploy/vireax-console.service`](deploy/vireax-console.service). Edit the user and paths first; the file has the install commands.

## Configuration

| Variable | Default | Purpose |
|---|---|---|
| `VIREAX_URL` | `http://127.0.0.1:8000` | Where VIREÁX listens |
| `VIREAX_KEY` | none | Bearer token added to VIREÁX requests |
| `BIND` / `PORT` | `0.0.0.0` / `8080` | Listen address. Binding to the Tailscale IP keeps it off the LAN |
| `DATA_DIR` | this folder | Where `console.json` and `usage.json` are kept |
| `VIREAX_BACKEND` | `auto` | `ollama` when VIREÁX is a local Ollama model, `openai` for any OpenAI-compatible server. `auto` asks the server |
| `OLLAMA_THINK` | `false` | Let reasoning models (qwen3 and others) think silently before answering. Off is much faster |
| `OLLAMA_KEEP_ALIVE` | `60m` | How long Ollama keeps the model loaded after a message. The model is also preloaded at start-up |
| `OLLAMA_NUM_CTX` | model's own | Context size Ollama allocates. Lower it (e.g. `8192`) if `ollama ps` shows the model partly on CPU |
| `ROUTER_URL` / `ROUTER_TOKEN` | `http://127.0.0.1:8700` / none | MKONE router for all provider-model chats and `vireax-fast`. `start.ps1` reads the token from civ-intelligence-layer's `tokens.json` |
| `ADMIN_TOKEN` | generated | Console token. If unset, one is generated and saved in `console.json` |
| `AUDIT_FILE` | `DATA_DIR/audit.jsonl` | Nexus audit log |
| `AUDIT_CHECKPOINT` | next to the audit log | Audit head checkpoint. Put it on separate storage so a truncated log is detected |

## Security

- Provider API keys live in the MKONE router's server-side secret store. The VIREÁX Console does not accept new provider keys and does not make direct provider calls.
- Older provider keys may remain in a legacy `console.json`; they are not used for routed provider calls and can be removed from the Console's Providers tab.
- `console.json`, `usage.json`, `reasoner.json`, `research.json` and the audit log are in `.gitignore`. Don't commit them.
- Chats, key changes, budget changes, ingest and reset all need the console token (`X-Console-Token` header).

## API for VIREÁX / GIR

| Endpoint | Purpose |
|---|---|
| `GET /budget/check?provider=openai&cost=0.02` | Ask before spending. Returns `{"allowed": bool, "reason": …}` |
| `POST /usage/ingest` | Record calls made elsewhere: `{"provider","model","input_tokens","output_tokens"}` or a list of them. Send `Authorization: Bearer <console token>` |
| `GET /usage` | Token and cost ledger |
| `GET /config` | Settings, masked keys, prices and live spend |
| `POST /config` | Change settings, spend limits or prices; remove legacy local keys only (token required). New provider keys are rejected. |
| `POST /providers/<name>/test` | Explain that provider credentials are managed and checked by the MKONE router; this Console does not test provider keys |
| `/api/*` | Chat gateway, OpenAI-style request body |

## Reasoning protocol

Model `vireax-reason` runs the VIREÁX agent spec ([`vireax_spec.md`](vireax_spec.md)) on the **Civilisation.One intelligence layer** ([civ-intelligence-layer](https://github.com/Civilisation-one/civ-intelligence-layer)). The Console doesn't call providers for it: it forwards the chat to the orchestration service, which sends every model call through the MKONE router. The router picks the model under its policy, enforces data-class rules and budgets, and keeps a receipt for each call.

```text
phone → Console (this repo) → orchestration :8710 → MKONE router :8700 → Claude / other providers
```

The reply's trace shows each routed call with its model, tokens, cost and receipt, the objection ledger, arithmetic recomputed in code, **module checks** (for example Geometry Simulation computing a curvature, with the module's version, commit and call receipt), and claims nobody could check. If all roles used one model, the trace says they are separate prompts, not independent minds.

What the Console keeps:

- **Run settings** (Settings → Reasoner): data class, budget and time limit per run, and preferred router models per role (registry IDs such as `anthropic/claude-opus-5-5`; the router may refuse them).
- **Memory** you approve. Proposals appear under replies and in Settings → Reasoner and are saved only when you tap Save. Approved memory is personal data, so it is only sent when a run's data class is personal or restricted, and then the router only uses models its policy allows for that class (local models by default).
- **Benchmarks** with frozen rules, a fixed baseline, and Brier score, accuracy and calibration computed in code.
- **Spending controls**: a run is refused if its budget would exceed the Console's global limits, and each routed call is recorded in the token ledger.

### Start it on Windows

```powershell
cd $HOME\civ-intelligence-layer
powershell -ExecutionPolicy Bypass -File scripts\start-windows.ps1     # router + orchestration; asks for the Anthropic key
cd $HOME\VIREAX
powershell -ExecutionPolicy Bypass -File deploy\windows\start.ps1      # finds ORCH_URL and ORCH_TOKEN automatically
```

Elsewhere, set `ORCH_URL` and `ORCH_TOKEN` for `serve.py` yourself. Settings → Reasoner shows whether the Console can reach the orchestration service and how many models the router has ready.

| Endpoint | Purpose |
|---|---|
| `POST /api/v1/chat/completions` with `"model": "vireax-reason"` | Run the protocol. With `"stream": true`, progress arrives as `{"vx_event": …}` lines before the reply |
| `GET/POST /reason/config` | Run settings and orchestration status |
| `GET/POST /reason/memory` | Approved memory and pending proposals; actions `approve`, `reject`, `add`, `edit`, `delete`, `clear` |
| `GET /reason/memory/transactions` | VXP-INT-001 memory transactions (hashes, no text), approval records, readback verifications and an integrity check |
| `GET /reason/export` | Memory, benchmarks and memory transaction records as JSON |
| `GET/POST /reason/bench` | Benchmarks; actions `create`, `record`, `resolve`, `delete` |

All need the console token. Data lives in `reasoner.json` next to `console.json`, written with `0600` permissions and ignored by git. Tests: `python3 -m unittest discover -s tests`.

## Research Mode

Settings → Research holds research tasks. Each task has a question, the source revision it refers to, a cheapest decisive next test, its claims and its runs.

| Status | What it takes |
|---|---|
| Established | A confirmed source, or an executed check that passed |
| Supported | Outside evidence (derivation, source, check or outside report), not executably checked |
| Model-reviewed only | Only model reviews; reviews from one model family count as one |
| Hypothesis | The test that would settle it is named |
| Speculation | No test identified yet |
| Unknown | An open question |
| Contradicted | An executed check or confirmed source went against it |

The server refuses a status the evidence doesn't support, and evidence that goes against a claim moves it down automatically. Rewording a claim puts it back to Hypothesis (if it names a test) or Unknown: the evidence it had stays on record, marked as being for the earlier wording, and no longer counts. A claim with no evidence can be deleted; one with evidence can only be withdrawn, which takes it out of reasoning context but keeps it, with its evidence, in the task and its report. Pick a task under **Attach reasoning chats to** and every `vireax-reason` chat gets the task's question and claims as context; the run is recorded in the task with each call's model, family, receipt and cost, a note on how independent the calls were, the objection ledger and any checks. **Record work done elsewhere** logs a run by another AI or a person, marked as not checked by the Console.

**Load TLT workspace** imports [`research_seed/tlt.json`](research_seed/tlt.json): the Thin Line Theory tasks (T6 nullspace, 8D+1 geometry and the signature transition, Check 1, and the parked temporal-substrate branch). Its Established claims cite the executable checks in [`research_checks/`](research_checks/), with their output in `research_checks/results/`:

```bash
python3 research_checks/t6_observability.py     # exact arithmetic, standard library
python3 research_checks/signature_change.py     # standard library
python3 research_checks/kuramoto_honeycomb.py   # needs numpy
```

| Endpoint | Purpose |
|---|---|
| `GET /research` | Task list, statuses and available seeds |
| `GET /research/task?id=…` | One task with claims, evidence and runs |
| `GET /research/report?id=…` | The task's report as Markdown (`&download=1` to save it) |
| `POST /research` | Actions `create`, `update`, `delete`, `add_claim`, `edit_claim`, `set_status`, `add_evidence`, `delete_claim`, `add_run`, `import` |
| `vx_research` in a `vireax-reason` chat body | Attach the run to that task |

All need the console token. Data lives in `research.json` next to `console.json`, written with `0600` permissions and ignored by git.

[`docs/audit-mirrorme-pr70-pr74.md`](docs/audit-mirrorme-pr70-pr74.md) records why Research Mode builds on `vireax-reason` and not on MirrorME's critic-panel adapters.

## Nexus audit

Every `vireax-reason` run and every memory change is written to a tamper-evident audit log before it happens, in the shared VXP-INT-001 `AuditEvent` format from [civ-intelligence-layer](https://github.com/Civilisation-one/civ-intelligence-layer) (`contracts/`), so either side can verify it. A run gets one id from the phone through orchestration to each router receipt, and is recorded as requested, then completed, failed or denied. The log keeps hashes, counts, models and receipts — never the question, the answer or memory text.

Each memory change is also a VXP-INT-001 `MemoryTransaction` (`memtx.py`): propose → preview → approve → commit → verify → audit. A reasoning run can only propose. Your tap creates an `ApprovalRecord` bound to the exact content (SHA-256), the transaction and policy `vireax-console-memory/1`; the approval and commit are audited before anything changes; the commit is then read back from disk and recorded as a `VerificationResult`, and a failed readback puts the transaction in `recovery_required` instead of repairing it silently. Deleting a memory removes its text from earlier transactions too; their hashes stay as proof. `GET /nexus/status` re-hashes every transaction and reports memory edited outside the app. If the Console stops between auditing an approval and saving it, the approval is reported as unresolved; `POST /reason/memory {"action": "resolve_recovery", "approval_id": …}` confirms the change was not applied and records that — it never replays the change, so to apply it you approve it again. Saves are fsynced, and an unreadable `reasoner.json` is kept aside (`reasoner.json.corrupt-*`) with memory changes refused, rather than started over empty.

If the log fails verification or can't be written, reasoning runs and memory changes are refused until someone looks at it. Send `vx_request_id` in a chat body to make a retried request run only once.

| Endpoint | Purpose |
|---|---|
| `GET /nexus/status` | Measured state of each connection (audit, orchestration, router, research): PASS, FAIL, UNAVAILABLE, SKIPPED or ERROR |
| `GET /nexus/audit?limit=50&run=…` | Recent audit events, optionally for one run, with a fresh verification of the whole chain |

Both need the console token. Design and open gaps: [`docs/NEXUS_INTEGRATION_ARCHITECTURE.md`](docs/NEXUS_INTEGRATION_ARCHITECTURE.md), [`docs/NEXUS_MISSING_ELEMENTS.md`](docs/NEXUS_MISSING_ELEMENTS.md).

## Evaluation (T1–T5)

The five tests from the [state-of-understanding report](docs/STATE_OF_UNDERSTANDING_2026-10-30.md) live in [`evals/`](evals/README.md) with frozen thresholds, a required baseline and append-only results:

```bash
python3 -m evals.run      # T4 memory integrity: 25 adversarial attacks, currently PASS
```

T1 (fidelity), T2 (critic accuracy), T3 (calibration) and T5 (scientific discrimination) have their scoring and verdict rules in place and report NOT_RUN until a dataset and two runs (VIREÁX and a single-model baseline) are supplied. A small or unbaselined run is INCONCLUSIVE, never PASS.

## Prices

Default prices are USD per million tokens, checked on 15 October 2026. The Anthropic prices come from Anthropic's pricing page; the others come from price trackers. Edit them in the app (tap the cost line → **Edit prices**). Provider model IDs are checked in the router's registry; the Console no longer contacts providers.
