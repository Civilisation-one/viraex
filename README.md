# VIREÁX Console

A phone chat app for talking to VIREÁX, plus a small AI gateway that holds provider API keys, meters every token and enforces spending limits live.

It runs on the machine that hosts VIREÁX and is reached from the phone over Tailscale. Python 3 standard library only, no dependencies.

## What it does

- **Chat with VIREÁX** with streaming replies, a context-window gauge that drops the oldest turns automatically, and conversations saved on the phone.
- **Talk to providers directly.** Anthropic, OpenAI, Google Gemini, Mistral, xAI and DeepSeek, using keys stored on the server. Model `vireax` goes to VIREÁX; a provider's model goes straight to that provider when its key is saved.
- **Token counter** for all providers: input, output, cached tokens, requests and cost, read from each provider's own usage reports.
- **Request cost calculator.** Tap the message box to see the estimated tokens and cost before sending, across 14 models.
- **Reasoning protocol.** Chat with model `vireax-reason` to run the VIREÁX agent spec in [`vireax_spec.md`](vireax_spec.md): six roles as separate calls, calculations recomputed on the server, an objection ledger, and memory that is only saved when you approve it. See [Reasoning protocol](#reasoning-protocol).
- **Live spending control.** Daily and monthly budgets per provider and overall, a per-request cap, an on/off switch per provider and one switch to stop all spending. Requests that would go over a limit are refused before they are sent.

## Run it

```bash
git clone https://github.com/CV1admin/viraex.git VIREAX
cd VIREAX
VIREAX_URL=http://127.0.0.1:8000 python3 serve.py
```

On first start the server prints a **console token**. On the phone, open `http://notyour:8080` (your machine's Tailscale name), go to **Settings → Chat**, enter the token, then add provider keys under **Settings → Providers**. In Chrome, use ⋮ → **Add to Home screen** to open it like an app.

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
| `ADMIN_TOKEN` | generated | Console token. If unset, one is generated and saved in `console.json` |

## Security

- Provider keys live only in `console.json` on the server, written with `0600` permissions. The app shows the last four characters and never receives the full key.
- `console.json`, `usage.json` and `reasoner.json` are in `.gitignore`. Don't commit them.
- Chats, key changes, budget changes, ingest and reset all need the console token (`X-Console-Token` header).

## API for VIREÁX / GIR

| Endpoint | Purpose |
|---|---|
| `GET /budget/check?provider=openai&cost=0.02` | Ask before spending. Returns `{"allowed": bool, "reason": …}` |
| `POST /usage/ingest` | Record calls made elsewhere: `{"provider","model","input_tokens","output_tokens"}` or a list of them. Send `Authorization: Bearer <console token>` |
| `GET /usage` | Token and cost ledger |
| `GET /config` | Settings, masked keys, prices and live spend |
| `POST /config` | Change settings, keys, budgets or prices (token required) |
| `POST /providers/<name>/test` | Check a key by listing models; no tokens are spent |
| `/api/*` | Chat gateway, OpenAI-style request body |

## Reasoning protocol

`reasoner.py` implements the task protocol in `vireax_spec.md` behind the gateway, so every call uses the stored keys and is checked against the budgets and metered in the ledger like any chat.

1. **Intake** classifies the message and sets the claim, objective and criteria. Simple messages get one direct answer; complex ones get the full protocol (Settings → Reasoner can force it always).
2. **Mirror, Critic, Evidence** run in parallel, plus **Decision** when there are options and **Training** when you want practice. Each sees only the conversation and the task definition, never another role's output.
3. **Verification** recomputes every calculation the Evidence role lists, with a safe arithmetic evaluator, and marks it match or mismatch. Claims the engine can't check are labelled *not checked*; there is no web lookup.
4. **Synthesis** writes the reply in the spec's format for complex analysis and rules on each objection: upheld, answered or unresolved, with the test that would settle it. Objections it doesn't rule on stay unresolved.
5. **Memory** is proposed, never saved automatically. Proposals appear under the reply and in Settings → Reasoner; only approved items are sent to models. You can edit, delete, export or clear them.

The reply's trace shows every call with its model, tokens and cost. If all roles use one model the trace says so: they are separate prompts, not independent models. Set a different model per role in Settings → Reasoner to make them more independent.

**Benchmarks** (Settings → Reasoner) measure improvement in code: log a prediction with a confidence, record the outcome later, and the first N resolved entries form a fixed baseline for Brier score, accuracy and calibration. Criteria can't be edited after creation and outcomes can't be changed once recorded.

A protocol run is 3 to 7 calls. The per-request cap applies to each call; daily and monthly budgets are checked before every call, so a run stops cleanly when one is reached.

| Endpoint | Purpose |
|---|---|
| `POST /api/v1/chat/completions` with `"model": "vireax-reason"` | Run the protocol. With `"stream": true`, progress arrives as `{"vx_event": …}` lines before the reply |
| `GET/POST /reason/config` | Model for all roles, per-role models, always-full switch |
| `GET/POST /reason/memory` | Approved memory and pending proposals; actions `approve`, `reject`, `add`, `edit`, `delete`, `clear` |
| `GET /reason/export` | Memory and benchmarks as JSON |
| `GET/POST /reason/bench` | Benchmarks; actions `create`, `record`, `resolve`, `delete` |

All of these need the console token. Data lives in `reasoner.json` next to `console.json`, written with `0600` permissions and ignored by git. Run the tests with `python3 -m unittest discover -s tests`.

## Prices

Default prices are USD per million tokens, checked on 15 October 2026. The Anthropic prices come from Anthropic's pricing page; the others come from price trackers. Edit them in the app (tap the cost line → **Edit prices**). Check the provider model IDs with **Test key**, which lists each provider's real model names.
