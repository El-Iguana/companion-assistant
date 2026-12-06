# User data root: Cantinero's imported models and dance clips move to `~/jotunheimPress`

Status: approved 2026-12-06

3D models (`.vrm`) and dance clips you add go to `~/jotunheimPress/companion-assistant/models/`
and `.../dance/` instead of `data/vrm/` and `data/dance/` in the repo. These are the files in
Cantinero that you bring or make yourself; they then sit where every JotunheimPress app keeps
those, survive `stack frontend remove companion-assistant`, and can be copied in and out with a
file manager. Your existing imports are moved once.

Convention: jp-parent `docs/design-user-data-root.md` (jp-parent#47). The stack passes
`JOTUNHEIM_USER_ROOT` to every frontend's start script (JotunheimPress/ai_ecosystem#67).

## Today

- `main.py:46`: `DATA = PANTHEON_DATA_DIR or <repo>/data`.
- Models: `main._vrm_dir()` (`:809`) is `data/vrm/`, created and seeded with the bundled
  `baseline.vrm` and `pix.vrm` (markers `.baseline-seeded`, `.seeded-pix.vrm`) on every call.
  `_vrm_path` (`:827`), `list_vrm` (`:841`), `upload_vrm` (`:858`), `delete_vrm` (`:901`),
  `get_vrm` (`:918`), `get_avatar` (`:938`), `:672` (copy to another user) all use it. Cards
  store a model by file name only (`card.vrm`).
- Dance: `services/dance.folder()` is `data/dance/`, seeded from `seed/dance/` with
  `.seeded-<file>` markers; added clips go there too.
- `run-podman.sh:51` creates `data/{auth,u,vrm}` and mounts `data/` at `/app/data` (`:110`).
  `compose.yaml` uses the named volume `companion-assistant-data`.
- On this machine: 5 imported models in `data/vrm/` (`Vita_clothing`, `Butler1`, `Nikki`,
  `nikki_2`, `pix_1`, about 100 MB). Every dance clip there is a seeded one.
- Must not change: card files, model names, the `/api/vrm*` and dance routes, bundled models
  and clips, accounts, sessions, memory.

## Decisions

- **D-1: Only files you bring move: imported models and added dance clips.** Characters,
  personas, sessions, memory and settings stay in `data/u/<user>/`: they are per-account
  records behind a login, and one shared folder would show one account's files to anyone
  who opens it. The convention keeps app records in `data/`. (Claude)
- **D-2: Folders: `<root>/companion-assistant/models/` and `<root>/companion-assistant/dance/`.**
  Cantinero has no projects; these are shared by every account today, as `data/vrm/` is.
  (Claude)
- **D-3: Bundled models and clips stay seeded in `data/`.** Seeding into the user folder would
  create it at every start, which the convention forbids. (Claude)
- **D-4: Lookup reads the user folder, then `data/`;** a name in both is the user's. Listing
  merges both, each name once. Uploads and new clips go to the user folder, created then.
  Delete removes the file from wherever it is, with the in-use check as today. (Claude)
- **D-5: Root resolution in one function:** `JOTUNHEIM_USER_ROOT`, else `~/jotunheimPress`
  outside a container. In a container with no variable (compose, or an old start script),
  user files stay in `data/` as today: a default under the container's `/root` would be lost
  on the next rebuild. (Claude)
- **D-6: `run-podman.sh` mounts the root at `/root/jotunheimPress`**
  (`JOTUNHEIM_USER_ROOT=/root/jotunheimPress`) and creates the root only. `compose.yaml` is
  unchanged (D-5 keeps it working). (Claude)
- **D-7: Moving existing files happens in `run-podman.sh` before the container starts:** a
  `.vrm` in `data/vrm/` with no seed marker and not a bundled name moves to `models/`; a clip
  in `data/dance/` with no `.seeded-` marker moves to `dance/`. Its tempo stays where it is
  (keyed by clip id). A name already there is left in place and named, never overwritten.
  Cost if wrong: a file left in `data/`, still found by D-4's lookup. (Claude)
- **D-8: Released as the next minor version** so `stack frontend update companion-assistant`
  installs it. (Claude)

## Open questions

- **Q-1:** the model list shows the hidden `.seeded-pix.vrm` marker as an unusable model (pre-existing: `glob("*.vrm")` matches dot-files). Fix it in a follow-up? The user's call.

## Steps

### [x] S-1: Models and clips are found in, and saved to, the user folder
- Files: new `services/userdata.py`; `main.py` (`_vrm_dir` and its callers),
  `services/dance.py`; tests.
- Interfaces: `userdata.root() -> Path | None`; `userdata.models_dir()` and
  `userdata.dance_dir()` (`Path | None`, not created). `_vrm_dir()` keeps returning the
  seeded `data/vrm/`; a new `_vrm_dirs()` gives the lookup order.
- Values: D-1 to D-5.
- Check: `tests/test_user_files.py`: resolution order and the container fallback; listing
  merges and dedupes; upload lands in the user folder and creates it; nothing is created by a
  listing; a name in both resolves to the user's; delete with the in-use check works in both;
  path traversal still refused. Existing `test_vrm_upload.py`, `test_dance_*` and the full
  `pytest -q tests` pass.
- Needs: nothing.
- Ticket: #167
- Done 2026-12-06: pytest → 560 passed (11 new in test_user_files.py: resolution, container fallback, a listing creates nothing, upload to the user folder, an upload never hides a bundled name, each model listed once with the user's copy winning, traversal refused, delete with the in-use check, clips merged with the user's winning, convert.py's default). `test_vrm_upload.py` now expects imports in the user folder; `conftest.py` points `JOTUNHEIM_USER_ROOT` at a throwaway folder. `~/jotunheimPress` untouched by the run.

### [x] S-2: `run-podman.sh` mounts the root and moves existing imports once
- Files: `run-podman.sh`, a test running it with a fake `podman` on `PATH`.
- Values: D-6, D-7.
- Check: with a fake podman and a tmp root: the run arguments carry the mount and variable;
  an imported model and an added clip move; bundled and seeded files stay; a clash stays and is
  named; a second run moves nothing.
- Needs: S-1.
- Ticket: #168
- Done 2026-12-06: pytest → 564 passed (4 new in test_run_podman.py, the real script with a fake podman): mount and variable, `~/jotunheimPress` by default, only the root created, imports moved once, bundled and seeded models and clips stay, a clash stays and is named. Run against empty copies of this machine's `data/vrm` and `data/dance` names: it moves exactly the 5 imported models, no dance clips.

### [x] S-3: The docs say where your files are
- Files: `README.md` (the `data/vrm/` and `data/dance/` lines), `CLAUDE.md`, `INSTALL.md`,
  `docs/dance-clips.md`.
- Check: those files name `~/jotunheimPress/companion-assistant/` for imports, and `data/` for
  accounts and the bundled files.
- Needs: S-1, S-2.
- Ticket: #169
- Done 2026-12-06: README, INSTALL.md (the stack path, `run-podman.sh`, moving between installs), `docs/dance-clips.md` and CLAUDE.md (a new "The user's own files" section, the file tree) name `~/jotunheimPress/companion-assistant/` for imports; `data/vrm` and `data/dance` are left only for the bundled files. The wiki lives on GitHub, outside the repo: not changed (D-11).

### [x] S-4: This machine runs it (moves your 5 models: ask first)
- Release, then `stack frontend update companion-assistant` and `stack companion-assistant`.
- Check: the 5 models are in `~/jotunheimPress/companion-assistant/models/`; each card that used
  one still shows its avatar; Studio's model picker lists bundled and imported models once each.
- Undo: move them back into `data/vrm/` and install the previous release.
- Needs: S-1 to S-3 merged.
- Ticket: #170
- Done 2026-12-06: released v0.2.0 (pre-release); `stack frontend update companion-assistant` (now at 068f084), then `run-podman.sh --rebuild` (it has no build step, so the old image would have stayed). It moved the 5 imported models to `~/jotunheimPress/companion-assistant/models/` with matching SHA-256s; `baseline.vrm` and `pix.vrm` stay in `data/vrm/`. The container mounts the root with `JOTUNHEIM_USER_ROOT` set and is healthy; in it, the model list has each model once and Mira's card finds `pix_1.vrm` in the user folder. Found: the list also shows the hidden `.seeded-pix.vrm` marker as an unusable model; v0.1.0 did the same (pathlib's `*.vrm` matches dot-files), so it isn't from this change (Q-1).

## Likely failures

1. A card names a model that was moved → same file name, found by D-4's lookup → S-1, S-4.
2. Compose install (no variable in the container) → stays on `data/` → S-1's container test.
3. A user deletes a bundled model, then the seeding brings it back → unchanged behaviour
   (markers stay in `data/vrm/`) → S-1.
4. An upload interrupted mid-write → the `.part` file goes into the user folder and is removed
   in `finally` as today; dot-files are never listed → S-1.

## Not doing

- Moving accounts, characters, sessions, memory or settings (D-1).
- Card PNG exports to the user folder: they are browser downloads today.
- Changing `compose.yaml`.

## Decided while building

- **D-9: An import is renamed when its name is taken in either folder** (`baseline.vrm` →
  `baseline-1.vrm`), not only in the user's: otherwise it would hide a bundled model of that
  name everywhere. (Claude)
- **D-10: `scripts/dance/convert.py` writes to the user's dance folder by default**
  (`--out` still overrides): it is how a user adds a clip, so its default follows S-1. (Claude)
- **D-11: The GitHub wiki isn't changed in this branch.** It isn't in the repo; any page there
  naming `data/vrm/` for imports needs editing on GitHub after the merge. (Claude)
