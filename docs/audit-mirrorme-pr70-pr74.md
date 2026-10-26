# Audit: MirrorME PRs #70 and #74 against the routing rule

26 October 2026 · repository `CV1admin/MirrorME-9614ba48`, `main` at `78e3a76` · read-only review

**Rule checked:** VIREÁX, MirrorME and research services make no direct AI-provider calls. Every model call goes through civ-intelligence-layer (the MKONE router), which owns routing, provider keys, retries, fallback and output verification.

**Verdict:** neither PR follows the rule. #70's ideas are worth keeping, but its code calls providers directly. #74 should not merge as it stands: it adds a direct provider route, and two of its own security tests fail at its head commit.

## PR #70 — multi-model critic panel

Head `aad9627`. Its critic lenses and synthesis rules are on `main` (`qviraex/vireax/multi_model.py`).

| Check | Finding |
| --- | --- |
| Provider calls | Direct. Adapters call providers themselves: `anthropic_adapter.py` reads `ANTHROPIC_API_KEY`, `openai_compatible_adapter.py` posts to a configured endpoint. Nothing on `main` refers to civ-intelligence-layer or the router. |
| Provider selection | Chosen inside MirrorME (`ModelRouter` in `qviraex/vireax/router.py`), not by the MKONE router's policy. |
| Keep | The three critic lenses (quantitative, logic, devil's advocate); synthesis rules that forbid settling disagreement by majority vote and make the synthesiser flag rulings on its own earlier contributions; transcript hashing with an audit chain. |
| Recommendation | Port the lenses and synthesis rules into the orchestration service's role prompts in civ-intelligence-layer, where `vireax-reason` already runs through the router with receipts. Don't port the adapters. |

## PR #74 — ARA backend chat

Head `f913854`. Not merged: `ara_adapter.py` is on `main`, but `ara_chat.py`, the bridge route and `AraChatPanel.tsx` are not.

| Check | Finding |
| --- | --- |
| Provider calls | Direct. `run_ara_chat` builds an `OpenAICompatibleAdapter` and calls the ARA endpoint with credentials from the backend environment. |
| Security design | Good: explicit consent flag, bounded input, loopback-only route, transcript labelled as untrusted, errors sanitised, result carries an integrity hash and no truth score. |
| CI | GitHub status couldn't be read from this session. Run locally at the head commit: 25 of 27 ARA and multi-model tests pass; 2 fail (below). The PR's change to `.github/workflows/ci.yml` is already identical on `main`. |
| Failing tests | `test_consent_is_required_and_provider_is_not_called` and `test_oversized_message_is_rejected_before_provider_call` in `tests/test_ara_chat_security.py` get HTTP 500, expecting 403 and 400. |
| Cause | The bridge (`local_bridge/mirrorme_bridge.py`, `/api/ara/chat`) leaves consent and size checks to `run_ara_chat`, the same function that calls the provider. With that function stubbed, nothing rejects the request and the stub's return value fails to serialise. In production `run_ara_chat` still checks before calling, so this is a test-versus-design mismatch, but the tests encode the safer design: reject at the bridge before anything that can reach a provider. |
| Recommendation | Don't merge as is. Move consent and size validation into the bridge (or a pure validation function called before `run_ara_chat`), then route the ARA call through the MKONE router by registering ARA there as a provider, with its credential held by the router. |

## What changed in the VIREÁX Console because of this

- Chats with a provider's model now go through the MKONE router by default (Settings → Providers), with the chosen model as a route hint. Turning that off is an explicit choice in the app.
- Research Mode builds on `vireax-reason`, which already runs through the orchestration service and router, rather than on #70's adapters.

## Limits of this audit

GitHub's API wasn't available for MirrorME from this session, so PR state, reviews and CI runs come from the git refs and a local test run, not from GitHub. Only the ARA and multi-model test files were run, not the full suite or the TypeScript build.
