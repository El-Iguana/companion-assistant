# Cantinero — Project Context

**Cantinero** — *El Iguana's bartender, at your service.* A self-hosted **voice assistant on
character cards**: TTS (Kokoro / Piper) + STT (faster-whisper), hands-free with wake
word and barge-in, a face from a **VRM avatar** (else a portrait), a **desktop shell**, and
**assistant memory** (standing instructions, facts, task notes). FastAPI + uvicorn in a Podman
container, talking to **KoboldCPP** (text), its one backend, on the shared `ai-net` network.
Everything local; no external services, no database.

**Split from El-Iguana/companion on 2026-11-07.** This repo (`El-Iguana/companion-assistant`) was
cloned with companion's full history and trimmed to the assistant half. The sibling `../companion`
is the **RPG chat** (roleplay, relationships, narrator, story memory; no voice, VRM or desktop).
The two are separate products now: fixes move between them by cherry-pick, if at all. Removed here:
the `chat_mode` switch (every card is an assistant), the relationship system and presets/scenarios,
the narrator / Continue / Write for me, the companion memory pipeline (rolling story summary,
`CharacterMemory`, semantic recall, story memory) and the baked embedding model. JSON copied over
from companion still loads (pydantic ignores the dropped fields; `narrator` messages are never
prompted; a session's old `memory.summary` is never injected and the next fold clears it).

**Names.** The product name the user sees is **Cantinero** (it was Pantheon, and *La Cantina*
before that). Repo, image, container and `stack` name are **`companion-assistant`**, port **7867**.
**Internal identifiers still say pantheon** — `PANTHEON_*` env vars, the `pantheon_web` package,
`appcode/pantheon.py` and its `Pantheon` class / `APP_ENTRYPOINT`, the `/pantheon` URL path,
`/pmedia` `/pdesk` `/pstatic`, `window.PantheonVoice`, the compose `pantheon-koboldcpp` image,
`COMPANION_ADMIN_PASSWORD`, `pantheon.css`, the desktop shell's file names and D-Bus ids.
Renaming them is deliberately deferred; don't half-rename.

### Vocabulary (user-facing copy)

| the UI and help say | the code says |
|---|---|
| **the Staff** — the library of assistant cards; each card is a **bartender**. Creating one is **Hire** | characters, `CharacterCard`, `cards` |
| **on shift** — the bartender you are talking to: the desktop's `desktop_card_id`, else whoever you talked to last, else Mira (`bff/shell.py` `on_shift`) | the active / most recent card |
| **the Menu** — what the staff can do beyond talk; a skill is **on the menu**, enabling one is **adding it to the menu**. The DJ (Media via Orpheus) is on the menu (planned) | skills, `SKILLS_PLAN.md` |
| **standing orders** (help text) | directives (`AssistantMemory.directives`) |

**Staff are assistants, not roleplay characters (2026-11-23).** The Staff studio has Basics,
Personality & tone, Greetings, Lorebook, 3D avatar, Voice and Advanced (system prompt only). Gone
from it: Background (`scenario`), Example dialogue, Post-history instructions, Creator, Version,
Tags, and everything sprite (appearance prompt, expression generation, the sprite/VRM switch, the
sprite profile picture). Those fields stay on the card, unshown, so V2/V3 export round-trips; the
prompt no longer injects `scenario`, `mes_example` or `post_history_instructions` (text nobody can
see or edit). **Voice & tone**: `CharacterCard.tone` (`Tone`: warmth, formality, playfulness,
detail, femininity, each −1..1, clamped) → one "Voice and tone" line beside the personality
(`prompt_builder.tone_note`, silent near 0). **Emotions**: `expressions.ASSISTANT_EMOTIONS`
(neutral, happy, amused, curious, thoughtful, surprised, confused, concerned, apologetic,
grateful, proud, relieved, sympathetic; no love, anger, fear…) drive the reply's `[expr:x]` beats,
the classifier fallback, the VRM face, gestures and arm poses, for a card **with a 3D avatar**
(`card_emotions`); a card without one shows its static portrait and gets none. Before this, only
sprite cards got beats, so a VRM-only card (Mira) never moved its face or arms on emotion.
**Sprites and ComfyUI are gone from the code too (2026-11-23):** the generation endpoints and
jobs, the ComfyUI client and `COMFYUI_URL`, rembg and its baked models (~340 MB of the image).
An older card's sprite blobs stay in its JSON; the only thing that still reads them is
`present.portrait_b64`, so a card whose picture was a sprite keeps it.

Taglines: *"Pull up a stool. What'll it be?"* where the user is invited in (login, the Staff
page's hero, the rail); *"El Iguana's bartender — at your service."* where the app is described
(frontend.json, the image label, README, the Guide). Account and user management stay plain.
Model-facing prompts and tool definitions don't use this vocabulary.

**The brand image** is El Iguana behind the bar (fez, cigar, old fashioned). The original is the user's
`~/Pictures/eliguana/caninero.png` (1254², not committed). Everything below is cut from it: the head
crop `static/brand/cantinero-logo.png` (256², the rail logo and the sign-in mark), `favicon.png` (64²)
and `apple-touch-icon.png` (180²), the tray icon `desktop/icons/cantinero.png` (128²), and the README
banner `docs/cantinero.jpg` (900², not in the image). `static/` is public, which is why they live there:
the sign-in page shows the logo before anyone is signed in. pytincture owns the page's `<head>`, so the
favicon is added by `appcode/pantheon.py` `_set_favicon()`, and by `login_page._HEAD` on the sign-in page.

**Mira** is the example bartender: `seed/characters/mira.json`, the user's own Mira as of 2026-11-24
(fixed id `mira`, Kokoro `af_heart`, wake word "Mira", voice & tone set, the DJ and Memory on her Menu,
avatar **`pix.vrm`** with its rendered still as her profile picture). **Pix** was made by the user (El-Iguana) in
VRoid Studio; the bundled `data/vrm/pix.vrm` is their `pix_1.vrm` with only the VRM license metadata changed
(author El-Iguana, commercial use allowed, redistribution and modification allowed). `baseline.vrm` (pixiv's
redistributable sample) stays bundled for other cards and the avatar test page. `main._seed_library()` copies
Mira into a library only when it is created (first-run ADMIN, `create_user`), never again, so deleting her
sticks. `_vrm_dir()` copies each bundled model (`BUNDLED_VRMS`) into any library's `data/vrm/` once, each with
its own marker (`.baseline-seeded`, `.seeded-pix.vrm`), so existing libraries got Pix too. A bundled model must
allow redistribution and commercial use (`test_seed_and_legacy`). Her original model (Vita) is
"Redistribution_Prohibited" and must never be bundled.

The page is **pytincture + wapyt** (Python in the browser, `appcode/`), laid out after Emberfolk;
voice and the 3D avatar are two JavaScript islands (`static/js/voice.js`, `static/js/vtuber.mjs`).
Plan and decision log in **`PYTINCTURE_PLAN.md`**.

## Running

```bash
./run-podman.sh              # build (first run) + start: http://127.0.0.1:7867/
./run-podman.sh --rebuild    # REBUILD after ANY code/static change (baked into the image)
# logs: podman logs -f companion-assistant ; stop: podman stop companion-assistant
```

**`http://<host>:7867/`, any device on the LAN, plain HTTP.** Cantinero is a local product for
whoever installs it; security against the LAN is not a goal. pytincture's
`allow_development_auth_origin` mode signs users in over HTTP on whatever address the browser used,
but answers 403 to non-loopback clients, so `service.LanAsLoopback` (outermost) presents every
client as 127.0.0.1 — the spike. The container publishes `0.0.0.0:7867`; `localhost` is redirected
to `127.0.0.1` (`service.LocalhostRedirect`) so this computer keeps one sign-in. The microphone
needs a secure context, so voice input works on this computer only, and only at `127.0.0.1`
or `localhost`: opened by its network name or IP (`http://amd-halo.local:7867`), even here,
the page has no `navigator.mediaDevices`. voice.js `micBlocked()` says so in the mic toasts and
Settings' "Find microphones" (it used to be a bare "TypeError").
**HTTPS for other devices' microphones (#7, 2026-11-08):** `run-podman.sh` also serves the app over
HTTPS on **7868** (`PANTHEON_HTTPS_PORT`; 0/unset = off, so compose installs stay plain), one process
with two uvicorn listeners (`service.py __main__`; the HTTPS one has `lifespan="off"`). The
certificate comes from Cantinero's own CA in `data/tls/` (`pantheon_web/tls.py`, `openssl` CLI): a
10-year P-256 CA, **name-constrained** to `localhost`, `.local`, the single-label host name it was
made with and private IPv4 nets, so a copy of its key can't impersonate a real site (a forged
`www.bank.com` cert fails to verify, tested). The server cert (397 days) covers
`PANTHEON_TLS_NAMES` (run-podman.sh: `hostname -s`, `NAME.local`, `hostname -I`), keeping only names the
CA may vouch for (public IPv6 is dropped and logged; one outside name would void the whole cert), and
is remade on start when the names change (DHCP) or <30 days are left; the CA is never remade.
Devices trust the CA once from **`http://NAME.local:7867/ca`** (`pantheon_web/tls_page.py`: public,
plain HTTP, steps for Android/iOS/Windows/Mac/Linux, SHA-256 fingerprint, `/ca.crt`), then use
`https://NAME.local:7868/` (or the IP: Android often can't resolve `.local`). The mic message points
there. Tested in a test build: curl verifies the chain by name and IP with the CA and refuses
without it; a browser signed in over HTTPS by IP, had a secure context and sent a hands-free
utterance. Not yet tried from a real phone. Tests: `tests/test_tls.py`.
`frontend.json` declares `"https_port": 7868, "https_setup": "/ca"`, so the ai-stack dashboard
links Cantinero over HTTPS (at the LAN address even when the dashboard is opened as localhost)
with a "Set up a device for HTTPS" link to `/ca`. Accounts are the app's own (`pantheon_web/auth.py` checks
them with `services.auth`); the session cookie key is `data/auth/pytincture.key`.

The container runs **`service.py`**: `main` (the app itself — accounts, data, clients, every
handler) plus the pytincture app, whose BFF classes call `main`'s handlers directly. `main.app`'s
route table is **no longer served**; it stays as the handlers' contract and for the unit tests.
`/desktop` is the desktop avatar's page (`pantheon_web/desktop.py`, below).

```bash
# host-side dev against a THROWAWAY library — never the real data/:
uv venv --python 3.13 .venv && uv pip install --python .venv/bin/python -r requirements.txt pip pytest \
    ~/Development/Pytinc/wa_pytincture_widgetset   # or git+https://github.com/WAwesome-AI/wa_pytincture_widgetset.git@<WAPYT_REF>
PYTHON=$PWD/.venv/bin/python ~/Development/Pytinc/wa_pytincture_widgetset/scripts/dev_wheel.sh appcode
PANTHEON_DATA_DIR=/tmp/cantinero-dev scripts/web-dev.sh start  # :7877 (PANTHEON_DEV_PORT), pidfile;
                                                                # stop|restart|log; refuses the real data/
PANTHEON_URL=http://127.0.0.1:7877 PANTHEON_USER=… PANTHEON_PASS=… \
  CHROME=~/.cache/ms-playwright/chromium-1243/chrome-linux64/chrome \
  uv run --with playwright python tests/smoke_web.py      # every screen, fails on any console error
.venv/bin/python -m pytest -q          # 63 tests; or e.g. tests/test_chat_stream.py tests/test_seed_and_legacy.py
```

| var | default | what |
|---|---|---|
| `PANTHEON_PORT` | 7867 | listen port **and** the port in the address bar — publish it on the same number |
| `PANTHEON_BIND` | 127.0.0.1 | listen address; the image sets 0.0.0.0 and publishes on 127.0.0.1 only |
| `PANTHEON_DATA_DIR` | `./data` | another library (dev/test); read by `main.py` |
| `KOBOLD_URL` | `http://koboldcpp:5001` | the backend |

Health: `GET /api/health` (public, `{"ok": true}`) — what `stack status` and the compose
healthchecks probe. `stack companion-assistant` opens `http://localhost:7867/`, which redirects.

Prereqs: KoboldCPP (ai-stack's, or `~/Development/ai_ecosystem/koboldcpp/start.sh`).
**Data (`data/…`) is a mounted volume**, so editing card/session/memory JSON is live; **code
is baked in — rebuild after edits.** It runs beside the RPG chat (`companion`, :7861); both share
the backends. `podman exec` needs `-i` to receive a stdin heredoc.

### Installing elsewhere: compose (2026-09-26)

**INSTALL.md** is the user guide: Windows/macOS/Linux, Docker or Podman. `run-podman.sh` (what
`stack companion-assistant` runs) is unchanged and still the workstation path. Compose is for everyone else:

| file | what |
|---|---|
| `compose.yaml` | service + container `companion-assistant`, `127.0.0.1:${PANTHEON_PORT:-7867}`, named volume `companion-assistant-data`, backends at `host.docker.internal` |
| `compose.koboldcpp.yaml` | KoboldCPP container `companion-assistant-koboldcpp` (`backends/koboldcpp/`, official CUDA binary) + `KOBOLD_URL=http://koboldcpp:5001` |
| `compose.gpu.docker.yaml` / `compose.gpu.podman.yaml` | its GPU: `deploy…devices` vs CDI `nvidia.com/gpu=all` + `label=disable` |
| `compose.ai-stack.yaml` | join external `ai-net`, backends by name |
| `compose.host-network.yaml` | standalone (not an override): Linux, backends on 127.0.0.1; uvicorn binds 127.0.0.1 itself |

`manage.py`: `backends`, `probe HOST PORT`, `users`, `reset-password [--create] [--password-stdin]`.
It writes `data/auth/users/<id>.json` directly with `services.auth`, so keep it in step with
`_save_user` and the scrypt params.

Traps, all measured:

- **Podman ignores Docker's GPU form.** `deploy.resources.reservations.devices` gives the container
  no GPU and no error (`nvidia-smi` not found), so there are two GPU files.
- **From a bridge network, `host.*.internal` does not reach 127.0.0.1-only host services**
  (connection refused; an all-interfaces port is reachable). Hence `compose.host-network.yaml`
  and `manage.py probe`.
- **Restoring into a volume after the first start duplicates ADMIN.** The first start seeds an
  account; the backup brings another with the same name. Restore = `compose create`, `compose cp`,
  then `up`.
- **VRM uploads: up to `vrm.MAX_BYTES` (120 MB), streamed** (2026-11-23). pytincture caps every
  request body (16 MiB by default) in front of Cantinero's own limit, so models over 16 MiB used to
  fail with a bare 413. `service.py` passes `max_request_body_bytes` in the `PytinctureConfig`:
  given a config object, pytincture uses only its values and **ignores** the
  `MAX_REQUEST_BODY_BYTES` environment variable (an env-only fix silently did nothing).
  `main.upload_vrm` streams to `<models folder>/.upload-*.part` 1 MiB at a time, stops past the limit,
  audits from the header only (`vrm.audit_file` reads the glb header + JSON chunk, never the
  textures), renames into place, and leaves nothing behind on refusal. The Studio checks the size
  before sending. Tests: `tests/test_vrm_upload.py`.
- **A new named volume is filled from the image**, which is how `data/vrm/baseline.vrm` and `pix.vrm` reach
  compose installs (`COPY` in the Containerfile, re-included in `.containerignore`). A bind-mounted
  `data/` hides it.
- The old compose healthcheck curled `/api/status`, which is behind login (401) and so was always
  unhealthy; both now probe the public `/api/health`. Podman drops the Containerfile `HEALTHCHECK` without
  `--format docker`, so compose carries its own.
- `llm-models/` and `voices/` are mounted `:z`; only ever point those at dedicated folders.
- **amd64 is pinned in `run-podman.sh`, never in the Containerfile.** The workstation build
  passes `--platform linux/amd64` so a wrongly-cached base can't slip in (a `python:3.12-slim`
  cached as arm64 had Iguana running under emulation until 2026-10-27). Compose installs build
  for their own machine — Apple Silicon included — so the Containerfile must stay unpinned.

### The user's own files (USER_DATA_ROOT_PLAN.md, 2026-12-06)

The 3D models a user imports and the dance clips they add live in the JotunheimPress user data
root, **`~/jotunheimPress/companion-assistant/models/`** and **`…/dance/`** (`services/userdata.py`;
jp-parent `docs/design-user-data-root.md`), so they survive `stack frontend remove` and can be
copied in and out with a file manager. Everything else (accounts, characters, sessions, memory,
settings, and the bundled models and clips) stays in `data/`.

- **Root:** `JOTUNHEIM_USER_ROOT`, else `~/jotunheimPress` on a host. `run-podman.sh` mounts it at
  `/root/jotunheimPress` and sets the variable; the stack passes the host path. A container
  started without it (compose) has no user folder: everything stays in `data/`, as before.
- **Lookup:** user folder first, then `data/` (`main._vrm_dirs` / `_vrm_find`, `dance.folders`);
  a name in both is the user's, listed once. Imports and `scripts/dance/convert.py` write to the
  user folder, made then; an import is renamed if its name is taken in either folder.
- **Moving old imports:** `run-podman.sh` moves a `.vrm` from `data/vrm/` or a clip from
  `data/dance/` that is neither bundled nor marked `.seeded-<name>`, once; a name already in the
  user folder stays in `data/` and is named.
- Tests: `tests/test_user_files.py`, `tests/test_run_podman.py`; `conftest.py` points
  `JOTUNHEIM_USER_ROOT` at a throwaway folder.

## Container topology

| Container  | Network         | Address                         | Role         |
|------------|-----------------|---------------------------------|--------------|
| companion-assistant | ai-net | `127.0.0.1:7867`     | this app      |
| koboldcpp  | ai-net | `koboldcpp:5001`                | LLM text gen |

## File structure

```
main.py                 # every handler + JSON file store (_save/_load/_list, memory helpers, _seed_library);
                        #   its FastAPI route table is not served (service.py is) — the BFFs call the handlers
service.py              # the server: pytincture app + /pmedia + /desktop + /api/health; localhost -> 127.0.0.1
run.py                  # dev launcher (service:app, autoreload, :7867)
models/schema.py        # Pydantic models (below)
services/
  kobold.py             # KoboldCPP client. chat_generate_stream() = OpenAI SSE + auto-continue (2 rounds)
  card_io.py            # V2/V3 PNG (tEXt chara/ccv3) + JSON import/export
  prompt_builder.py     # macros, DEFAULT_ASSISTANT, lorebook scan, memory + date/time, the trailing note
  context.py            # the context window: muninn.context + this app's CONTEXT_SIZES
  memory.py             # what the assistant fold shares: needs_summary, the transcript, fold_budget (the fold runs on muninn.fold.drive)
  assistant_memory.py   # assistant memory: directives + facts + task notes (fold, extract, block)
  expressions.py        # the assistant emotion set, valence, classify() a reply, card_emotions()
  tts.py                # local TTS (ONNX/CPU) — Kokoro + Piper (`piper:<name>`), text -> WAV, strips *action* narration
  stt.py                # local faster-whisper STT (base.en, CPU int8) — audio bytes -> text; WAV decoded
                        #   in-house (PyAV 19 breaks faster-whisper 1.2's decoder — see _wav_samples)
  auth.py               # scrypt password hash + HMAC-signed session token (stdlib only)
                        # Muninn (context, fold, facts, emotion, text) is a dependency: JotunheimPress/muninn,
                        #   public MIT, pinned to a release tarball in requirements.txt (v0.1.0a5). Fix
                        #   bugs there and bump the tag; the notes fold runs on muninn.fold.drive.
appcode/                # pytincture modules_path: pantheon.py (the page), ui/ (screens), bff/ (BFF classes),
                        #   static/pantheon.css (served at /pstatic), wapyt-99.99.99-*.whl (git-ignored)
pantheon_web/           # server-side plain modules (never shipped to the browser): auth (login hook) ·
                        #   tls + tls_page (HTTPS for other devices: local CA, /ca, /ca.crt) ·
                        #   login_page · media (/pmedia: images, export, import, VRM list/file/upload, tts, stt,
                        #   avatar.vrm, help.html) · desktop (/desktop + /pdesk/*) ·
                        #   present (shared formatting) · assets/help.html (the in-app guide)
static/js/voice.js      # voice island: read-aloud + lip-sync, PTT, mic capture, barge-in; loads vtuber.mjs.
                        #   Its hands-free decisions run in Python when the page plugs in a brain (below);
                        #   the desktop window (no Pyodide) still uses voice.js's own copy of the rules
appcode/ui/voicecore.py # hands-free rules in plain Python (no browser imports, unit-tested, #5): energy
                        #   segmenter + pre-roll, half duplex / strict / deferred barge-in, wake word +
                        #   continuous conversation, self-hearing check, WAV
appcode/ui/mic.py       # plugs voicecore into voice.js (PantheonVoice.useBrain / brainOps), page-wide
static/js/vtuber.mjs    # 3D avatar renderer (three.js + three-vrm, vendored in static/vendor/), avatar:* events
static/js/desktop.js · static/css/desktop.css   # the desktop avatar's page, on voice.js
static/avatar-test.html # avatar tuning harness (reads /pmedia/vrm; sign in first)
desktop/                # the native shell: transparent GTK4 + WebKitGTK window on /desktop, tray (desktop/README.md)
tests/smoke_web.py      # Playwright smoke test (WRITES: run on a scratch library); fake mic;
                        #   PANTHEON_VOICE=1 (+ PANTHEON_FAKE_AUDIO=speech.wav) adds TTS/STT steps — container only
tests/test_messages.py  # message edit/delete/truncate vs. the summary and sweep marks
tests/test_chat_stream.py # chat stream keep-alive + the after-done memory job vs. concurrent turns/edits
tests/test_context_budget.py # context window: backend probe, Settings clamp, history trim, fold budget
tests/conftest.py       # stubs kobold.context_limit (8192) so no test probes a real backend
scripts/web-dev.sh      # run the app host-side against a scratch library (:7877)
scripts/vrm/            # Blender + VRM Add-on: custom expressions, texture repaint (built Butler2/3) — README.md
data/auth/  secret · users/<uid>.json                    # accounts + signing secret (global)
data/u/<uid>/  characters/ personas/ sessions/ settings/ assistant/  # per-user isolated library
data/vrm/               # the bundled avatar models, shared by all users; baseline.vrm and pix.vrm (Mira's) are tracked
~/jotunheimPress/companion-assistant/models/  # models the user imports; dance/ = clips they add (services/userdata.py)
seed/characters/        # example cards put into every NEW library (mira.json); baked into the image
models/kokoro/          # baked: kokoro-v1.0.onnx + voices-v1.0.bin (TTS)
models/piper/           # MOUNTED ro from ../jarvis — one .onnx + .onnx.json per Piper voice
models/whisper/         # baked: faster-whisper base.en (CTranslate2) — STT
MEMORY.md               # memory reference — the assistant pipeline, its fold, injection, the eval
MEMORY_PLAN.md          # memory design + decision log from before the split (companion phases are history)
PROMPT_BUDGET.md        # shared: what's in a prompt, overflow behavior, eviction plan (steps 1+3 built)
SKILLS_PLAN.md          # the Menu (skills) via tool calling: System Info + Media via Orpheus (Phase 0 done)
eval/                   # NOT baked into the image — `podman cp eval companion-assistant:/app/eval` to run
  assistant_memory/     # 5 labelled fixtures + runner + RESULTS.md (see MEMORY.md § The eval)
  assistant_replies/    # probe set for assistant reply style (narration, closing offers)
```

## Auth / multi-user (privacy)

Login-gated, role-based, per-user isolated libraries.
- **Accounts** (`models.schema.User`): `data/auth/users/<uid>.json`; password = **scrypt** hash + per-user
  salt (`services/auth.py`, stdlib — no bcrypt dep). Roles: **`admin`** | **`user`**.
- **Session**: pytincture's signed session cookie (key `data/auth/pytincture.key`), claims
  `user_id/username/role` (`AUTH_SESSION_CLAIM_KEYS`). Sign-in is pytincture's form (restyled by
  `pantheon_web/login_page.py`) checking the app's accounts through `AUTH_USER_AUTHENTICATOR =
  pantheon_web.auth.authenticate`. **`ctx_for(claims)` re-reads the account on every call**, so a
  deleted or demoted user loses access at once. BFF calls carry pytincture's CSRF check; the plain
  `/pmedia` and `/pdesk` POSTs mirror it (`_require_csrf`, `X-CSRF-Token` from the CSRF cookie).
  (`services/auth.py`'s HMAC token, `data/auth/secret` and main's `current_user` belonged to the
  classic page's cookie and are unused by the page now.)
- **Isolation**: every handler resolves a per-request **`Ctx`** → `data/u/<uid>/{characters,personas,
  sessions,settings,assistant}`. Users never see each other's data. (`_load/_save/_list` take
  the Ctx's folder; settings/memory/persona helpers take `cur`.)
- **Admin-only**: user CRUD + password reset (Settings → Users; `bff/account.py`); guards against deleting yourself or the last admin
  (deleting a user removes their whole `data/u/<uid>` library). Normal users manage only their own libraries.
- **Seed + migrate (first run)**: `_seed_and_migrate()` creates **ADMIN** (with Mira, `_seed_library`) and moves any legacy flat
  `data/<subdir>/*` into the admin's library so nothing is orphaned. The password comes from
  `COMPANION_ADMIN_PASSWORD` if set, else `_seed_password()` mints a random one and
  `_announce_seed_password()` prints a startup banner + writes `data/auth/INITIAL_PASSWORD` (0600) —
  the container runs detached, so stdout alone isn't findable enough. **Never reintroduce a constant
  here:** this repo is shared, and a literal would be the known default admin credential of every
  install (and the app answers on the whole LAN). Seeding only runs when no users exist.
- **Frontend**: signed out, every page route goes to `/pantheon/login` (and `/desktop` returns to
  itself after sign-in via `session["return_to"]`); a BFF answer with `signed_out` sends the page
  there too (`ui.common.failed`). The rail foot shows the account and Sign out.
- **Volume**: the whole `data/` is now a single mount (bind mount in `run-podman.sh`, the `companion-assistant-data` volume in `compose.yaml`) so `data/u`,
  `data/auth`, and per-user subdirs all persist — no more per-subdir mount list to keep in sync.

## Data model (models/schema.py)

- **CharacterCard** — V2/V3 spec fields (`description`, `personality`, `first_mes`,
  `alternate_greetings`, `system_prompt`, `character_book`, `nickname`, …; `scenario`,
  `mes_example`, `post_history_instructions`, `tags`, `creator` are kept for export but neither
  shown nor prompted). Local: `image` (base64 portrait), `tone` (voice & tone sliders), `figure`,
  `appearance` / `expressions` / `expr_*` (left over from sprites; read only for an old sprite
  profile picture),
  **`tts_voice`** (Kokoro id or `piper:<name>`), **`tts_speed`** (0.5–1.5 speaking
  pace, 1.0 = the voice's own tempo; Kokoro multiplier / inverse Piper `length_scale`),
  **`wake_word` / `sleep_phrase` / `farewell`** (per card; blank = the global setting),
  **`vrm` + `avatar_mode`** (`vrm` when a model is chosen; `sprite` is the stored name for "no
  3D avatar, show the portrait"),
  **`portrait_source`** (`""` auto = portrait else an old neutral sprite | `image` | `sprite` (older cards) + `portrait_sprite`
  | `vrm` = `vrm_still`, a PNG of the model rendered in the browser by `vtuber.mjs` `captureStill()`,
  taken from `vrm_still_of`) — the Studio's "Profile picture"; `present.portrait_b64()` is the one
  place that picks, so `/pmedia/card/{id}.png` and `has_portrait` follow it everywhere. A missing
  source falls back to auto. The Studio retakes the still on save when the assigned model changed.
  Every card gets **`DEFAULT_ASSISTANT`** (no invented setting; a custom `system_prompt` replaces it)
  and a trailing **`ASSISTANT_FORMAT_NOTE`** after the history — the system
  block loses to the transcript, and a session whose history already contains narrated replies keeps
  producing them however firmly the system prompt forbids it (measured on a live 139-message session:
  3/6 replies narrated without the note, 0/6 with). It names the transcript's style as a habit to
  ignore, which is the part that works.
  **Everything after the history is one system message ending in `focus_note()`**, which quotes the
  latest user message back. Four separate trailing blocks used to sit between the user's line and the
  reply, and the model answered them instead (measured: unprompted date/time in 7/15 assistant
  replies before, 1/15 after). The exact time trails only when asked; the date sits in the system block.
  `kobold.chat_generate_stream` continues a cut-off reply by **assistant prefill**, never a fake
  "Continue." user turn (that produced a recap glued onto the reply, 3/5 cut-off replies).
  The same note also bans closing offers of help, initiative questions, and any mention of a body,
  senses, hardware or location. `prompt_builder.strip_initiative_question()` then removes a
  trailing courtesy question in code — measured, the prompt rule alone moved it 9/15 -> 8/15 and
  the strip took it to 1/15 (`eval/assistant_replies/`). Clarification questions survive; only
  "anything else?" forms are removed.
  **`DEFAULT_ASSISTANT` composes for the ear** — spoken prose, no markdown/tables/lists, numbers as
  words — because replies are spoken. A custom `system_prompt` drops that too; say it there.
  Lorebook entries are kept (keyed injection is useful for an assistant's reference notes); their
  old `min_stage` relationship gate is gone and the Studio drops it on save.
- **Persona** — the `{{user}}` card (`name`, `title`/role, `description`, `background`, `image`, `is_default`);
  role+background injected as "About {{user}}". Sidebar has a personas list + editor; one active (default) at a time.
- **ChatMessage** — `role`, `content`, `expression`, `swipes[]`, `swipe_index`, `swipe_expressions[]`.
- **MoodState** — running `valence` (−1…1) + `mood` label (session-level, short-term).
- **AssistantMemory** — the memory store, `data/u/<uid>/assistant/`: `_shared.json` (the user's facts,
  all-bartender directives, what was forgotten) + `{cid}.json` (her directives, notes, fold marks).
  `directives[]` (standing instructions, OBEYED), `facts[]` (things known), `notes[]` (terse task
  state, changed by number each fold), `swept_sessions`. **No summary, no relationship, no scene.**
  Served by `services/assistant_memory.py`. Injection puts directives FIRST and never truncates
  them. **→ `MEMORY.md` for the mechanics, `MEMORY_PLAN.md` Phase 6 for why.**
- **ChatSession** — `messages`, `memory` (MemoryState: `pinned` is legacy, moved to the shared facts; `last_summarized_index` =
  how far the fold has read; `summary` only survives from companion-era sessions), `mood`
  (MoodState), `generation` (GenerationConfig, `max_tokens=220`), `character_id`, `persona_id`.

## What the server answers

```
/pantheon/…                                the page (pytincture): login, the app, its BFF calls
/                                          -> /pantheon (pytincture's own redirect)
GET  /api/health                           {"ok": true} — public; stack + compose healthchecks
/pmedia/…                                  pantheon_web/media.py: card/expression/persona PNGs, card export,
                                           import, VRM list/file/upload/avatar.vrm, tts, tts-sample.wav, stt, help.html
/desktop  ·  /pdesk/{state,open,chat,sweep,settings}    pantheon_web/desktop.py (the desktop avatar)
/static/… · /pstatic/…                     islands + vendored three.js · the page's stylesheet
```

Everything but `/api/health`, `/static` and the login page needs the session; POSTs need the CSRF
header. Any other Host than `127.0.0.1` gets a 400 from pytincture (`localhost` is redirected first).

## Handlers (main.py — not served; the BFFs call them)

The paths are the handlers' historical routes, kept because they name each handler and the unit
tests use them; nothing listens on them. User management requires admin (403).
```
POST /api/me/password                      change own password (needs current)
GET/POST /api/users ; DELETE /api/users/{id} ; POST /api/users/{id}/password   ADMIN only
POST /api/users/{id}/copy                  ADMIN: clone characters/personas from your library into theirs
                                           (new ids; portrait/voice/VRM ride along)
GET  /api/status                           KoboldCPP {online, version, model, context}
POST /api/tts ; GET /api/tts/voices        local TTS (text→WAV) / 54 Kokoro voices + any `piper:<name>`
POST /api/stt                              local faster-whisper STT (multipart audio → {text})
GET/PUT /api/settings                      per-user app settings (hands_free, wake_word, VAD tuning, disable_thinking, context_limit, memory fold)
# cards
GET/POST /api/cards                        list (trimmed) / create
POST /api/cards/import                     import PNG/JSON card (multipart)
GET/PUT/DELETE /api/cards/{id}             full card ops
GET  /api/cards/{id}/export?version=2|3    download PNG card
# personas
GET/POST /api/personas ; PUT/DELETE /api/personas/{id}
# sessions + chat
GET/PUT /api/sessions/{id}/memory          the chat's MemoryState (a PUT of legacy `pinned` adds to the shared facts)
GET/PUT /api/assistant-memory?character_id=&persona_id=   assistant store (directives[] + facts[] + notes[]); round-trip by id
POST /api/sessions/{id}/sweep              a chat ended: fold all of it into assistant memory (idempotent)
GET  /api/sessions ; POST /api/sessions    list / create ({character_id, persona_id?, greeting_index?})
GET/DELETE /api/sessions/{id} ; DELETE /api/sessions/{id}/messages
PUT  /api/sessions/{id}/swipe              select swipe + reclassify emotion -> {expression}
PUT    /api/sessions/{id}/messages/{mid}            edit one message (a reply: the swipe shown)
DELETE /api/sessions/{id}/messages/{mid}            delete one (not the greeting)
POST   /api/sessions/{id}/messages/{mid}/truncate   drop everything after it ("Save & resend")
       — all three keep memory.last_summarized_index and the bartender's swept_sessions mark
         consistent; a truncate below the fold mark resets it, like clearing (tests/test_messages.py)
POST /api/chat                             SSE stream; done carries {message_id, expression, mood, valence}
```

## How it works

- **Chat:** `build_messages()` assembles system (card system prompt or `DEFAULT_ASSISTANT` + persona
  + lorebook + character block + assistant memory + today's date) → history (`char`
  and `user` messages only) → `post_history_instructions` → **one trailing note** (exact time when
  asked, expression beats, `ASSISTANT_FORMAT_NOTE`, the retake note, then
  `focus_note`); streams via `kobold.chat_generate_stream()`. A stop sequence on the user's turn is
  added. After the reply: strip bare labels, the courtesy question and the closing offer; pick the
  expression (inline tag, else classify, for a card with a 3D avatar); update mood; save; send `done`
  — then the memory fold in the background (`_memory_job`, see Conventions).
- **Swipes:** alternates per message; each swipe's emotion cached in `swipe_expressions`. `▶` past the end regenerates.
- **Cards:** `card_io.py` reads/writes the PNG `chara`(V2)/`ccv3`(V3) tEXt chunk.
- **Expressions:** `expressions.py` — the assistant emotion set (`ASSISTANT_EMOTIONS`), and
  `classify()` picks one via KoboldCPP when the reply carried no `[expr:x]` beat. Only for a card
  with a 3D avatar (`card_emotions`): the VRM face, gestures and arm poses follow it. Expression
  sprites (ComfyUI img2img / Flux Kontext, rembg cutouts) were removed on 2026-11-23; their history
  is in git and `vtuber-upgrade-plan.md`.
- **Mood/valence:** per reply, `EMOTION_VALENCE` → running `session.mood` via EMA; **neutral holds**.
  Driven by the reply's emotion (an inline `[expr:x]` tag, else the classifier), so a card without
  a 3D avatar keeps a neutral mood. No header meter: the mood sets the avatar's resting face.
- **Memory: `MEMORY.md` is the reference.** One pipeline: `AssistantMemory` — directives, facts,
  task notes. Facts are shared by every bartender; notes and her own directives belong to her
  (a fact may be tagged to one persona). When `summarize_after`
  un-folded messages pile up, `_maintain_memory` folds all but `keep_recent` of them
  (`assistant_memory.fold`: notes changed by number, directives/facts extracted from the user's turns
  only) and moves `last_summarized_index`, so those turns leave the prompt. **Ending a chat saves
  it** (`POST /sessions/{id}/sweep` folds everything, recent turns included): leaving it, a new
  chat, the hands-free conversation ending, the page or desktop window closing; the server also
  sweeps after 10 quiet minutes and catches up at startup (`MEMORY.md` → *When a sweep runs*).
  No summary, no semantic recall: core facts sit in the system block, others are recalled per turn
  by keyword after the history (`memory_for_turn`).
  Budget-capped, oldest auto entries evicted first, editable in the chat's ⋮ → Memory modal.
  Deleting a character deletes her memory; deleting a persona deletes the facts tagged with it
  (`_forget_pairings`).
- **Storage:** plain JSON under `data/`, UUID ids.

## Frontend map (appcode/ + the islands)

Python in the browser (Pyodide + wapyt). **Gotchas that cost time:** BFF modules are re-executed per
call (no state; import plain modules inside methods; never import one BFF from another — shared
helpers go in `pantheon_web/present.py`); async exports are awaited directly, sync ones get `_async`;
never destroy a proxy inside its own callback; `overflow: clip`, not `hidden`, on fixed-height boxes
(`focus()` scrolls `hidden` ones).

| file | what |
|---|---|
| `pantheon.py` | the shell: 292 px rail (tile nav Staff/Hire/Chats/Personas/Settings, Recent chats, Staff with who is on shift, persona menu, theme swatches, sign out), top bar (search, KoboldCPP status, Hire), hash routing, mobile drawer, `end_chat` (save a chat to memory when it ends); loads `pantheon.css` and `voice.js` |
| `ui/discover.py` · `ui/profile.py` | the Staff page (route `discover`: hero with who is on shift, search, tags) · profile modal (greetings, start / continue, export, copy to user) |
| `ui/chat.py` | the chat: bubbles, streaming + Stop, swipes, ⋯ per message (another take, edit / save & resend, read aloud, copy, delete), starter chips, persona + memory count in the header, the **stage** (`.pt-stage`: its own right-hand column, `--pt-stage-w` 36% of the chat area, min 260 px, gone below 900 px; holds the 3D avatar slot, only for cards with one — `vtuber.mjs` `frameBust()` fits the camera to its shape, gaze aimed at eye height), speaker / hands-free / push-to-talk; drives `voice.js` |
| `ui/chats.py` | all chats |
| `ui/studio.py` | the card editor ("Staff studio", route `create`): every V2/V3 field, greetings, starters, lorebook, voice + test, expression generation + gallery + preview, VRM import/assign/audit, import / export / duplicate, local drafts |
| `ui/people.py` | personas |
| `ui/settings.py` | settings (model, memory, voice + microphone picker), password, users (admin), the guide |
| `ui/memory.py` | the chat's Memory modal (instructions, shared facts, where things stand) |
| `ui/common.py` | spawn, Listeners, Modal, toast/failed, csrf_token, avatar/portrait helpers |
| `bff/*.py` | `shell`, `library`, `chat` (incl. the `@bff_stream` relay of `main.chat`), `studio`, `people`, `account`, `memory` |
| `static/js/voice.js` | `window.PantheonVoice` + `pvoice:*` events (PYTINCTURE_PLAN.md, Phase 6) |
| `ui/voicecore.py` · `ui/mic.py` | hands-free decisions in Python (#5): voice.js measures each 4096-sample capture block's level and calls `brain.block(rms, block, now, audible, herTurn, busy)`; the brain answers through `brainOps()` (transcribe, send, abortNow/abortAndWait, say, toast, persist, flags). Measured (Pyodide 0.29.3): 0.003 ms a block with the level from JS, 0.31 ms if Python measured it, against 85 ms between blocks. Browser-checked with a fake mic in the image: wake word sends the rest, no wake word sends nothing, speaking over a streaming reply stops it at speech onset and sends the transcript (strict) |
| `static/js/vtuber.mjs` | `avatar:card/speak/expr/mood` in, `avatar:active/error` out |

## Feature set (all built + verified)

✅ Card V2/V3 import/export · ✅ streaming chat · ✅ swipes + per-swipe emotions · ✅ **assistant
memory** (directives/facts/notes, per bartender + shared facts, saved when a chat ends, curated + revertible) · ✅ persona ·
✅ card editor (fields, voice & tone, portrait, lorebook, Duplicate) · ✅ running mood/valence · ✅ local **TTS + STT** (Kokoro/Piper,
faster-whisper), hands-free, wake word, barge-in · ✅ **VRM avatar** (idle life, lip-sync, expressions,
gestures) · ✅ **desktop mode** · ✅ multi-user · ✅ Mira seeded into new libraries.

## Conventions & gotchas

- Rebuild after code/template/static edits (`./run-podman.sh --rebuild`); `podman exec -i` for heredocs.
- **The chat stream sends `{"ping": true}` every `STREAM_KEEPALIVE_S` (10 s) of silence** (`main.chat`
  `gen()` wraps `_turn()`). pytincture closes a BFF stream after `BFF_STREAM_IDLE_TIMEOUT_SECONDS`
  (30 s) without an item, and that once cancelled turns before `_save`: the reply streamed in full,
  then vanished on the reload with no error (2026-10-29: 5 of 24 replies in a long chat, while the
  memory step still ran before `done`). Every client ignores unknown events. Stop / a closed tab
  still cancels the turn unsaved.
- **A BFF argument that may be `None` must be annotated `X | None`.** pytincture checks every
  BFF argument against its annotation, as written, before the method runs; `long: dict = None`
  answered 400 to the `None` the page sends, so the Memory modal's Save wrote nothing for
  chats without long-term memory (2026-11-04). `tests/test_bff_signatures.py` scans every
  BFF method for it.
- **Nothing that waits on the model may save a stale copy.** `_save_turn` always keeps the
  stored `memory` (a turn never changes it; the job and the Memory modal do), and a fold,
  threshold or idle sweep, goes through `_store_fold`: only what the fold changed (entries
  added or evicted by id, the notes if nobody edited them, swept marks) is applied
  to a fresh read. The sweep moves only the session's index, on a fresh read.
  Tests: `tests/test_chat_stream.py`, `tests/test_fold_merge.py`.
- **Repetition guards** (measured in companion's `eval/repetition`, not carried here): the DRY sampler is on by default
  (`GenerationConfig.dry_*`, sent by `kobold_params`, so the auto-continue gets it too). It
  penalises reusing any word sequence already in the context, which `rep_pen` (single tokens)
  doesn't. "Another take" quotes the take being replaced (`prompt_builder.retake_note`, in the
  trailing note): the old take used to be dropped from the prompt, so the model had nothing
  to differ from and often opened the same way. Tests: `tests/test_repetition_guards.py`.
- **Memory maintenance runs after `done`** (`_memory_job`, 2026-10-29). A turn classifies, saves
  (`_save_turn`) and sends `done`; the assistant fold then runs in a background task, one per
  session at a time (`_memory_locks`), starting from a fresh read. It can overlap the next turn, an
  edit or a truncate, so it writes only `memory.last_summarized_index` (and the assistant memory store via
  `_store_fold`), onto a fresh read, and only if the index didn't move and the folded turns are
  unchanged (`_apply_memory`). A dropped or lost job (restart) is harmless — the next turn re-checks
  the threshold. Tests: `tests/test_chat_stream.py`, `tests/test_fold_merge.py`.
  **A reply cancels a running job** (`_yield_memory_jobs`): KoboldCPP does one generation at a
  time, so a message sent while the summary ran waited behind it (first token at 52 s). The job's
  calls carry a genkey; the reply aborts it (`kobold.abort`), the job stores nothing and runs again
  after a later turn. `_MemoryYielded` is a `BaseException` so the memory steps' best-effort
  `except Exception` can't swallow it; after `MEMORY_MAX_YIELDS` (2) in a row a job is left to
  finish. Tests: `tests/test_memory_yields.py`.
- **Tests never touch a real library or backend** (`tests/conftest.py`): the throwaway
  `PANTHEON_DATA_DIR` is set before any import, and a model call a test didn't stub raises.
- **TTS backends** (`services/tts.py`): voice ids prefixed **`piper:`** route to Piper (one ONNX per voice,
  loaded from `PIPER_DIR`, cached; its espeak-ng data ships in the `piper-tts` wheel), everything else to
  Kokoro. Piper voices are **mounted, not baked** (`../jarvis` → `/app/models/piper:ro,z`) — dropping a new
  `<name>.onnx` + `<name>.onnx.json` pair in there needs only a container restart, no rebuild. Piper honours
  each voice's own `inference` block; `speed` scales its `length_scale` inversely. Note Piper voices carry
  their own sample rate (jarvis = 22.05 kHz vs Kokoro's 24 kHz).
- **Speech runs in this container** (Kokoro, or Piper when its voices are mounted). `voice.js`
  fetches one WAV per sentence from `/pmedia/tts` and prefetches the next while one plays. A long
  opening sentence is split at an early clause break, and a mid-sentence ellipsis does not end a piece.
- **Orpheus voices were removed on 2026-11-18**, with the ai-stack backend. `CharacterCard` maps a
  saved `orpheus:<name>` voice to Kokoro when it loads (`schema.current_voice_id`), and the next save
  stores the new id. Older replies can still contain sound tags such as `<laugh>`: they stay hidden
  in the chat view, chat-list preview and desktop caption, and are stripped before speech.
- **What gets spoken** (`feedSpeech` in `static/js/voice.js`): **everything**, flushed a sentence at
  a time as it streams. (The roleplay app speaks only quoted dialogue; here quotes mark a term or a
  citation, and feeding only the quoted spans spoke the citations and dropped the answer.)
  `cleanForTTS`  citations and dropped the answer. `cleanForTTS` then unwraps any markdown that got through —
  table rows become their cells, heading/list markers go while their text stays, fenced code is
  dropped, `~150` becomes "about 150" — since the prompt rule above is steering, not a gate.
  **Loudness:** Piper runs with `normalize_audio=False` + a fixed `PIPER_GAIN` (3.5) instead of its default
  per-chunk normalisation — normalising would pin every *sentence* to full scale, which pumps the level in
  the frontend's chunked streaming queue and skews the amplitude lip-sync. 3.5 was measured to match
  Kokoro (rms 0.104 on both) without clipping; retune it per voice via the `PIPER_GAIN` env var.
- **Disable-thinking** (`AppSettings.disable_thinking`, ⚙ Settings modal): `chat()` appends `/no_think` to
  the **last user turn** (this Qwen3 fine-tune ignores it in the system prompt). The model then emits an
  empty `<think></think>` which `kobold._strip_think` removes — so the full token budget goes to the reply.
  Mutates only the transient generation copy, not stored history.
- **Container TZ + the model knowing the time are two separate things.** The container clock is
  correct (it shares the host kernel); only the *zone* was wrong, so `run-podman.sh` derives `TZ`
  from the host (`compose.yaml` defaults it — compose can't shell out). That alone does NOT make her
  know the time: nothing put the date in the prompt, so asked the time she invented one. Fixed by a
  `Current date and time: …` line in the trailing note of `build_messages` when the user asks
  about the time, placed **after the history** — it changes every minute, and in the system block
  that would invalidate KoboldCPP's cached prefix and re-process the whole history every turn. The
  system block carries only the date.
- **Prompt overflow is silent and truncates from the FRONT** (measured — `PROMPT_BUDGET.md`), so
  the app now fits the prompt itself (`services/context.py`, 2026-10-30). The window is
  `context.effective()`: ⚙ Settings → Model → **Context window** (`AppSettings.context_limit`, 0 =
  Auto or one of `CONTEXT_SIZES` 4096…131072, 48K+ for the AMD box), never above what KoboldCPP reports at
  `/api/extra/true_max_context_length` (`kobold.context_limit()`, cached 30 s, last good value kept
  while it's down, 8192 if never seen). `build_messages(context_tokens=…)` drops the **oldest
  verbatim turns** until system block + history + trailing notes + reply reserve fit (chars/4.0,
  deliberately low); the newest message always stays, the system block is never touched, and a
  trim is logged `[context] dropped N`. The memory folds size their transcript passes from the
  same window (`memory.fold_budget`). Raising the window past 8192 needs the backend too:
  `KOBOLDCPP_CONTEXT` in `koboldcpp/model.env` (ai-stack). Not built yet from PROMPT_BUDGET.md:
  per-part caps and the eviction order for an oversized *system* block. The trailing note is
  the most overflow-resistant part; keep the format rules there.
- CSS (`appcode/static/pantheon.css`): an element with its own `display` beats the `hidden`
  attribute, so each such rule carries a `[hidden] { display: none }` partner; accessible hidden
  radios use `opacity: 0`, not `display: none`.
- `GET /api/cards` strips old `expressions` blobs; fetch the full card before editing.
- Mood updates on generation only (not re-rolls).
- The whole `data/` is one bind mount now, so new subdirs persist automatically (no per-subdir mount list).
  Historically `run-podman.sh`/`compose.yaml` mounted each subdir and a missed one wiped state on rebuild.
- `podman exec` heredocs need `-i`. Auth: never log/return password hashes; keep the scrypt params in
  `services/auth.py` in sync with stored hashes (changing them invalidates existing passwords).

## Roadmap / next

- **pytincture page** (`PYTINCTURE_PLAN.md`): ✅ Phases 0–7 — the page replaced the classic one on
  2026-10-26. ✅ **Phase 8: other devices** (2026-10-30) — plain
  HTTP on the LAN through `LanAsLoopback`, no TLS (an HTTPS proxy was built and dropped the same day).
- ✅ **Personas as cards** — name/role/description/background/portrait, rail list + editor,
  single-active enforced, role+background feed the prompt.
- **VTuber upgrade** (voiced, animated avatar) — plan in `vtuber-upgrade-plan.md`.
  ✅ **Phase 0 done** — local Kokoro TTS + amplitude lip-sync + barge-in on existing sprites.
  ✅ **Phase 1 (push-to-talk) done** — local **faster-whisper** STT (`base.en`, CPU int8, in-process,
  baked at `models/whisper/`); `services/stt.py` + `POST /api/stt`; hold-to-talk 🎤 in the composer
  (MediaRecorder → WebM/Opus), transcript auto-sends; **barge-in** cuts TTS (`stopSpeaking`) and aborts
  generation (`abortChat`/AbortController).
  ✅ **Phase 1b (continuous / hands-free) done** — a **separate 🎙 toggle** (distinct from push-to-talk)
  arms an open-mic loop: in-browser **RMS energy VAD** (`hfTick`) segments utterances, transcribes each
  via `/api/stt`. **Configurable wake word** (`applyWakeWord`) — when set, only speech starting with it is
  sent (+strips the prefix); blank = pure open-mic.
  **Ignore-herself = half-duplex:** while she's speaking (`ttsSource`) or within a 400 ms tail, the
  hands-free mic doesn't listen at all (`hfTick` skips the start gate) — no self-hearing. Trade-off: no
  *auto* barge-in in hands-free mode (use push-to-talk 🎤 to interrupt). `echo_suppress`/`ttsLevel` (an
  earlier ducking approach) remain but are **dormant** until interruption returns. Tuning (wake word, mic
  threshold, silence, `echo_suppress`) in the **⚙ voice-settings modal**, persisted to the new
  **`GET/PUT /api/settings`** store (`AppSettings` → `data/settings/app.json`); plus `getUserMedia`
  `echoCancellation`. ◻ **Upgrades:** true wake-word engine (**openWakeWord**,
  ONNX/CPU) + **Silero-VAD** for accuracy; wake-word-gated barge-in.
  ✅ **Phase 2 done** — inline `[expr:x]` beats: streaming parser (`_strip_expr`, sibling of the
  `<think>` stripper), `{"expr":...}` SSE events, beats fire at TTS *playback* not parse, tag wins over
  the classifier. **Verified against the live 9B**: it emits well-formed in-set tags and the events
  reach the wire. Two prompt bugs had to be fixed first — the instruction sat in the system block where
  the trailing boundary note out-weighted it (1/6 replies tagged; 3/6 once moved to a trailing system
  message before `boundary_note`), and the wording `emit a tag [expr:LABEL]` was copied verbatim, so the
  shape is now taught by the example line alone. Tag rate is ~4/6 and varies; the classifier still
  covers untagged replies. Occasional out-of-set labels (`curious`, `playful`) are dropped silently —
  an alias map would recover them. **A label emitted WITHOUT its brackets** never reaches the
  tag parser, so `expressions.strip_bare_labels()` drops one that stands alone on its own line
  before the reply is stored (observed 3x; it was displayed and spoken aloud). Own-line only,
  deliberately: the vocabulary is ordinary English, so a mid-prose rule would eat "Pride comes
  before a fall". That case is handled in the prompt, which now states the brackets are part
  of the tag.
  ✅ **Phase 3a done** — avatar renderer: `static/js/vtuber.mjs` **module island** (three.js +
  `@pixiv/three-vrm`, vendored in `static/vendor/`, no CDN) talking to the page's voice code (then the
  classic `app.js`, now `voice.js`) over
  four CustomEvents (`avatar:card`/`:speak`/`:expr`/`:active`); `CharacterCard.vrm` picks the tier
  (`""` = sprite tier, unchanged) and `GET /pmedia/card/{id}/avatar.vrm` serves models from `data/vrm/`.
  Renderer verified in-browser via `/static/avatar-test.html`; the real `.vrm` branch is untested for
  want of a model. ✅ **3b idle life done** — rest pose out of T (a VRM has a rig but no animation, so nothing lowers
  the arms unless we do), breathing, weight shift, randomised blink, `VRMLookAt` gaze, and the model's
  spring bones now reacting to that motion. Arm signs are measured not derived; `armDeg` stays tunable
  because a VRM 1.0 model may want them flipped. ✅ **3c speech motion done (jaw only)** — Phase 0's RMS
  amplitude drives `aa`+`ih` with asymmetric attack/release and a silence timeout, plus prosody head
  motion off a slow energy envelope; verified against live Kokoro audio. Visemes stay blocked on phoneme
  timings no TTS backend exposes.
  Tuning lives in `static/js/vtuber.mjs` (`idleGain` 2, `armRestDeg` 72, `mouthGain` 6) and is
  adjustable live from `/static/avatar-test.html`. ✅ **3d emotion+gesture done** — the Phase 2
  `avatar:expr` beats now drive the face: Core-8/Full-28 → VRM presets with weight as intensity,
  cross-faded, presets detected per model (VRM 0.x has no `surprised`, so it falls back). **Custom
  expressions win:** a VRM 1.0 custom expression named after an emotion label (`fear`, `pride`,
  `embarrassed`…) is used at full weight instead of the preset mapping (`resolveLabel`, `CUSTOM_ALIAS`;
  shown as `stats.custom`). `data/vrm/Butler2.vrm` = Butler1 + 12 such faces mixed from VRoid's `Fcl_*`
  shape keys in Blender (VRM Add-on). Procedural
  gesture track (nod/tilt/leanIn/recoil/shrug; clips are Track B3) and a posture bias channel
  (`avatar:mood`'s `stage`; this app always sends "", so the posture stays neutral). **Pose composition rule: `resetPose()` returns every animated
  bone to rest each frame and all channels are purely ADDITIVE** — mixing absolute assignment with `+=`
  is what sent the arms wandering, and shoulders must stay in the rest set.
  **All six channels of "fully animated" are now live.** ✅ **3e arm poses** (2026-11-23):
  held poses so a quiet avatar doesn't stand with her arms hanging: `foldedArms`, `handOnHipL`/`R`,
  `handsOnHips`, `handsClasped`, `thinking` (hand to chin), `handBehindHead` (sheepish: embarrassment,
  nervousness), `bothHandsBehindHead` (relief, and now and then at random), and a **`wave`**. The
  wave is a moving pose (`osc` swings the forearm, `brief` ends it after 2.6 s): hello when a model
  appears and when the wake word opens a conversation (`avatar:wave` from `voice.js`), goodbye when
  it ends (`pvoice:asleep`, not for "mic off"); 6 s cooldown, and a beat arriving mid-wave waits
  for it to finish. **Figure** (2026-11-23): `CharacterCard.figure` (`""` | `female` | `male`,
  anything else reads as `""`), set in the Studio under the name, sent with the card to the avatar
  (`avatar:card` `figure`). `POSE_SETS` picks the poses, their weights and the beat mapping per
  figure: **female** hip poses lean (`handOnHipLLean`…: contrapposto, `body: {shift, tilt, turn,
  arch}` moves the hips sideways and up and the spine/chest slope the shoulders back against them,
  `bodyLean`, `LEAN`), **male** stands square (`handsOnHipsSquare`, `handsBehindBack`, no hands
  behind the head; a beat for a pose outside the set is skipped), **not set** is the shared set
  every card had before. Mira is seeded female. `POSES` in `vtuber.mjs` are
  **directions in the body's frame** (`[out, up, forward]` per segment, the same numbers for both
  arms), and `targetArms` turns each bone so its child points that way on *this* model. Euler
  angles were tried first and failed: the two test models (`baseline.vrm`, armSign −1, and a VRoid
  VRM0, +1) need opposite rotations, and folding an arm is too large a move to add angles. Arm bones
  are set absolutely each frame (slerp from rest, 0.9 s smoothstep), so they can't drift; shoulders
  stay additive. The scheduler alternates rest (6–14 s) and a weighted random pose (7–16 s), never
  re-posing while she talks; an emotion beat can ask for a fitting one (`POSE_FOR`: anger → folded
  arms, thoughtful → thinking, pride → hands on hips…, 20 s cooldown). `/static/avatar-test.html`
  has a pose picker and a turn slider (`stats.pose`, `stats.turn`); `window.__avatarPoses` is
  editable live. Picked against screenshots of both models, front and side. **Fingers curl** with
  the pose (`curl: [fingers, thumb]`, 0 straight to 1 a loose fist; rest keeps a slight 0.18): the
  normalized rig's reference pose has the palms down, so every hand's palm side is local −Y and
  each joint turns about (its direction × palm); the thumb aims between the palm and the little
  finger so it closes across. Checked in close-ups on both models.
  ✅ **Dancing to the music** (#115): `avatar:dance {bpm}` (null stops) runs `updateDance` after
  the arms: a bounce down on every beat (hips' height, spine, a nod), a sway over two beats (hips,
  chest, head; more for `female`, less for `male`), the shoulders in turn, and the `dance` arm pose
  (arms low and relaxed since #134, swinging side to side with her hips since #140; `osc` may be a list, `hz: "beat"` follows the dance's phase).
  Livelier with tempo (`energy`: 80→160 BPM). While she speaks or listens (`avatar:calm`, sent by
  voice.js with every music duck) it softens to 22 % and the arms go back to rest; it eases in and
  out (`DANCE_EASE`). The harness has a BPM slider. Checked in headless Chromium on Pix: 90/128/155
  BPM keep time (1.47/2.13/2.58 beats/s), calm, stop.
  ✅ **Dance clips** (#120): real dance motion over the generated dance. `scripts/dance/convert.py`
  turns a T-pose mocap clip (CMU, via codepawl/cmu-mocap-glb's `skeleton/` GLBs) into
  `cantinero-dance/1` JSON: each VRM bone's rotation relative to its VRM parent (joints the VRM
  lacks fold in), the hips' sway in leg lengths, slow turns taken out (2 s moving average of the
  heading), the clip's tempo (motion autocorrelation, folded 80–160) and a loop of 4/8/16 beats
  whose ends match. `services/dance.py` lists `data/dance/*.json` (`GET /pmedia/dance`,
  `/pmedia/dance/<id>.json`, forwarded by the resident; `data/dance` is git-ignored).
  `updateClips` in `vtuber.mjs` samples the clip itself (a mixer can't blend with this frame's
  pose), plays it at 0.8–1.25× to fit the song (halved or doubled first), changes clip every
  4–8 bars with a 0.6 s cross-fade, fades out to the sway on `avatar:calm`, and widens the view
  (`frameView`, for any dancing since #136, the simple bounce too; back to her face while she
  speaks or listens; the eye height is cached per model so the camera doesn't bob). **Limbs are
  corrected by rest direction** (`restFixes`): CMU stands with its legs ~20° apart, a VRM with them
  straight, and uncorrected her legs crossed; shoulders and spine are not corrected (CMU's
  clavicle rises 34° between joints the VRM places differently). Bones only a clip moves (legs,
  upper chest) go back to rest each frame. Checked in headless Chromium on Pix and
  `baseline.vrm` (both VRM 1.0: the VRM 0.x flip is untried).
  ✅ **On the beat** (#124; user: "the beats are way off"): "Cry Freedom" (~76) was cached at 156
  (prior at 120, everything folded into 80–160). Now the prior is 100 ± 1 octave, only readings
  outside 60–200 fold, and `music_tempo.track_beats` finds every beat (Ellis-style DP over the
  onset curve, whole track, +88 ms onset-window lag); the tempo is the median beat gap
  (Cry Freedom 77.1, Back in Black 94.0, September 126.1). Cache `v: 2` re-measures. The player
  asks `/pmedia/music/tempo?ids=<id>&beats=1` when a track starts; the shell sends
  `avatar:dance {bpm, phase, local}` every 500 ms (`musiccore.dance_state`/`beat_phase`); the
  page eases small phase errors and jumps big ones (`SYNC_SNAP`). Clips carry `beat_frame` (where
  the motion decelerates most: the hit), kept on the song's beats by `onBeat` (1, 2 or ½ clip
  beats per song beat); `window.__avatarClipLead` nudges it by eye. Measured in Chromium against a
  wandering 74–80 BPM song: dance and clip within ±45 ms.
  **Never faster than the beat** (#126; user: "still too fast for proper dancing", "Family
  Portrait", 92 BPM): a clip's tempo is one beat per move (`convert.hits`: where the arms stop,
  median gap; the Macarena is 163.6, not the 81 the whole-body autocorrelation read, since it
  repeats every two moves), and a clip plays one move per song beat or one per two, never two
  per beat (`CLIP_PER_BEAT`). The two CMU clips fit songs ≥ ~131/144 BPM; slower songs get the
  generated dance, which below `HALF_TIME_BPM` (100) sways over four beats and pumps the arms
  every other beat, still nodding on every beat.
  **Choosing the dance** (#132): her Settings window (`shellsettings._dance_section`) has
  **Dance** (Auto / Simple bounce / a clip, `dance_clip` in the shell's settings, per machine) and
  **Tempo** for the chosen clip (50–220, saved on the server in the clip by
  `POST /pmedia/dance/<id>/tempo` → `dance.set_tempo`, which also re-finds `beat_frame`; resident
  forwards it). The shell sends `clip` and `rev` with `avatar:dance`; a chosen clip plays at
  0.6–1.6× (`CHOSEN_RATE`), `rev` makes the page fetch the clips again. The window now sends only
  the setting it changed (it holds its own copy; a whole copy undid tray switches).
  **Part of a clip** (#138): `convert.py --parts lower --torso 0.5` keeps only the hips, legs and
  feet and the spine/chest softened (`soften`), with the tempo, loop and beat measured on the whole
  dance; the bones a clip leaves out are the simple bounce's (arms low and swaying, the nod).
  "Lambada Sway" on amd-halo is the Lambada made this way. A chosen dance that doesn't fit the song
  now falls back to the bounce, never the previous clip.
  **A stretch of a take** (#142): `convert.py --from S --to S` (CMU 15/04 has the Egyptian walk at
  ~98–104 s and the Cabbage Patch at ~116.5–123 s between window washing and boxing).
  **Your own clips** (#121, how-to: `docs/dance-clips.md`): `convert.py` also reads a Mixamo FBX
  ("FBX Binary", "without skin"), with `scripts/dance/fbx.py`, a numpy binary-FBX reader (models,
  Euler rotation orders, pre/post-rotation, animation curves; ASCII refused). Mixamo's rest is
  CMU's T-pose with zero rotations, so only a bone map differs (`MIXAMO_MAP`; `skeleton_of`
  picks the rig by names, namespace stripped; leg length from the mapped leg bones, so
  centimetres work). `--license` defaults to `local`: Mixamo's terms forbid sharing the files,
  and `data/dance` is git-ignored and outside the image (`.containerignore` drops `data/`;
  `tests/test_dance_fbx.py` checks both, with a small FBX writer instead of a real download).
  Tried on three.js's "Samba Dancing.fbx": Mixamo, leg 99.8 cm, tempo read 200 (half-step hits; set it in Settings).
  **Bundled set** (#122): the nine CMU clips the user kept (the Twist, Cabbage Patch,
  Charleston ×2, Dancing Bear/Animal, Lambada at 72 and Gentle Dance A at 130 as set by hand,
  Shoulder Swing; Egyptian Walk was dropped 2026-11-26: "it looks stupid") ship in `seed/dance/` (in the image with `seed/`). `dance.folder()` copies each
  into `data/dance/` once (`.seeded-<file>` marker, as `_vrm_dir`): never over the user's tempo,
  a deleted one stays deleted. `tests/test_dance_bundled.py`: every bundled clip is `CMU-Mocap`
  with the CMU credit (README credits too); `local` clips can never be bundled.
  ✅ **Phase 5 interruption done** — barge-in works in hands-free mode; speaking over her calls
  `stopSpeaking()`+`abortChat()`. `AppSettings.full_duplex` lifts the half-duplex gate (safe on
  headphones; needs an echo canceller on speakers) and `mic_device_id` selects the capture source.
  **While she is audible in full duplex the abort is DEFERRED** (`hfPendingBargeIn`): energy alone
  cannot tell your voice from hers returning through the speakers, and the only check that can
  (`looksSelfHeard`) needs a transcript — so the abort used to fire an STT round-trip before the
  evidence arrived, and any echo cut her off mid-reply. It now runs in `hfOnUtterance()` once the
  transcript clears both the self-hearing check and the wake word, then waits for `state.streaming`
  to fall (`abortChat()` only signals the fetch). Costs one STT round-trip of barge-in latency, and
  only where echo is possible; when she is silent it still cuts instantly.
  **AEC needs BOTH halves** — capturing from `aec_source` while playback goes anywhere but
  `aec_sink` leaves the canceller nothing to subtract. The app cannot see playback routing, so its
  duplex sanity check passes in that state (observed live: Brave recording from `aec_source`, playing
  to the raw analog sink). `scripts/setup-aec.sh --default`, or `pactl move-sink-input <id> aec_sink`
  for one app, is the other half.
  `scripts/setup-aec.sh` loads PipeWire echo-cancel → `aec_source`/`aec_sink`; **`--persist`** installs a
  drop-in in `~/.config/pipewire/pipewire.conf.d/` so it survives reboot (`--unpersist` removes it).
  Because the failure is silent, two guards: Settings warns if full-duplex is on with a non-cancelled
  mic, and at runtime a transcript that is >70% her own recent words is discarded — twice in a row
  disables interruption with a toast.
  **Echo residue also makes Whisper INVENT speech** that shares none of her words, which that guard
  cannot see (2026-10-28: 1.26 s of AEC leftovers became a 74-word "user" message). `stt._accept`
  drops impossible transcripts (>6 words/s of VAD speech) and unconfident segments; clips that
  overlapped her turn (`voice.js herTurn`: streaming, line queued/playing, or <1.5 s after) are sent
  with `strict=1` and held to tighter limits (`STRICT_NO_SPEECH` / `STRICT_LOGPROB`). Measured on
  synthetic speech vs faint echo: real speech kept 108/108 normal, 102/108 strict; echo
  hallucinations through 19/30 unguarded, 11/30 normal, 1/30 strict.
  **Measured, and it explains the failed earlier attempt:** during her speech the raw mic hears her at
  **+26 dB** over the noise floor, the AEC source at **−39 dB** — no level threshold can bridge that, so
  `echo_suppress` was a dead end and is gone from the UI. Over speakers BOTH halves are needed: pick
  `aec_source` *and* play into `aec_sink`, or there is no reference to subtract. Next: ◻
  ✅ **Phase 6 desktop mode** — `desktop/` (transparent GTK4 + WebKitGTK window, tray over D-Bus,
  click-through strip, drag to position; `desktop/README.md`) on **`/desktop`**, which since the
  2026-10-26 switch-over is its own small page (`pantheon_web/desktop.py` + `static/js/desktop.js`
  on `voice.js`), no longer the classic SPA in disguise. · ◻ **Option: realistic non-VRM avatars** (Ready Player Me /
  Avaturn / CC4 — glTF + 52 ARKit blendshapes, which would retire both the 28→5 expression collapse and
  the viseme block; costs a rig-adapter refactor and loses VRM spring bones) · ◻ Track B3 real animation
  clips · ◻ visemes (blocked on phoneme timings unless the ARKit route is taken). **Track B (sourcing a `.vrm`) now blocks 3b** —
  Booth.pm, VRoid Hub, VRoid Studio under Proton, or Blender + VRM Add-on; mind the license flags.
  Local-first voice throughout. A card with no `.vrm` shows its portrait (sprites were removed
  on 2026-11-23).
- **The Menu (skills) for the staff** — plan in `SKILLS_PLAN.md`; users see it as "the Menu" (Vocabulary).
  ✅ **Phase 0b done (2026-11-23):** runtime `services/skills/` (registry, strict validation,
  timeouts, typed errors, audit log), the tool loop in `main.chat()` (`ToolCallsEvent`, up to 3
  rounds, `tool` messages before the trailing note, `skill` SSE event), `CharacterCard.skills` +
  the Studio's Menu section. ✅ **DJ:** `media_connect` / `media_play` / `media_control` /
  `media_find` / `media_status` on Orpheus (Homelab, Phase 5 remote control), a model-free fast
  path for pause/next/volume (`media.fast_command`), music ducked while she speaks or listens
  (`/pmedia/music/duck`). Where it plays: a resident's own player, else the default one
  (Settings → Music). See the status block at the top of `SKILLS_PLAN.md`. ✅ **Phase 0 done** — host-derived
  `TZ` + assistant-mode date/time injection (she was inventing dates; the container clock was never
  the problem). ◻ Next: skill scaffolding (`CharacterCard.skills`, registry, two-pass tool loop).
  **Verified live:** KoboldCPP + this Qwen3.5 fine-tune support OpenAI `tools` **including over
  streaming SSE**, with correct arguments, no spurious calls, and no loss of character voice — so
  skills use real tool calling, not `[tag]` scraping. Then ◻ System Info (`get_system_status`:
  uptime/disk/**GPU VRAM**/services) and ◻ **Media** — find and play music/video through **Orpheus**,
  our own media server (on Homelab) + Flutter player, with Cantinero paired as a `controller` device.
  Replaced the Navidrome/DJ plan on 2026-09-15; design in `../orpheus/docs/architecture.md`. NAS: UGREEN
  NASync DH2300 @ `192.168.1.219` (SMB 445), mounted by the Orpheus server, not by Cantinero. Hard part
  is still audio coexistence: music breaks the half-duplex mic gate in both directions.
