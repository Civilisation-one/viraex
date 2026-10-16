# VIREÁX Console

A phone chat app for talking to VIREÁX, plus a small AI gateway that holds provider API keys, meters every token and enforces spending limits live.

It runs on the machine that hosts VIREÁX and is reached from the phone over Tailscale. Python 3 standard library only, no dependencies.

## What it does

- **Chat with VIREÁX** with streaming replies, a context-window gauge that drops the oldest turns automatically, and conversations saved on the phone.
- **Talk to providers directly.** Anthropic, OpenAI, Google Gemini, Mistral, xAI and DeepSeek, using keys stored on the server. Model `vireax` goes to VIREÁX; a provider's model goes straight to that provider when its key is saved.
- **Token counter** for all providers: input, output, cached tokens, requests and cost, read from each provider's own usage reports.
- **Request cost calculator.** Tap the message box to see the estimated tokens and cost before sending, across 14 models.
- **Live spending control.** Daily and monthly budgets per provider and overall, a per-request cap, an on/off switch per provider and one switch to stop all spending. Requests that would go over a limit are refused before they are sent.

## Run it

```bash
git clone https://github.com/Civilisation-one/VIREAX.git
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
- `console.json` and `usage.json` are in `.gitignore`. Don't commit them.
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

## Prices

Default prices are USD per million tokens, checked on 15 October 2026. The Anthropic prices come from Anthropic's pricing page; the others come from price trackers. Edit them in the app (tap the cost line → **Edit prices**). Check the provider model IDs with **Test key**, which lists each provider's real model names.
