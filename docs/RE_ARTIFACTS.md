# TH10 private inputs and retained artifacts

[RE_HANDOFF.md](RE_HANDOFF.md) identifies the next owner and its current
source/artifact distinction. The checkout supplies source, recipes and ledgers;
the following inputs remain private and local.

## Protected inputs

- Keep the read-only Japanese TH10 v1.00a executable at `resources/th10.exe`.
  Run `scripts/repo-python scripts/verify-target.py` before target work.
- Keep `.tools/`, this game's Wine prefix, `ghidra-project/`, analyzer runtime
  state and `_reference/`. See [SHARED_TOOLS.md](SHARED_TOOLS.md).
- Keep `build/match-linked/` and `build/match/`. The linked comparator needs
  each owner's PE, MAP and PDB; find each link through
  [match-units.toml](../config/match-units.toml). A cold
  `build-match-unit.py --unit NAME` rebuilds any of them.
- Keep `build/windows-i386/` (the current product build and practice
  launcher) and `build/runtime/` (the replay Wine prefix, `replays/` and
  retail `reference/` traces). See [REPLAY_TESTING.md](REPLAY_TESTING.md).
- Keep D3D adapter evidence (`.analysis/d3d-adapter-*`), `docs/evidence/`,
  and the factory/agent contexts under `.analysis/factory-*` and
  `.analysis/gpt-*`.

## Current unresolved context

Every authored function except `EnemyLaserType1View::CheckPoint` is exact.
Its frontier `laser-type1-check-point` rebuilds from
[frontiers.toml](../config/frontiers.toml) and needs no private context.

## Reclaimed storage (2026-12-22)

After the 2026-12-22 preview release, the cleanup removed:

- release scratch: the save-file and replay-save runs and their prefix copies;
- replay suite outputs: the retail traces for the two saved replays moved
  into `build/runtime/reference/`;
- the uploaded release ZIP;
- probe builds no unit references (`build/probe-backlog`, `build/midi-event`,
  `build/shake-schedule`, `build/stage-dispatch`, two unreferenced
  `match-linked` directories);
- per-owner `.analysis/` contexts from November for owners that are now exact.

Together this reclaimed about 520 MB.

The November contexts included four detached historical worktrees with
uncommitted experiments: bullet transform ABI, ECL run acceptance, StartSpell
acceptance and draw varargs. Their base commits are in `main`. Every owner
they targeted is now exact from committed source. The uncommitted diffs are
gone and their registrations were pruned.

Before further cleanup, inspect `git status`, `git worktree list` and this
file. Preserve dirty trees and active comparison inputs. Record useful
findings in the knowledge base, then remove superseded experiments without
replacement archives; Git retains tracked history.
