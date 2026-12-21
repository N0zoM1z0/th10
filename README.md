# 東方風神録 ～ Mountain of Faith

Agent workflow: follow the highest-priority requirements in [AGENTS.md](AGENTS.md). Use affected exact checks and searchable Markdown knowledge; ordinary notes do not require full CI or replay.

<p align="center">
  <img
    src="resources/title-screen.png"
    width="640"
    alt="Original Japanese TH10 1.00a title screen">
</p>

<p align="center">
  <img src="resources/progress.svg" alt="TH10 reconstruction progress">
</p>

This project reconstructs the original Japanese TH10 version 1.00a executable.
It tracks target identity, candidate boundaries, origin, source presence,
codegen exactness, native-product closure, runtime semantics, and portability as
separate facts.

## Play on Windows

The whole-program product build runs on Windows with the data files from your
own Japanese TH10 v1.00a installation. Build it from WSL with the pinned
VC7.1 SP1 toolchain:

```bash
scripts/repo-python scripts/verify-target.py
scripts/repo-python scripts/build.py --fresh
```

Stage `build/windows-i386/th10.exe` in a writable Windows folder next to the
stock `th10.dat` and `thbgm.dat` (on the same NTFS volume they can be
hard-linked), together with the two command files and the practice launcher:

```bash
original='/mnt/c/Games/TH10-original'
game='/mnt/c/Games/th10-reconstruct'
mkdir -p "$game"
ln -- "$original"/{th10.dat,thbgm.dat} "$game/" 2>/dev/null || cp -- "$original"/{th10.dat,thbgm.dat} "$game/"
cp -- build/windows-i386/th10.exe "$game/th10-reconstructed.exe"
cp -- scripts/windows/'Play TH10.cmd' scripts/windows/'Practice TH10.cmd' "$game/"
```

- **`Play TH10.cmd`** runs the reconstruction with the original rules.
- **`Practice TH10.cmd`** starts it through `th10-practice.exe`, which verifies
  the adjacent executable's SHA-256 and returns early from
  `PlayerHandleCollisionHit`, so bullets, lasers and enemy contact never hit
  the player. The executable on disk is not modified. Replays recorded with
  it only stay in sync when played back through the practice launcher.

The launcher source ([scripts/windows/practice-launcher.cpp](scripts/windows/practice-launcher.cpp))
pins one reviewed build. After a new link, update its SHA-256, the function
address from `th10.map` and the expected entry bytes, then build it with the
pinned compiler: `cl /nologo /MT /O1 practice-launcher.cpp advapi32.lib /link /SUBSYSTEM:CONSOLE /OUT:th10-practice.exe`.
`th10-practice.exe --check` verifies the adjacent build without starting it.

Gameplay is checked against retail by playing public replays on both
executables and comparing every frame; see [docs/REPLAY_TESTING.md](docs/REPLAY_TESTING.md).

## Exact target

Supply your own legal copy at the ignored path `resources/th10.exe`.

| Property | Required value |
| --- | --- |
| Version | original Japanese 1.00a |
| Size | `487,936` bytes |
| SHA-256 | `2f14760b6fbbf57549541583283badb9a19a4222b90f0a146d5aa17f01dc9040` |
| MD5 | `7dc488d82c81dd4aee4ba098b8804d83` |
| Image base | `0x00400000` |
| Entry point | `0x004537DC` |

