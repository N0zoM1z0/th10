# 東方風神録 ～ Mountain of Faith

> [!NOTE]
> The [Windows x86 reconstruction preview](https://github.com/N0zoM1z0/th10/releases)
> uses data files from your own Japanese TH10 v1.00a installation.
> [Play on Windows](#play-on-windows) covers both the preview release and source builds.
> The playthrough below uses the player invincibility practice launcher
> (`Practice TH10.cmd`).

Agent workflow: follow the highest-priority requirements in [AGENTS.md](AGENTS.md). Use affected exact checks and searchable Markdown knowledge; ordinary notes do not require full CI or replay.

A function-by-function C++ reconstruction of the original Japanese **Touhou 10:
Mountain of Faith** v1.00a executable, rebuilt with the original VC7.1 SP1
compiler (`13.10.6030`, whole-program `/GL` + `/LTCG`). A function counts as
exact only when its complete comparison extent — code bytes, switch tables,
literal data, and all relocations — cold-builds byte-identical to the original.

<p align="center">
  <a href="https://www.youtube.com/watch?v=Eax05zr1s1E">
    <img src="https://i.ytimg.com/vi/Eax05zr1s1E/maxresdefault.jpg" width="640" alt="Watch Marisa's TH10 Lunatic Stages 1–4 run on YouTube">
  </a>
</p>

[▶ Watch on YouTube](https://youtu.be/Eax05zr1s1E) · Marisa Kirisame (Magic User, MarisaC) · Stages 1–4 · Lunatic · Player invincibility practice launcher enabled

<p align="center">
  <img
    src="resources/title-screen.png"
    width="640"
    alt="Original Japanese TH10 1.00a title screen">
</p>

<p align="center">
  <img src="resources/progress.svg" alt="TH10 reconstruction progress">
</p>

## Play on Windows

### Run the preview

Download the Windows x86 ZIP from
[Releases](https://github.com/N0zoM1z0/th10/releases) and extract it to a
writable folder, such as `C:\Games\th10-reconstruct`. Copy `th10.dat` and
`thbgm.dat` from your Japanese v1.00a installation into that folder (on the
same NTFS volume, you can hard-link them instead of copying).

- Run **`Play TH10.cmd`** for normal gameplay with the original rules.
- Run **`Practice TH10.cmd`** to start via `th10-practice.exe` with player
  invincibility enabled: bullets, lasers, and enemy contact never hit the
  player. The launcher patches only the running process; the executable on
  disk is unchanged. Replays recorded this way stay in sync only when played
  back through the practice launcher, so use `Play TH10.cmd` for replays you
  want to share.

Keep `th10.cfg`, `scoreth10.dat`, and `replay/` when updating an existing
folder. To verify the downloaded archive, open PowerShell in the download
folder and compare the hash with `SHA256SUMS.txt`:

```powershell
Get-FileHash -Algorithm SHA256 .\th10-reconstruction-preview-windows-x86-2026.12.21.zip
```

You can also verify the adjacent playable binary before launching practice mode
with `.\th10-practice.exe --check`.

### Build from source

#### 1. Prepare the Japanese v1.00a game

Install the Japanese full version of TH10 v1.00a (patched and Steam
executables have different digests). The commands below use
`C:\Games\TH10-original` as the example path.

| File | Used for |
| --- | --- |
| `th10.exe` | Original Japanese v1.00a executable, for target verification and exact comparisons. The product build does not read it; its resources are compiled from [src/th10.rc](src/th10.rc). |
| `th10.dat` | Game resources for the playable build. |
| `thbgm.dat` | Music archive for the playable build. |

#### 2. Set up the build environment

Build in an x86-64 Ubuntu 24.04 WSL 2 terminal and run the result directly on
Windows. Keep the clone inside the WSL filesystem (for example under `~/src`).
If WSL is new to your machine, install Ubuntu 24.04 from an administrator
PowerShell and restart if prompted
([Microsoft WSL setup](https://learn.microsoft.com/en-us/windows/wsl/install)):

```powershell
wsl --install -d Ubuntu-24.04
```

In Ubuntu, install Git, Python 3, Xvfb, and 32-bit-capable Wine, then clone
this repository:

```bash
sudo dpkg --add-architecture i386
sudo apt update
sudo apt install git python3 xvfb wine wine32:i386

mkdir -p ~/src
cd ~/src
git clone https://github.com/N0zoM1z0/th10.git
cd th10
```

Provide VC7.1 SP1 (`13.10.6030`) and its Win32 Platform SDK files using the
pinned revision in [config/tools.lock.toml](config/tools.lock.toml):

```bash
git clone https://github.com/archaic-msvc/msvc710_sp1.git .tools/msvc710-sp1
git -C .tools/msvc710-sp1 checkout --detach cf62606064633dd8441aa2feffe34792099cc366
```

Attach the shared Wine launcher using
[the one-time standalone Wine setup](docs/SHARED_TOOLS.md#wine-setup-for-a-standalone-build).
An existing Factory-provisioned checkout can use its configured Wine prefix.

#### 3. Verify the target and build

Run these commands from the checkout in WSL. Adjust the original path to match
your installation:

```bash
original='/mnt/c/Games/TH10-original'
cp -- "$original/th10.exe" resources/th10.exe
scripts/repo-python scripts/verify-target.py
scripts/repo-python scripts/verify-toolchain.py --check
scripts/repo-python scripts/build.py --fresh
```

This builds `build/windows-i386/th10.exe` with its `.map` and `.pdb`. All
global `.rdata`, `.data`, and `.bss` storage is compiled natively from C++
([src/ProductStrings.cpp](src/ProductStrings.cpp),
[src/ProductGlobals.cpp](src/ProductGlobals.cpp)) plus the zero-initialized
layout in [src/ProductBssLayout.asm](src/ProductBssLayout.asm). To also run
the position-independence checks (`th10.exe` against the reverse-ordered
`th10-reordered.exe` at base `0x00500000`), see
[Position independence](docs/POSITION_INDEPENDENCE.md).

#### 4. Stage the executable and start the game

From the same WSL terminal, copy the data files, playable binary, and command
files into a separate writable Windows folder. Keep `th10.cfg`,
`scoreth10.dat`, and `replay/` when updating an existing folder:

```bash
game='/mnt/c/Games/th10-reconstruct'
mkdir -p "$game"
cp -- "$original"/{th10.dat,thbgm.dat} "$game/"
cp -- build/windows-i386/th10.exe "$game/th10-reconstructed.exe"
cp -- "scripts/windows/Play TH10.cmd" "scripts/windows/Practice TH10.cmd" "$game/"
```

Open the folder in Windows Explorer and run `Play TH10.cmd` (or run
`.\th10-reconstructed.exe` from PowerShell). On first start the game asks for
fullscreen or windowed mode.

The optional practice launcher
([scripts/windows/practice-launcher.cpp](scripts/windows/practice-launcher.cpp))
pins a reviewed executable's SHA-256, the `PlayerHandleCollisionHit` address
from `th10.map`, and its entry bytes. Each link writes a new PE timestamp, so
update the pin after rebuilding. See
[Windows playtesting](docs/RE_HANDOFF.md#windows-playtesting-and-replay-validation)
for the VC7.1 compile command and replay checks.

## Exact target

Place your own legal copy at the ignored canonical path `resources/th10.exe`.
Repository tools use that path by default (`TH10_TARGET_PATH` is only for
deliberate local overrides). Original executables, game data, analysis
databases, decompiler output, and downloaded tools are private and never
committed.

| Property | Required value |
| --- | --- |
| Version | original Japanese 1.00a |
| Size | `487,936` bytes |
| SHA-256 | `2f14760b6fbbf57549541583283badb9a19a4222b90f0a146d5aa17f01dc9040` |
| MD5 | `7dc488d82c81dd4aee4ba098b8804d83` |
| Image base | `0x00400000` |
| Entry point | `0x004537DC` |

The pinned [thcrap version database](https://github.com/thpatch/thcrap-tsa/blob/f08b582ce57bce800955dd371fc9a68dbad5b324/base_tsa/versions.js)
classifies this exact SHA-256 as `th10`, `v1.00a`, `(original)`.

## Status and checks

Live ledger-derived counts and exact bytes are in
[docs/PROGRESS.md](docs/PROGRESS.md):

- **Exact codegen:** `756 / 757` confirmed authored functions
  (`277,050 / 277,276` bytes) pass cold VC7.1 SP1 comparison, within `1,673`
  canonical exact units (`347,447` bytes). The open frontier is
  `EnemyLaserType1View::CheckPoint` (`0x0041F670`), which matches instruction
  for instruction except for two swapped stack slots. Another `561` reviewed
  functions have indeterminate origin (compiler-generated versus source-written).
- **Native data & position independence:** the normal link at `0x00400000`
  and the reverse-ordered link at `0x00500000` keep shared-alias storage,
  struct-interior offsets, and the verified `.reloc` pointer contracts intact
  ([details](docs/POSITION_INDEPENDENCE.md)).
- **Runtime parity:** the product build matches retail on every gameplay
  frame of 13 public replays covering all six shot types, Easy through Lunatic,
  and Extra, played through every stage under Wine
  ([REPLAY_TESTING.md](docs/REPLAY_TESTING.md) ·
  [results](docs/KNOWLEDGE_BASE.md#windows-product-runtime-validation-2026-12-21)).
  Replays saved by the product play identically on retail, and
  `scoreth10.dat` files written by either executable load in the other.

Read-only preflight and CI checks:

```bash
scripts/repo-python scripts/verify-target.py
scripts/repo-python scripts/validate-tracking.py --require-target
scripts/repo-python scripts/report-reconstruction-status.py
scripts/repo-python scripts/ci.py            # fast syntax and whitespace checks
```

Exact work replays only new or affected units, for example
`scripts/repo-python scripts/replay-exact-units.py --unit ecl-vm-start-subroutine --json`.

## Documentation map

- [AGENTS.md](AGENTS.md) — session, evidence, retention, and checkpoint rules.
- [docs/RE_HANDOFF.md](docs/RE_HANDOFF.md) — active restart guide, product and PI build commands, Windows playtesting, and replay validation.
- [docs/SOURCE_MAP.md](docs/SOURCE_MAP.md) — subsystem file map (`126` `.cpp` carriers) and the VC7.1 `/GL` + non-`/GL` build graph.
- [docs/SEMANTIC_INDEX.md](docs/SEMANTIC_INDEX.md), [docs/ANM_RESOURCE_INDEX.md](docs/ANM_RESOURCE_INDEX.md), and [docs/SOUND_RESOURCE_INDEX.md](docs/SOUND_RESOURCE_INDEX.md) — subsystem declarations, recovered protocols, and ID namespaces.
- [docs/SEMANTIC_RECONSTRUCTION.md](docs/SEMANTIC_RECONSTRUCTION.md) and [docs/SEMANTIC_HISTORY.md](docs/SEMANTIC_HISTORY.md) — semantic/readability policy and batch records.
- [docs/KNOWLEDGE_BASE.md](docs/KNOWLEDGE_BASE.md) — verified TH10 findings, compiler notes, and failed approaches.
- [docs/RE_WORKFLOW.md](docs/RE_WORKFLOW.md) and [docs/ORACLES.md](docs/ORACLES.md) — bounded reconstruction loop and acceptance policy.
- [docs/POSITION_INDEPENDENCE.md](docs/POSITION_INDEPENDENCE.md) and [docs/REPLAY_TESTING.md](docs/REPLAY_TESTING.md) — relocatable layout checks and frame-by-frame replay comparison.
- [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md), [docs/TOOLS.md](docs/TOOLS.md), and [docs/SHARED_TOOLS.md](docs/SHARED_TOOLS.md) — observed layout, Ghidra runner, and standalone Wine setup.
- [docs/RE_ARTIFACTS.md](docs/RE_ARTIFACTS.md) — private inputs, retained contexts, and cleanup policy.
- [docs/PROGRESS.md](docs/PROGRESS.md) — generated ledger totals (`scripts/progress.py`).
- [config/match-units.toml](config/match-units.toml), [config/matches.csv](config/matches.csv), [config/frontiers.toml](config/frontiers.toml), and [config/build.toml](config/build.toml) — canonical build and exactness manifests.

## Contribute

This reconstruction was built with AI coding agents. There is still room to
improve runtime testing, recovered semantics, and future portability.
Contributions and feedback are welcome:

- **Testing and bug reports.** Try different shot types, difficulties, Extra,
  stage practice, replay saving, and score/config flows.
  [Report bugs](https://github.com/N0zoM1z0/th10/issues/new) with your release
  or commit, OS, reproduction steps, and expected versus actual behavior
  (replays or screenshots help).
- **Replays.** Run [the replay suite](docs/REPLAY_TESTING.md) on more public
  replays, or contribute replays that desynchronize from retail.
- **Semantics and readable code.** Improve remaining field/helper names, types,
  and comments while keeping affected exact units and PI layout checks green.
- **Exact frontier.** Close the stack-slot difference in
  `EnemyLaserType1View::CheckPoint` (`0x0041F670`, frontier
  `laser-type1-check-point`), and track the remaining unledgered `.text`
  gap functions listed in [docs/RE_HANDOFF.md](docs/RE_HANDOFF.md).

## Credits

### Original game

**ZUN / 上海アリス幻樂団 (Team Shanghai Alice)** created Touhou Project and
the original *Mountain of Faith* (TH10) game, characters, artwork, and music
([Team Shanghai Alice](https://www16.big.or.jp/~zun/)). The original game
files and assets belong to their creator.

### Reconstruction, references, and testing

- **N0zoM1z0** maintains the reconstruction and supplied the Japanese v1.00a
  reference installation, Windows playtesting, and the Marisa Lunatic
  playthrough recording. AI coding agents assisted
  with source recovery, tooling, and verification
  ([repository history](https://github.com/N0zoM1z0/th10/commits/main/)).
- **levzzz and the [th10-decomp](https://github.com/levzzz5154/th10-decomp)
  contributors** shared their TH10 reconstruction and research. Their MSVC
  sources and recovery notes informed source structure, control-flow
  hypotheses, and compiler analysis; adapted portions keep their
  [MIT notice](docs/licenses/th10-decomp-MIT.txt).
- **nmlgc and the ReC98 contributors** provided the position-independence
  definition used here. **TH08**, **TH09**, **TH075**, **TH04**, and **TH095**
  supplied whole-function matching, the replay pacing approach,
  semantic/readability standards, VC7.1 comparison tooling, and documentation
  templates
  ([ReC98](https://github.com/nmlgc/ReC98) ·
  [TH08](https://github.com/N0zoM1z0/th08) ·
  [TH09](https://github.com/N0zoM1z0/th09) ·
  [TH075](https://github.com/N0zoM1z0/th075) ·
  [TH04](https://github.com/N0zoM1z0/th04) ·
  [TH095](https://github.com/N0zoM1z0/th095)).
- **[thcrap / thcrap-tsa](https://github.com/thpatch/thcrap-tsa)** provided the
  pinned version hash database for TH10 v1.00a.
- **[Maribel Hearn's Gensokyo Replay Archive](https://maribelhearn.com/gensokyo)**,
  which preserves the replays of the former replays.gensokyo.org, and the
  replay authors provided the public replays used to verify runtime parity
  against the original Japanese executable.
- **[X.Org Xvfb](https://www.x.org/releases/current/doc/man/man1/Xvfb.1.xhtml)**
  and **[Mesa llvmpipe](https://docs.mesa3d.org/drivers/llvmpipe.html)**
  provided the isolated display and software rendering for automated Wine
  replay comparisons.

### Toolchain

- **Microsoft** provided Visual C++ .NET 2003 SP1 (`13.10.6030`) and the Win32
  Platform SDK with the DirectInput 8 and DirectSound libraries used by the
  Windows x86 build; the `d3d9.dll`/`d3dx9_31.dll` import libraries are
  generated during the build.
  Thanks to the **archaic-msvc** contributors for preserving the pinned
  toolchain ([msvc710_sp1](https://github.com/archaic-msvc/msvc710_sp1)).
- **[Wine](https://www.winehq.org/)** runs the compiler, linker, and headless
  replay checks on Linux. **[Touhou Reconstruction Factory](https://github.com/N0zoM1z0/touhou-reconstruction-factory)**
  supplies the shared runtime launcher and keeps each game's Wine prefix and
  analyzer project isolated ([SHARED_TOOLS.md](docs/SHARED_TOOLS.md)).
- **[Ghidra](https://github.com/NationalSecurityAgency/ghidra)**,
  **[Eclipse Temurin](https://adoptium.net/temurin/)**,
  **[Capstone](https://www.capstone-engine.org/)**, and
  **[Python](https://www.python.org/)** support headless binary analysis, Java
  hosting, x86 disassembly, and build/verification tooling.

## License

Original project code and documentation use the [MIT license](LICENSE).
Portions adapted from th10-decomp retain its
[original MIT copyright and permission notice](docs/licenses/th10-decomp-MIT.txt),
along with the notices accompanying individual adapted components. These
licenses do not cover the original game or its assets.