- **The resident** (`RESIDENT_PLAN.md`, 2026-11-23, issues #37–#41): **the resident app is the primary
  voice interface; the web chat is for configuration and testing.** A local Cantinero on each speaker
  machine (predator first) does the wake word, STT and TTS locally, holds the Orpheus player built in and
  always on, and sends only text to amd-halo, which stays the brain (KoboldCPP, cards, memory, the DJ's
  pairing). A browser chat plays on the user's default speaker machine. #36's "shell launches the player"
  is superseded. ✅ **R1 (amd-halo):** `services/residents.py` (pairing by 6-digit code approved in
  Settings → Residents, token hash in `data/auth/residents/`), `pantheon_web/resident_api.py`
  (`/resident/pair`, `/resident/self`), and the desktop page's routes taking a resident's bearer token where
  they say `_ctx(request, resident=True)`; Settings → Music picks the default player. Tests:
  `tests/test_residents.py`. ✅ **R2 (the resident service):** `resident/` — the same image with
  `PANTHEON_ROLE=resident` runs `python -m resident serve` on 127.0.0.1 (`RESIDENT_PORT`, default 7867):
  the `/desktop` page and `/static`, **local** `/pmedia/tts` and `/pmedia/stt`, and the allowlisted
  routes forwarded unchanged with the token (the chat SSE streamed). `python -m resident pair <server>`
  fetches the server's CA over HTTP, prints its fingerprint (compare with `/ca`), pairs over HTTPS with
  that CA pinned (host names unchecked, so an IP works), and saves `resident.json` (0600) in
  `$RESIDENT_DATA`. `.local` names resolve by one mDNS query when the container can't. Loopback Host
  only, POSTs need the `X-CSRF-Token` header (any value), no CORS. Server down: a 502, and the chat
  becomes her saying she can't reach the bar; a server 401 becomes a 403 so the page doesn't reload
  for ever; desktop.js boot retries every 10 s. Measured in the image: Kokoro 1.0 s, Whisper 0.5 s,
  round trip exact. Tests: `tests/test_resident_service.py`. ✅ **R3 (Cantinero's own player, revised 2026-11-23 at the user's request, not Orpheus's web
  player):**
  - **The player:** `desktop/music.py`, a small GTK4 window in the shell (cover, title, seek bar,
    transport, volume, queue) on GStreamer `playbin3`. Its rules are in `desktop/musiccore.py` (pure,
    tested).
  - **Command path:** Cantinero commands it directly (amd-halo `services/music_hub.py` ←WS
    `/resident/connect`→ `resident/relay.py` ←WS `/player/connect` with `player_key`→ the shell).
  - **Queue:** amd-halo's DJ expands plays through Orpheus's API (`orpheus_media.expand`).
  - **Streams:** the player fetches each track from Orpheus as the resident's own `player` device
    (`pair-orpheus`, a `gstreamer` capability report, so everything plays direct).
  - **Ducking** is local (page → resident → player).
  - **Named "Cantinero" in the system mixer** (`GLib.set_application_name` in the shell's `main`):
    WirePlumber saves volume and mute per app name, and as plain "python3" one muted Python program
    muted her music too (found on predator 2026-11-27).
  - Verified on predator against a harness: play, volume, duck, next, seek, previous, pause, stop.
  - **Two GStreamer traps:**
    - a seek past the end raises *two* errors (HTTP 416, then "internal data stream error"); one skip
      per failure (`_skip_soon`), and a seek past the end means next;
    - a flushing seek passes through PAUSED, so the status is what was asked
      (`want_playing`), not the pipeline's.
  - `CANTINERO_MUSIC_DEBUG=1` logs each command; `CANTINERO_RESIDENT_URL` points the player at
    another resident service.

  ✅ **R4 (install):** on a speaker machine, `resident/install.sh amd-halo.local` builds the image
  there, pairs, and installs two systemd user units: `cantinero-resident` (the container) and
  `cantinero-shell` (the avatar, the tray and the music window, in the graphical session).
  `--update` pulls and rebuilds. Predator is the first resident; its data is
  `~/.local/share/cantinero-resident/`.
  **R6 (a formal app, #65–#67):** ✅ the launcher `desktop/cantinero` (app menu "Cantinero", Meta+C,
  `~/.local/bin/cantinero`) starts both units or brings her to the front; ✅ a local Settings window
  (`desktop/shellsettings.py`: start at login, avatar shown at start, listening at start; on a resident
  listening is local, never saved to the account; hidden = see-through, still listening); ✅ Exit Cantinero (tray, Settings, app-menu right-click,
  `cantinero --exit`) stops the music, the shell and the resident; nothing restarts until the launcher or login.
  **R7 (a formal music player, #71–#73):** ✅ a micro player under her bar while music plays (the shell
  pushes the player's state to the page; buttons come back as `music:<action>` messages); ✅ the full
  player with stop/shuffle/repeat, a polished layout and keys (`musiccore.Queue` shuffle/repeat); ✅ browse and search the library
  (the full player's Library tab, `desktop/library.py`) and play its playlists (Playlists tab, `desktop/playlists.py`). ✅ **She dances to the music** (#116): the tray's
  **Dance to the music** (off by default, kept in `shellsettings` as `dance_to_music`). The shell's
  500 ms push sends `avatar:dance` with the playing track's `bpm` when it changes
  (`musiccore.dance_bpm`: playing and a tempo, kept between tracks, still when paused/stopped or
  for a track with none, so spoken word never), also kept as `window.__cantineroDance` for an
  avatar that loads later, and re-sent after a page load. A queue built here (the library) asks
  the resident `GET /pmedia/music/tempo?ids=` for the current track and the next four (`tempo_ids`).
- **Fortuna** (2026-11-23, `services/fortuna.py`): ai-stack's typed-decision backend
  (`http://fortuna:8009` on ai-net; `FORTUNA_URL`, `FORTUNA=off`). It answers "pick one of these" in
  0.15–0.25 s, against 7–12 s for a KoboldCPP generation.
  - **The reply's emotion:** `expressions.classify` asks Fortuna first. Under
    `FORTUNA_EMOTION_MIN` (0.3) the face stays neutral. If Fortuna is off or down, KoboldCPP as before.
  - **The music fast lane:** `media.fast_play`. Fortuna says `play_music` at `LANE_MIN` (0.8) or
    more, the name and "can you" are stripped, and Orpheus returns one clear match: it plays with no
    model turn. Anything unsure goes to her as before.
  - **Ties and vague plays stay off the model** (#79, #80). A tie Orpheus reports is settled by the
    exact title (also the "Album - Song" tag pattern, `media.exact_pick`), else by Fortuna at ≥ 0.8
    ("play Back in Black": 66 s → 0.5 s). A described play ("something upbeat", Fortuna "named or
    described?", asked while Orpheus searches) plays an album Fortuna picks from
    `services/skills/music_catalog.py`, shuffled (~2 s, against ~60 s). The catalog is
    `<library>/music_catalog.json`: every album as "Album — Artist (year)", spoken word marked once
    by Fortuna (the music library holds audiobooks), rebuilt in the background after 6 h; each pick
    is over a random 24 (speed, and variety). Orpheus has no genres for this library. A name
    scoring ≥ 0.9 in Orpheus always wins over "described".
  - **She never asks "which one?"** (user, 2026-11-24: "always pick one. never ask"). A tie the
    exact title, the artist over their own work (`artist_pick`) and Fortuna (≥ 0.8) can't settle
    plays one of the tied at random (`any_pick`); a tie of one artist's songs is any of them
    (`one_artist_pick`). #81's either-or question and its answer matching were removed. A change
    of mind in front ("never mind, play …") is stripped like "can you".
  - **An artist asked for plays a random song of theirs** (#96). "a song / something / anything
    by X" looks the artist up on its own and matches what Whisper heard by spelling
    (`find_artist`, difflib ≥ 0.65: "Stevie Mix" → Stevie Nicks 0.73); a miss or a tie tries the
    same. Their songs play shuffled, captioned by the one that starts.
  - **One model pass for what still reaches her** (#82). `media_play` does what the lane does (a
    described request from the catalog, an artist, a tie by title, the artist over their own work,
    Fortuna, else one at random) and every outcome carries a `final` line, a miss included, so the
    turn ends after the tool: ~20 s, against 60–66 s. Its description says it always plays
    something and never to ask which. `media_find` says never to search before playing.
  - **"The album with <song>"** (#87; lane, and `media_play`'s `album_of`). The song's tied
    tracks → their albums (`parent`); it plays from that song, on one of the albums at random when
    there are several. The repeat guard compares what is played (query + pick).
  - **A music action that worked is shown, not said** (user, 2026-11-24). `media.Done` (a `str`)
    marks the line of a fast play, a fast control or a DJ tool whose results all came back ok; the
    chat sends `{"quiet": true}` before it, and the desktop page captions it (🎵) instead of
    speaking over the music. A miss ("I can't find …") stays a plain str and is said aloud. The web
    chat ignores the event.
  - **Quick answers** (#101, `services/quick.py`): the time, today's date and what's playing are
    answered in code, said aloud ("It's quarter past three in the afternoon.", ~0.2 s, against
    ~20 s through the model). A word gate, a question (a "?" or a question word: "I love this
    song." is not one), nothing about another day or event (tomorrow, timer, meeting…), then
    Fortuna names it at ≥ 0.8; a date answer also needs "it/today/now/the date" in the question
    ("What day is Thanksgiving?" read as the date at 0.87). "What's playing" only for a DJ card.
    Measured on 36 lines: 35 right, 1 left to her ("Time check."), 0 wrong.
  - **The calendar is worked out in code** (#103, `services/calendar_facts.py`). The model can't
    count days: "Thanksgiving was yesterday" two days before it, Christmas 28 days off (31), New
    Year's Day a Monday (a Friday). US holidays (fixed, nth-weekday, Easter by computus) answer
    "when is / what day is / how many days until <holiday>" in the quick path, said aloud
    (~0.1 s). Any other date talk (weekdays, months, "until", a holiday name, `_ASKS_CALENDAR`)
    puts the next 21 days, each with its "+N", and the holidays of the next 120 days in the
    trailing note: the model's date answers went from ~6/12 right to 12/12.
  - **Each music track's tempo** (#114, `services/skills/music_tempo.py`): the BPM tag, else
    measured with numpy (onset flux, autocorrelation, a prior around 120), folded into 80–160.
    Music albums only (the catalog's `spoken` mark): spoken word never gets one. Cached in
    `<library>/music_tempo.json`, filled in the background, a track measured once. Queue entries
    carry `bpm`; the player asks `GET /pmedia/music/tempo?ids=` (forwarded by the resident).
    soundfile decodes, PyAV when libsndfile can't (42 of 917 MP3s). amd-halo: 917 tracks in
    ~7 min, 915 measured; published tempos match within ~2 BPM.
    **Keyed by Orpheus `identity_key`** (#148, cache `format: 3`, plus an `ids` index for the
    player's lookups by id), because `item.id` changes when Orpheus rebuilds `library.db`. An old
    id-keyed file is re-keyed on the next build without being measured again. How new music gets
    measured (Orpheus `changed_at`, the library watcher, play-before-measured): `docs/tempo.md`.
    **The library watcher** (#149, `services/skills/music_watch.py`): every 5 min the server reads
    Orpheus's `/api/v1/libraries`. When a music library's (`changed_at`, track count) moves, or on
    the first look after a start, it rebuilds the catalog and then measures the new tracks.
    What it saw last is in `<library>/music_watch.json`, saved only after the build worked.
    An Orpheus without `changed_at` falls back to the 6 h timer. Tests set `MUSIC_WATCH=off`.
    The tempo build now rebuilds a stale catalog first, instead of reading it as it was.
    **First track first** (#150): a queue sent with an unmeasured first track has that track
    measured at once in the background (`measure_first_soon`, music albums only, by the entry's
    `album_id`). The player asks for the beats again every 2 s, up to 5 times, until they are there.
    conftest stubs `measure_first_soon` like `refresh_soon`.
  - A failure turns Fortuna off for 60 s; it is never an error. Tests set `FORTUNA=off`.
  - Each turn logs `[turn] <session> <s>: …` with where the time went.
  - **The memory gate:** `assistant_memory.worth_reading` leaves out of extraction the user turns
    Fortuna is at least 0.9 sure hold nothing to remember (#52, #53; Memory Phase 7 #23). Since
    Muninn 0.1.0a4 it runs `muninn.facts.worth_reading` with `fortuna.choose`, with this app's
    measured question and labels.
- **Memory Phase 7** — memory belongs to the bartender, not the chat: shared basics about the
  user plus per-bartender instructions and notes, folds per episode (voice-friendly), tiered
  per-turn recall, memory commands. Plan in `MEMORY_PLAN.md` → Phase 7, issues #15–#23, ✅ all
  built (2026-11-24). The last two: memory commands, the **Memory** skill on the Menu
  (`services/skills/memory.py`, #22), and the Fortuna gate on extraction (#23, built early as #53).
- ◻ Group chats · ◻ faster inference backend (still KoboldCPP `:5001`).
- Tuning knobs: `GenerationConfig`, `AppSettings.summarize_after/keep_recent`.