The pinned [thcrap version database](https://github.com/thpatch/thcrap-tsa/blob/f08b582ce57bce800955dd371fc9a68dbad5b324/base_tsa/versions.js)
classifies this exact SHA-256 as `th10`, `v1.00a`, `(original)`; patched
and Steam executables have different digests.

```bash
scripts/repo-python scripts/verify-target.py
scripts/repo-python scripts/validate-tracking.py --require-target
scripts/repo-python scripts/report-reconstruction-status.py
```

Original executables, game data, Ghidra projects, decompiler output, and
downloaded tools are private and never committed.

## Current status

[PROGRESS.md](docs/PROGRESS.md) is generated from the ledgers and is the count
authority. Every tracked boundary has been reviewed, and some functions still
have indeterminate origin. Exact coverage refers to the currently classified
authored code. The Windows i386 product, runtime semantics and portability
remain open.

A new agent reads [AGENTS.md](AGENTS.md), then [the current handoff](docs/RE_HANDOFF.md)
for owner priorities, then the selected owner's source and ledger rows.
[KNOWLEDGE_BASE.md](docs/KNOWLEDGE_BASE.md) holds durable TH10 findings and
[RE_ARTIFACTS.md](docs/RE_ARTIFACTS.md) covers private inputs, retained
contexts and cleanup.

Use `scripts/repo-python`; it enforces the locked Capstone package. Verify the
private target before target work. Check toolchain declarations and run the
execution smoke on setup, toolchain changes or a compiler/Wine problem.
The pinned VC7.1 SP1 candidate reports compiler/linker build6030. Original
production partitions, flags, libraries, resources and link order remain open.

```bash
scripts/repo-python scripts/verify-target.py
scripts/repo-python scripts/verify-toolchain.py --check
scripts/repo-python scripts/ci.py
```

Default CI checks changed Python/JSON/TOML/CSV/Shell syntax and whitespace,
including staged changes. It uses only Python 3.11+ and Git. Regenerate progress with
`scripts/repo-python scripts/progress.py` when ledger inputs change. Historical
host fixtures, failure/lifecycle simulations, sanitizer sweeps and mutation
reports are not current gates. Run the affected comparator self-tests
directly when changing comparison infrastructure. The diagnostic ratchet
`scripts/check-frontier.py` reads nonexact baselines in `config/frontiers.toml`.

Exact work compares complete native owners, every relocation/resolved field,
fixed local destinations, actual ABI and required callee bindings. Select only
new/affected exact owners, for example:

```bash
scripts/repo-python scripts/replay-exact-units.py \
  --unit hint-frame-update --unit hint-update-callback --json
```

Selected units with the same complete recipe share one cold artifact. Source
or header sharing alone does not require replaying every consumer. Omitting
selectors rebuilds the historical cohort and is inappropriate for ordinary
bounded work. Matching size or a structural candidate grants no exact credit.

Linked-PE acceptance binds the complete PDB contribution, PE/map/PDB identities
and exhaustive field manifest to the original target. Its incomplete harness
is not a runnable reconstructed product. See [ORACLES.md](docs/ORACLES.md),
[RE_WORKFLOW.md](docs/RE_WORKFLOW.md) and [TOOLS.md](docs/TOOLS.md).

Keep required private inputs and current comparison contexts as described in
[RE_ARTIFACTS.md](docs/RE_ARTIFACTS.md). Historical archives, duplicate snapshots
and old reports can be deleted after recording useful findings.

## Required phase order

1. Reconcile authored boundaries and recover exact historical-toolchain units.
2. Close and exercise the faithful Windows i386 product, including data owners,
   initializers, resources, libraries, and runtime scenarios.
3. Perform semantic reconstruction using both the original target and the
   reconstructed native i386 product as runtime Oracles.
4. Start portability only after the native semantic baseline is trustworthy.

## Maintainer Navigation

- [Semantic reconstruction rules](docs/SEMANTIC_RECONSTRUCTION.md) — evidence boundary, bounded batch workflow, and dual-oracle acceptance.
- [Semantic subsystem index](docs/SEMANTIC_INDEX.md) — subsystem-to-source index across `src/`.
- [Source ownership and build map](docs/SOURCE_MAP.md) — VC7.1 `/GL` + non-`/GL` build graph and per-subsystem validation entries.
- [Semantic batch history](docs/SEMANTIC_HISTORY.md) — reproducible batch records with exact unit results and open items.
- [ANM resource index](docs/ANM_RESOURCE_INDEX.md) & [Sound resource index](docs/SOUND_RESOURCE_INDEX.md) — separated integer ID namespaces.
- [Position independence and data layout](docs/POSITION_INDEPENDENCE.md) — relocatable storage, shared-alias contracts, and reordered-link verification.
- [Current reconstruction handoff](docs/RE_HANDOFF.md) — active branch status, commands, and next work.

## Project map

- [`AGENTS.md`](AGENTS.md) — mandatory session and evidence rules.
- [`config/target.toml`](config/target.toml) — target and observed PE facts.
- [`config/build.toml`](config/build.toml) — explicit open whole-build graph.
- [`config/tools.lock.toml`](config/tools.lock.toml) — compiler, linker,
  frontend, optimizer, resource-tool, linked-code decoder, and headless-Wine
  lock.
- [`docs/RE_WORKFLOW.md`](docs/RE_WORKFLOW.md) — reconstruction loop and gates.
- [`docs/ORACLES.md`](docs/ORACLES.md) — claim-specific falsification rules.
- [`docs/RE_HANDOFF.md`](docs/RE_HANDOFF.md) — current owners, retained comparisons and resume commands.
- [`docs/RE_ARTIFACTS.md`](docs/RE_ARTIFACTS.md) — required private inputs, current unresolved contexts, and cleanup policy.
- [`docs/KNOWLEDGE_BASE.md`](docs/KNOWLEDGE_BASE.md) — TH10-only knowledge.

## Credits

Thank you to levzzz and the contributors to
[th10-decomp](https://github.com/levzzz5154/th10-decomp) for sharing their
TH10 reconstruction and research. Their MSVC sources and recovery notes have
informed source structure, control-flow hypotheses and compiler analysis here.

## License

This project uses the [MIT license](LICENSE). Reference-derived portions retain
th10-decomp's [original MIT copyright and permission notice](docs/licenses/th10-decomp-MIT.txt),
along with the notices accompanying individual adapted components.
