# Werewolf Viewer - Development Guide

> **Keep this file up to date.** When making changes to the project (code, dependencies, algorithms, commands, etc.), update the relevant sections of this file to reflect the current state.
>
> **Always commit after changes.** After any edit to the codebase, stage and commit the changes to git with a descriptive message.

## Project Overview
Web-based werewolf (狼人杀) tournament video viewer that auto-detects night phases and masks character role names to avoid spoilers. Designed for 京城大师赛 (Beijing Masters) tournament videos.

## Directory Structure
```
werewolf_viewer/
├── CLAUDE.md              # This file — keep up to date with changes
├── LICENSE                # GNU AGPL v3 (AGPL-3.0-only), the FSF's text unmodified; notice + section 7 permission in README (see "License")
├── .gitattributes         # eol for the scripts (LF .sh, CRLF .cmd/.ps1), whatever core.autocrlf says
├── scripts/               # Server instances (see "Server instances" below)
│   ├── start.sh           # start.sh [prod|dev]: start an instance in the background
│   ├── stop.sh            # stop.sh [prod|dev]
│   ├── deploy.sh          # deploy.sh [REF] [--force]: move prod's worktree to a commit
│   ├── dev-library.sh     # dev-library.sh ID... | --all: hard-link games into videos-dev/
│   └── *.cmd, *.ps1, common.ps1   # Windows versions of the four (see "Native Windows")
├── .run/                  # Runtime files: <instance>.pid, <instance>.log (gitignored)
├── .prod/                 # Production git worktree, detached at the deployed commit (gitignored)
├── videos-dev/            # Dev instance library: hard-linked video.mp4 + copied metadata (gitignored)
├── processing/            # Python video analysis scripts
│   ├── venv/              # Python virtual environment (pyenv + venv)
│   ├── requirements.txt   # Dependencies: yt-dlp, paddleocr, paddlepaddle (3.3.1, 3.2.2 on Windows), opencv-python
│   ├── platform_compat.py # What differs on Windows: venv path, UTF-8 output, rename retries (no-ops elsewhere)
│   ├── analyze.py         # Main pipeline: runs night + name analysis (parallel by default)
│   ├── analyze_night.py   # The scan (threaded) and the nights: red light, sidebar, studio screen, sound
│   ├── analyze_cards.py   # Card-viewing (看牌) detection: 2x2 split screen or seat tour (camera motion)
│   ├── broadcast.py       # What repeats in a broadcast, learned from its own pixels: sidebar, studio screen, role board, breaks
│   ├── sound.py           # Nights by ear: the commentators or the players (ffmpeg + a linear classifier per game)
│   ├── analyze_names.py   # Roles, sides and masks: PaddleOCR on the sidebar's role columns
│   ├── models/            # Local PaddleOCR model weights (gitignored, fetched on first use)
│   │   ├── PP-OCRv6_medium_det/  # Text detection model (in use, ~59MB)
│   │   ├── PP-OCRv6_medium_rec/  # Text recognition model (in use, ~73MB)
│   │   └── PP-OCRv5_server_*/    # Previous models, only benchmark_ocr.py uses them (~165MB)
│   ├── benchmarks/        # Ground truth and benchmarks (tracked; the dir is in .gitignore, so new files need git add -f)
│   │   ├── ground_truth.py    # Card viewings, nights, early boards and roles of 75 broadcasts, read off their frames
│   │   ├── benchmark.py       # The analysis against that ground truth (--roles, --sequential)
│   │   ├── benchmark_full.py  # Night + name + full pipeline profiling
│   │   ├── benchmark_hardware.py  # Full-analysis time + peak memory on this machine (README "Processing time")
│   │   └── benchmark_ocr.py   # OCR model configuration benchmark (server vs mobile)
│   └── download.py        # YouTube video downloader via yt-dlp
├── videos/                # Downloaded videos + metadata (not in git)
│   └── <video-id>/
│       ├── video.mp4      # Downloaded video file (H.264 + AAC, plays in every browser; the analysis reads it)
│       ├── info.json      # {title, video_id} from YouTube
│       ├── metadata.json  # {night_phases, card_phases, board_phases, name_masks, role_map, ...} from analysis
│       └── viewer_state.json  # {bookmarked, position, duration, ...} bookmark + resume point
├── tests/                 # Browser end-to-end tests on the synthetic demo library
│   ├── requirements.txt   # playwright
│   └── e2e/               # harness.py, run.py, test_player.py, test_bookmarks.py, test_mobile.py, test_jobs.py, readme_screenshots.py
└── web/                   # Vite + vanilla JS frontend
    ├── .node-version      # v24.14.0 (used by fnm)
    ├── package.json       # packageManager field pins pnpm version for corepack
    ├── vite.config.js     # Dev server + video file serving middleware
    ├── index.html
    ├── public/            # favicons, background.png, manifest.webmanifest (home-screen app)
    └── src/
        ├── main.js        # App initialization, video list sidebar, phone list tabs
        ├── player.js      # WerewolfPlayer class (custom controls, masks, overlays, touch, fullscreen)
        └── style.css      # ends with the phone / tablet / touch section
```

## Environment Setup

### Python (processing)
```bash
# Python managed by pyenv, venv in processing/venv/
source processing/venv/bin/activate
# Then run: python3 processing/analyze.py ...
```

### Node.js (web frontend)
```bash
# Node managed by fnm (Fast Node Manager)
# .node-version in web/ pins to v24.14.0
# pnpm managed by corepack (bundled with Node), pinned via packageManager in package.json
# IMPORTANT: must load fnm + enable corepack before running node/pnpm commands
eval "$(fnm env --use-on-cd)" && corepack enable && cd web && pnpm dev
```

### Windows (no WSL, no elevated terminal; see "Native Windows" below)
```powershell
winget install Git.Git Python.Python.3.11 Schniz.fnm Gyan.FFmpeg DenoLand.Deno Microsoft.VCRedist.2015+.x64
py -3.11 -m venv processing\venv                 # the interpreter is processing\venv\Scripts\python.exe
processing\venv\Scripts\python -m pip install -r processing\requirements.txt
scripts\start.cmd [prod|dev]                     # also scripts\stop.cmd, deploy.cmd, dev-library.cmd
processing\venv\Scripts\python processing\analyze.py --video-id=VIDEO_ID
processing\venv\Scripts\python tests\e2e\run.py  # after pip install -r tests\requirements.txt; Scripts\playwright install chromium
# In a shell without fnm on PATH (new terminal, no profile):
fnm env --shell powershell | Out-String | Invoke-Expression
```

### Key Commands
```bash
# Download a video (default quality: 1080p): YouTube's H.264 + AAC version
# (formats 299 + 140, moov first), the one format every browser plays (see
# "H.264 only"); a video without one gets another codec and a warning.
# Downloads to video.download.mp4, renamed to video.mp4 only on success
# (an interrupted merge can't leave a truncated video.mp4 blocking re-download)
source processing/venv/bin/activate
python3 processing/download.py --video-id="VIDEO_ID"
# To replace a game's video (damaged, or an AV1 download from before
# 2026-10-29), delete its video.mp4 and run the same command: metadata.json,
# edits and viewer_state.json stay, and the timeline is the same

# If downloads fail with "Requested format is not available" or SABR warnings,
# yt-dlp is stale — YouTube breaks old versions quickly. Update it with:
#   processing/venv/bin/pip install -U "yt-dlp[default]"
# download.py and /api/search prefer processing/venv/bin/yt-dlp over PATH,
# so updating the venv copy is sufficient.
#
# If downloads fail with "n challenge solving failed" / "Some formats may be
# missing": YouTube requires solving JS challenges (since 2026-07). yt-dlp
# needs a JS runtime (brew install deno) plus the solver package yt-dlp-ejs
# (included in the yt-dlp[default] pip extra).
#
# If downloads die mid-stream with "HTTP Error 403: Forbidden" (a few % in):
# YouTube's PO-token enforcement invalidated that client's stream URLs.
# FIRST update yt-dlp (its maintainers rotate default clients to ungated
# ones; 2026-08-19 moved to visionos and fixed this). download.py tries the
# default clients first (2 attempts, since the 403s are intermittent), then
# falls back to player_client=web_embedded. If both break, sweep clients:
#   yt-dlp --extractor-args "youtube:player_client=CLIENT" -f "bestvideo..." --print format_id URL
# or install a PO token provider (bgutil-ytdlp-pot-provider).
#
# If a download crawls (~2 MB/s, every 10 MB chunk request stalling before
# data flows): YouTube throttled that download session. 2026-10-29 it hit the
# H.264 format 299 on both clients (default 2 of 28 sessions, web_embedded 1 of
# 13; the rest ran 4-37 MB/s; both clients serve the same file, byte for
# byte). Restarting the download gets a new session (download.py
# resumes the .part; the UI's Stop deletes it). yt-dlp's --throttled-rate
# re-extracts without any limit, so it is not used
#
# GOTCHA: if `processing/venv/bin/pip list | grep yt-dlp` shows version
# "None", the venv has duplicate yt_dlp-*.dist-info dirs and `pip install -U`
# silently does nothing (this pinned us to a stale version in 2026-08).
# Fix: pip uninstall -y yt-dlp; rm -rf venv/lib/python3.11/site-packages/yt_dlp*;
# pip install -U "yt-dlp[default]"

# Analyze a video (generates metadata.json, parallel by default)
python3 processing/analyze.py --video-id="VIDEO_ID"

# Re-analyze but keep the user's edited nights / masks (original_* takes the new detection)
python3 processing/analyze.py --video-id="VIDEO_ID" --keep-edits

# Analyze with full sequential mode (for debugging / comparison)
python3 processing/analyze.py --video-id="VIDEO_ID" --sequential --workers 1

# Run just night detection (threaded scan by default)
python3 processing/analyze_night.py videos/<id>/video.mp4
python3 processing/analyze_night.py videos/<id>/video.mp4 --workers 1  # sequential

# Check the analysis against the ground truth: every game of it on disk (videos/,
# videos-dev/), or the given IDs; --roles reads the roles too, --sequential
# compares a one-thread scan. After any change to the analysis
python3 processing/benchmarks/benchmark.py [ID ...] [--roles] [--sequential]

# Comprehensive benchmark: night + name detection + full pipeline profiling
cd processing/benchmarks && python3 benchmark_full.py                    # all GT videos
cd processing/benchmarks && python3 benchmark_full.py VIDEO_ID1 VIDEO_ID2  # specific videos

# Start / stop a server instance in the background (persists after terminal close)
scripts/start.sh          # prod: http://localhost:5173/, .prod worktree, videos/
scripts/start.sh dev      # dev:  http://localhost:5174/, this tree, videos-dev/
scripts/stop.sh [dev]

# Deploy committed code to production (refuses while a prod job runs)
scripts/deploy.sh         # HEAD; or scripts/deploy.sh <commit>

# Start web dev server interactively (must load fnm + corepack first)
eval "$(fnm env --use-on-cd)" && corepack enable && cd web && pnpm dev

# For video IDs starting with dash, use: --video-id="-XXXX"
```

## Server instances (prod / dev, since 2026-10-25)
The user watches games on the server while development goes on, so there are two:
- **prod** (`scripts/start.sh`, port 5173): runs from `.prod/`, a git worktree detached at the
  deployed commit, and serves the real library `videos/`. Its `processing/venv` and
  `processing/models` are symlinks to the main tree's (gitignored); `web/node_modules` is its own
  (`pnpm install` by deploy.sh when the lockfile changes). `scripts/deploy.sh [REF]` checks the
  worktree out at REF; the running Vite server picks it up itself (page reloads; a vite.config.js
  change restarts it and drops in-memory jobs, hence the refusal while `/api/job-status` shows an
  active job; `--force` overrides). Never edit files under `.prod/`.
- **dev** (`scripts/start.sh dev`, port 5174): runs from this working tree (hot reload) with
  `WEREWOLF_VIDEOS_DIR=videos-dev`. `scripts/dev-library.sh ID...|--all` hard-links video.mp4 and
  copies info.json/metadata.json, so dev analyses, edits and deletes never touch production.
  `VITE_INSTANCE=dev` makes the page say "dev" (header badge, amber top rule, tab title).
- Both bind 0.0.0.0. The e2e tests start their own throwaway servers on free ports.
- New analysis code reaches production videos only by re-running it over `videos/` (↻ in prod
  after a deploy, or a CLI script); videos with `original_*` fields carry the user's corrections.
  The S23E38/E39 games there keep what 7c30962 found (user, 2027-01-01, asked about re-analysing them: "i will only watch
  S24 games from now on so no need for reanalyzing").
- On Windows the same instances come from `scripts\start.cmd` etc.; `.prod`'s shared directories are
  junctions instead of symlinks, and stopping a server also ends its running jobs.

## Native Windows (since 2026-11-02)
User request: "add and test the windows compatibility for this project using this Windows 11 desktop PC ...
I tend to have a native windows support instead of relying on WSL ... make sure its behavior on MacOS won't
be affected". Windows code sits behind platform checks (`processing/platform_compat.py`, `WINDOWS` in
web/vite.config.js and tests/e2e/harness.py) or is a no-op elsewhere; the `.sh` scripts are untouched. No step
needs an elevated terminal.
- **Scripts**: `scripts\start.cmd`, `stop.cmd`, `deploy.cmd`, `dev-library.cmd` run the `.ps1` beside them with
  `-ExecutionPolicy Bypass` (a fresh Windows' Restricted policy refuses .ps1 files; in PowerShell `scripts\start`
  without the extension picks the .ps1, so always write `.cmd`). `common.ps1`: `$Root`, `Use-Node` (fnm reading
  web\.node-version when installed, else the node on PATH), `Install-WebPackages` (`corepack pnpm`, because
  `corepack enable` needs elevation under Program Files; Node 25+ has no corepack, then a pnpm on PATH),
  `Get-ServerProcess` (a PID file only counts if that process's command line has vite.js: Windows reuses PIDs
  quickly and stop kills a tree). start.ps1 runs node + vite.js directly inside `cmd /d /c "... > log 2>&1"` under
  `Start-Process -WindowStyle Hidden` (its own hidden console, so it survives the terminal), waits up to 20 s for
  the port and prints the log if the server died; a port already in use is refused first, or the wait would connect to
  whatever holds it and report "started". deploy.ps1 uses junctions for `.prod`'s venv and models (no elevation or
  Developer Mode). GOTCHA: **`git worktree remove --force` follows junctions** and deletes the real venv and models
  (Git for Windows 2.44, checked on a sacrificial target; PS 5.1's `Remove-Item -Recurse`, Git Bash's `rm -rf` and
  `shutil.rmtree` do not), and it then stops at pnpm's dangling junctions in node_modules with half a tree left. So
  deploy.ps1 locks the worktree, which makes git refuse and doesn't hinder a checkout. To remove it: `cmd /c rmdir` each
  junction, `Remove-Item -Recurse -Force .prod`, `git worktree unlock .prod`, `git worktree prune`. Keep the .ps1
  files ASCII (Windows PowerShell reads a file without a BOM in the ANSI code page). `fnm exec corepack` doesn't work
  (corepack is a .cmd, fnm exec runs executables only); `fnm exec node` does
- **Jobs** (vite.config.js): `spawnForJob` is `detached` only off Windows. There `detached` means DETACHED_PROCESS:
  python has no console, so each console program it starts (yt-dlp, ffmpeg, the OCR subprocess) would open a window;
  `windowsHide` (CREATE_NO_WINDOW) gives them one hidden console to share. `process.kill(-pid)` fails with ESRCH there
  (swallowed: Stop did nothing, then the delete hit locked files), so `killJobTree` runs `taskkill /T /F`
  synchronously. `removeDir` retries (locks linger a moment) and never throws: an exception in the async middleware
  is an unhandled rejection that ends the server. A venv's python.exe is a launcher for the real python, so every
  script is two processes, and `stop.cmd` ends running jobs too, being the same process tree
- **Encoding**: a redirected or piped Python prints in the ANSI code page, where cp1252 can't encode role names
  (UnicodeEncodeError on `print("...看牌...")`, the OCR subprocess's log file, a server job). Importing
  `platform_compat` reconfigures stdout/stderr to UTF-8 and sets PYTHONUTF8 for Python children; vite.config.js sets
  PYTHONUTF8 for its children. Every `open()` of ours names `encoding="utf-8"`: on this zh-CN PC the default is cp936,
  so a default-encoding read of metadata.json garbles or raises. Check with `python -X warn_default_encoding`
- **Paddle**: Windows builds have oneDNN (`paddle.base.core.is_compiled_with_onednn()`; the Mac's 3.3.1 does not), and
  Paddle 3.3 crashes in its oneDNN executor on the detection model: `(Unimplemented)
  ConvertPirAttribute2RuntimeAttribute not support [pir::ArrayAttribute<pir::DoubleAttribute>]` at
  onednn_instruction.cc:118, as soon as OCR runs (the recognition model is fine; `set_mkldnn_op` and deleting single
  fuse passes don't help, and there is no kernel blacklist flag in this build). Without oneDNN it works but one
  frame takes 16.5 s and `cpu_threads` has no effect (M4: 7-8 s); on 3.2.2 with oneDNN a frame takes 2.0 s (detection
  0.2 s against 3.1 s, recognition 0.03 s against 0.12 s). So requirements.txt pins 3.2.2 on Windows (env marker; pip reports no
  change for the Mac's venv), and `_init_ocr` passes `enable_mkldnn=False` for any oneDNN build on 3.3.x
  (a stale venv; presumably Linux x86 too, untested). Windows pip also installs `opencv-python` next to paddlex's
  `opencv-contrib-python==4.10.0.84`, both into cv2/; the contrib wheel lands last, as on the Mac (`cv2.__version__`
  4.10.0 on both), and `opencv-python<5` keeps the unpinned one off the new major version
- **Non-ASCII paths**: Paddle's C++ on Windows can't open a model file on a path with non-ASCII characters
  (`(NotFound) Cannot open file ...inference.json`), so a Chinese user or folder name stopped all OCR. `_init_ocr` then
  loads the models through relative paths from inside processing/models (plain ASCII whatever the directory is
  called); the first-run download goes through `official_models[name]`, which fetches without loading. OpenCV (FFmpeg
  backend), Node, yt-dlp and ffmpeg all handle such paths
- **Path length**: without long paths (the default) `pip install` fails when the clone's path is longer than ~90
  characters (the longest file, in modelscope, is 134 under site-packages, which is 34 under the clone). Even with
  long paths on, `LoadLibrary` refuses a DLL over 260 (`DLL load failed ... The filename or extension is too long`), so
  ~150 is the real limit (numpy.libs' openblas name is the longest, 68)
- **File locks**: Windows refuses a rename over a file anything has open and a delete of a file open without
  FILE_SHARE_DELETE (Python's `open`, OpenCV's FFmpeg; Node's own streams share delete, so deleting a game while it
  streams works). `replaceFile` (vite.config.js) and `replace_file` (platform_compat) retry on Windows. A program can
  also hold a file with no sharing at all (share mode 0); `readFileSync` then throws EBUSY and a read stream emits
  `error`, and one request for such a file used to end the server (an unhandled rejection, an unhandled event). Now
  `sendFile` listens and a catch-all around the async middleware answers 500 or closes the connection. Reads while
  metadata.json is replaced are fine: 15,000 reads during 14,000 replaces, none failed. GOTCHA when stress-testing: a new
  connection per request exhausts Windows' ephemeral ports within seconds, and that looks exactly like a dead server;
  use persistent connections and check the listening socket (psutil.net_connections)
- **Firewall**: the first start binds 0.0.0.0, and Windows Firewall asks whether node.exe may accept connections. The
  rule it adds names the node.exe path (fnm's, so a new Node version asks again)
- **Video and browsers**: Playwright's Chromium, Chrome and Edge all decode the H.264 + AAC downloads on Windows
- Security: `/..%5c..%5cREADME.md`, `/CON`, `/NUL`, `/C:/Windows/win.ini` and the like fall through to index.html, and
  Vite's `/@fs/` answers 403. `video.mp4::$DATA` and `METADATA.JSON` reach the same file inside the library, nothing else
- **Performance** (`benchmark_hardware.py`, 2026-11-02, Ryzen 7 7800X3D, 8 cores / 16 threads, 32 GB, Windows 11, Defender
  on): full analysis 1.2-3.6 min for 39 min-2 h 28 games, decode 1.2-1.5 min per hour, peak 2.0-3.0 GB, 12.5-14.5 logical
  CPUs busy on average (oneDNN's OpenMP threads spin; not tuned). Frame OCR 2.0 s, sidebar check 0.95 s, banner check 0.26 s.
  Two at once give no gain here: 4.7 + 4.8 min against 1.9 + 2.6 alone. CUDA (paddlepaddle-gpu 3.2.2, cu126, wheel only
  on Paddle's own index, `--no-deps` or pip probes that slow index for every dependency): frame 0.17 s, sidebar 0.10 s,
  banner 0.02 s, full analysis 58-120 s against 96-156 s. It warns about CUDNN 9.9 vs 9.5 on this PC, harmlessly so far
- **Verified on this PC, 2026-11-02**: same video files as the Mac, 8 games from S21-S23 (EC-1bimFjo4, X5J6PIMh368,
  zla5T_T4UKQ, 40RdPP2AuMs, 7SG4f3ZpZP0, qLx2H23Yg9k, LoeYtJO3Gq0, 9Yij3uRUp1M; open, hidden roles, re-deal, tour, split
  screen, unlit first night): nights and cards equal to the hundredth of a second, all roles and factions equal, masks
  within 0.001, bands within 0.0001 (CUDA build on 3 of them: the same). GROUND_TRUTH + CARD_GROUND_TRUTH pass. A YouTube
  download differs from the Mac's copy of the same game in 6 bytes, ffmpeg's version tag (Lavf61 vs Lavf62). The e2e
  suites pass on Chromium: 206/206 here, 201/201 on the Mac (183 + the jobs suite; the Mac's metadata.json is
  byte-identical before and after this work on 8 real games and the 3 demo games). `run.py mobile --webkit` is 53/54 here (54/54 on the Mac): Playwright's Windows port of WebKit
  completes rapid seeks out of order (`seeking@252 ... seeked@147`) and reports videoWidth 372 for a 1920 video, so a
  drag ends at the wrong time; no browser a person uses runs that engine on Windows. A fresh clone following the README (Git's default
  autocrlf=true, a path with spaces, Node removed, a clean home, Restricted policy, not elevated), then a browser: search,
  Download, analysis, open, play. A clone under `狼人 杀\` with a home under `家\`: first-run model download, analysis,
  both instances, deploy. Node 22 from a zip without fnm; Node 26 without corepack (clear error), with pnpm (works)
- Not tested: Windows 10, Python 3.12 / 3.13 on Windows, Windows on ARM, a real phone against a Windows server (the LAN
  path was checked from the Mac with curl); nor anything of the 2026-12-31 rewrite of the analysis (the fast scan, the
  sound through ffmpeg, the tiled OCR): the figures and results above are the version's before it

## License (since 2026-12-08)
User requests, 2026-12-08: "Choose a LICENSE that prevent commercial use and make sure all used code also open-source",
then "find one that prevent commercial use 'except for author acceptance'" (PolyForm Noncommercial 1.0.0 was committed for
that but replaced before it was pushed: it was never published), then "Now I don't want non-commericial license anymore
just want a stricter open-source license" and "Yes then use AGPL-3.0 and push".
- **GNU AGPL v3, version 3 only** (SPDX `AGPL-3.0-only` in web/package.json; "AGPL-3.0" as the user wrote it is SPDX's
  deprecated id for that). Strong copyleft plus section 13: a changed version shared as a download or run as a network
  service must offer its users the complete source. The plain GPL v3, the alternative offered, lacks the network clause,
  the main gap for a web app. "Only", not "or later": a future AGPL applies only if the author chooses it. The author, as
  the only copyright holder, can still grant other terms (the README invites requests); outside contributions would need
  the contributor's agreement (a CLA) for that
- **Where the text lives**: `LICENSE` is the FSF's file unmodified (gnu.org/licenses/agpl-3.0.txt, sha256 0d96a4ff...;
  identical, whitespace aside, to choosealicense.com's copy that GitHub's license detection compares against). Add nothing
  to it: that matcher (licensee) needs 98% similarity, so a preamble or an appended notice can make GitHub show "Other".
  The copyright notice, the grant and the additional permission are in the README's License section
- **Version 3 is what the dependencies require**: Paddle, PaddleOCR, PaddleX, OpenCV and most others are Apache-2.0,
  compatible with GPL / AGPL v3 but not v2. The other copyleft parts fit: python-bidi 0.6.7 is LGPL-3.0, certifi and tqdm
  MPL-2.0 without the "Incompatible With Secondary Licenses" notice, mutagen GPL-2.0-or-later (yt-dlp's process only),
  x264 / x265 in OpenCV's macOS FFmpeg GPL-2.0-or-later
- **Additional permission** (section 7; the GPL FAQ's template, #GPLIncompatibleLibs, without its braced sentence about
  source, since these libraries' source isn't available): conveying the project combined with aistudio-sdk, Intel MKL /
  OpenMP / IPP as in the PaddlePaddle and OpenCV packages, the Microsoft Visual C++ runtime, or NVIDIA CUDA / cuDNN. It
  matters only to someone shipping a bundle (an installer, a container image). A new dependency that isn't under an
  AGPL-compatible license must be added to it, which only the copyright holder can do
- **Before**: MIT, from 2026-03-11 (300ab99) through 7c30962. Those versions stay MIT for anyone who has them; the change
  covers what comes after. Every commit is the user's (Claude as co-author), so nobody else had to agree
- **What the project uses** (audited 2026-12-08). Nothing third-party is in the repository (`git grep` for copyright /
  "adapted from" / license headers finds only LICENSE and a .gitignore comment), so the question is only which licenses
  the project gets combined with at run time:
  - Python: the closure of processing/requirements.txt + tests/requirements.txt is 79 packages (markers evaluated, extras
    followed): MIT, BSD, Apache-2.0, ISC, PSF, MIT-CMU, Unlicense, public domain, plus certifi and tqdm (MPL-2.0),
    python-bidi (LGPL-3.0) and mutagen (GPL-2.0+, from yt-dlp[default]). A real OCR run loads 62 of them into the analysis
    process, python-bidi, certifi and tqdm among them; mutagen and yt-dlp only ever run in yt-dlp's own process. All of
    them combine with AGPL v3. **aistudio-sdk** 0.3.8 (Baidu; PaddleX imports it at
    startup, paddlex/inference/utils/official_models.py, for its AI Studio model source) has no license anywhere: no file,
    nothing on PyPI, no public repository, "Copyright (c) 2023 Baidu.com, Inc. All Rights Reserved" in its files. The one
    dependency that isn't open source on paper; left as it is (keeping it out would mean a stub module before paddleocr
    loads, and pip installs it anyway)
  - Inside the wheels: the Mac's PaddlePaddle bundles BLAS/LAPACK and the GCC runtime (libgfortran, libquadmath), and
    OpenCV's macOS FFmpeg links x264 and x265 (GPL). Windows (the win_amd64 wheels, downloaded and listed): PaddlePaddle
    3.2.2 bundles mklml.dll and libiomp5md.dll (Intel MKL and OpenMP: closed source, free to redistribute) and mkldnn.dll
    (oneDNN, Apache-2.0); OpenCV's x86/x86_64 wheels link Intel IPP ICV statically (their LICENSE-3RD-PARTY says so) and ship
    FFmpeg as opencv_videoio_ffmpeg*.dll (LGPL)
  - Web: vite and its 10 packages, MIT / ISC / BSD-3-Clause (`pnpm licenses list --dev`). Fonts Cinzel, Manrope, Uncial
    Antiqua: OFL, loaded from Google Fonts by the browser
  - Separate programs: ffmpeg (Homebrew's build GPL-3.0-or-later, Gyan's Windows builds GPL too), deno (MIT), Node (MIT),
    Python (PSF), pyenv (MIT), fnm (GPL-3.0), git (GPL-2.0). Windows also needs Microsoft's Visual C++ runtime (closed), and
    the optional CUDA path NVIDIA's CUDA and cuDNN (closed)
  - Models: PP-OCRv6 medium det / rec, Apache-2.0 (their README and Hugging Face card)
  - Images: background.png was generated with Google Gemini (Google-signed C2PA Content Credentials, Gemini's sparkle mark
    bottom right); nothing in the favicons says where they came from; docs/screenshots show the synthetic demo
- Before adding a dependency, check its license: `pnpm licenses list --dev` in web/; for Python each distribution's
  License-Expression, License and classifiers (importlib.metadata). It must combine with AGPL v3 (MIT, BSD, Apache-2.0,
  ISC, PSF, MPL-2.0, LGPL, GPL-2.0-or-later or v3; not GPL-2.0-only, EPL-1.0, CDDL) or go into the additional permission.
  Code copied into the repository: MIT, BSD or Apache-2.0 with their notices kept; GPL / AGPL / LGPL code by others would
  combine too, but it would stop the author from granting other terms for the whole. Whoever bundles the dependencies with
  the project (an installer, a container image) takes on their licenses too

## Algorithm Notes

### Season 24 (2026-12-31)
User request: "I want you to refine and optimize the night detecting and role masking algorithm for the new season 24 and
test it extensively. I guess the visual signal might change a bit. In order to do that you will need to generate ground
truth yourself by checking the video carefully." S24 had aired E01-E11 by then, 35 games, 45.1 h.
- **What S24 changed**, and what the code of 2026-10 (git 18bc712) made of it (11 games run: nights
  right in 6, card viewing missed in 5, roles read but every villager's side wrong):
  - night light: the red floor reads R/G 2.45-2.55, right at the old threshold, so nights fell apart (E06 G3), and the
    studio's purple day light reads 1.6, like the close-ups of a night. A picture of the judge covers the bottom right
    corner for much of the night, the commentators stand in the bottom middle. Some nights have no red light at all (the
    third of E08 G1, the second and third of E09 G1). Red things in a duel's close-ups became a 110 s "night" (E01 G2)
  - card viewing: always the split screen (since S23E28), now for 18-85 s, its vertical seam up to 3 px off the centre
    since E11 (not found); E01 G1 shows it for only 4 s (the players check their cards in the table shot first)
  - ribbons: villagers' are brown, which counted as red: **every villager was marked as a wolf** in all games; the
    Christmas evening (E08) has other ribbons, sidebar and set, with golden wolves
  - the watermark touches seat 12's label, so the two were read as one text; notes run to 13 characters, past the masks
  - E03 G2 showed the full role board for 2 s in the middle of day 1
- **Method**: 13 games to develop on; then the other 22, one after another, as unseen tests: boundaries read off the frames
  to 0.25 s and roles by eye first, only then one run of the detector and the role reader, then a look at everything that
  sticks out of the masks. On that first run the roles were right in all 22 and the phases in 20: E02 G1's card viewing was
  missed (a player introduced in front of a red picture counted as a night before it) and E09 G1's unlit night ended 9 s
  late. E04 G3 had notes past the mask, which is why their reach is measured now. With those fixed all 35 S24 games are
  right, and all 39 older ones with ground truth
- **Then a witness of its own, the sound** (below), to check that ground truth: it agrees with every marked night of the 61
  games it was asked about, and found one that nobody had: S23E28 G3's last (1:10:17-1:12:20, eye masks on behind a split
  screen that had been up since 1:06:28, no red light, the dawn picture only in the small panels). The detector uses it since
- **Three more unseen tests at the end**: S23E28 G1 and S23E29 G1/G2, of which only the first night had been marked, were
  downloaded again and read by eye before the detector ran. Card viewings, nights and roles were right at the first run but
  for one end: S23E28 G1's last night was 5 s too long (the red dress below; fixed)
- **The first game after the deploy**, S24E12 G1 of 2027-01-01, came with a new set (沙海梵踪) and a new sidebar (red,
  teal and brown ribbons, vote badges beside them). Searched, downloaded and analysed through the page, on a server
  with prod's environment, and read by eye before looking at the result: card viewing and nights within 0.5 s, 12 roles and
  sides right, no note outside the masks in 433 looks. Nothing had to be changed for it
- **Another studio** (the junior tournament 京城小师赛, 261221 G2: purple set and sidebar, yellow notes, no red light, no
  studio pictures, no card viewing on screen): all 12 roles and sides right, three of them new to ROLE_NAMES (撒加, a wolf
  by its ribbon, 史昂, 童虎; added since), masks in place, no false night. But no night is found there at all, so the
  masks stay on throughout; its nights only show in the players' eye masks and the missing sidebar
- **Masks over whole games**: one look every 8 s (S24, S23E38/E39) or 16 s of 55 whole games of S22-S24, all 35 of S24 among
  them, 17,858 in all: no line of the notes sticks out of a mask (the measure's one alarm was a golden cooking pot). The
  longest, 13 characters on S24E04 G3's right side, ends at 0.687 of the width, its mask at 0.682. Up to S21E04 the notes
  are smaller and white, which the measure doesn't see; on frames they end well inside
- **If the light changes again**: with the red light taken out of the scan altogether, the 11 split-screen games on disk
  still give every card viewing and first night (ending at the first sidebar, 30-62 s late) and, by sound alone, all 24
  later nights: 17 to within 12 s, three to within 47 s, and two pairs merged over the half-minute day between them. With
  only the first night's light taken out all nights come out, that one 2-7 s longer (47 s in one game)
- Nothing season-specific is stored: the sidebar, the studio screen's pictures and the ribbon colours are learned from each
  video, so a new skin (E08's was up for one evening) needs no change

### Night Phase Detection (analyze_night.py, broadcast.py, sound.py)
Rewritten 2026-12-31 (above). What tells a night: red light on the floor, no player sidebar, the studio screen, which
reads 天黑请闭眼 at every nightfall and 天亮请睁眼 at every dawn (since S23E26), and the commentators' voices. Half of a night
is shown from other cameras, so the light alone gives pieces of it.
- **Scan** (`scan_video` -> `Scan(t, red, motion, thumbs, strips)`): every 2 s the corners' redness, the thumbnail change
  over the next 0.25 s (for the seat tour), a 32x18 colour thumbnail and the two role columns at 90 px height
  (`role_strip`). 3 threads, each with its own capture; `--workers 1` for one
- **Redness** (`_frame_redness`): R / (max(G, B) + 1) of the mean colour of a bottom corner (x 2-12 % / 88-98 %, y 88-93 %),
  the larger of the two. Night 2.4-4.0, day 0.8-1.6, purple light included (against R/G: the blue in it counts). A burst
  starts at RED_THRESH 2.0 and lasts while >= KEEP_THRESH 1.7 (`find_red_clusters`)
- **Did the light change, or the camera?** (`red_bursts`) A burst is `lit` / `dark` when its light was seen to come on / go
  off over a shot the camera stayed on: no camera cut within two samples, redness < OFF_THRESH 1.5 outside, and the whole
  lower half of the picture changed with it (`_glow`, GLOW_STEP 0.10; 0.11-0.6 at 118 real changes, <= 0.08 when somebody
  steps out of a red pillar's way). Cuts are told by structure, not brightness (`camera_cuts`: correlation of the grey
  thumbnails below the studio screen < 0.62; 0.69-0.98 at 100 changes of the light, which change every pixel, mostly < 0.5
  at cuts). Bursts under MIN_BURST 6 s that are neither are dropped: a costume, a can. An interruption of up to MAX_BLINK 7 s
  (somebody in front of the corner) doesn't end a burst, a change of the light does. Once the light was seen to go off over
  a shot, a few seconds of red while the camera stays on it aren't the light, unless it is seen to come on again: a red dress
  walking past the corners had made S23E28 G1's last night 5 s too long
- **Joining** (`same_night`): two bursts belong to one night unless a day is in evidence between them: the sidebar shows
  (`_day_between`), the dawn picture shows after the first or the nightfall picture at the second, or, for a gap of
  MIN_DAY 16 s and more, the light was seen to go off or to come on. Longest gap 180 s, 300 s where the studio screen is
  known (the wolves' discussion keeps the camera away for 152 s in S23E26 G3). That replaces the old rules about cuts, tint and
  gap lengths, and decides the short days after self-destructs (24-34 s) that each of them had needed an exception for.
  `_is_night`: at least MIN_PHASE_DURATION 15 s (S23E28 G1's game ends 22 s into its last night, all others last 39 s and
  more; red bursts by day last up to 10 s, one 28 s) and a change of the light (none of those had one), a studio picture or
  three bursts to show for it
- **Player sidebar** (`broadcast.sidebar_presence`): its ribbons are the same pixels in every sample that shows it while
  the studio behind changes, so the steadiest pixels of the role columns give its picture, the samples matching that refine
  it, and a sample shows the sidebar when 60 % of those pixels match (seen: nearly all or none). One OCR reading confirms
  that it is a sidebar. If nothing can be learned every question goes to OCR (`_Evidence`). Red bursts with the sidebar up
  are dropped
- **Studio screen** (`broadcast.PhaseScreens`): OCR looks for each picture at up to three changes of the light, then its
  thumbnail finds all other showings, each read once more. Samples of one showing are up to SCREEN_GAP 10 s apart: the
  camera cuts to a player and back. Older broadcasts have none (known after 3-12 readings)
- **Unlit nights** (`unlit_nights`): a nightfall picture no known night accounts for starts one, up to the next dawn picture
  or the sidebar's return (at most 600 s). Not right after a night: S24E08 G3 played the wrong picture at a dawn
- **Sound** (`sound.py`, `heard_nights`, `_add_heard`): by day the players talk, at night their microphones are closed and
  the commentators do, over music. ffmpeg decodes the sound during the scan (4 s per game, 8 kHz mono; without ffmpeg or a
  sound track there is no such evidence), and a linear classifier on the levels of 20 bands over 4 s (mean, spread, quiet
  moments) learns the difference from the game's own nights and sidebar days. Tried on minutes it hasn't heard it gets 90-100 %
  of the night right and 96-100 % of the day (MIN_RIGHT 0.7, or it isn't used). It hears the commentators, not the night, so
  the picture has the last word: a night is added only where they are heard for HEARD_MIN 40 s and more without the sidebar
  and not over a card viewing, the final role board (`first_board`) or a break's picture (`off_game`: what fills 20 s and more of
  the time before the game and shows in none of its nights and days, i.e. their set, title cards). Next to a known
  night (< MIN_DAY) it extends that one. Tested on 61 games: nothing added but S23E28 G3's missed night; any one later night
  hidden from the detector is found again, 145 of 145 (start -7..+3 s, end -2..+10 s in 90 % of them), and from the first
  night alone 142 of 142 later ones
- **Boundaries**: `refine_boundaries` finds the change of the light at 0.25 s on exact frames; ENTRY_BUFFER 2 s before,
  EXIT_BUFFER 1 s after. Where the light changed while the camera was elsewhere (`lit` / `dark` false) the night starts or
  ends at the studio's picture instead (`_reach_screens`, up to 60 s away): the close-ups between carry the players' roles
- **First nights** (`_link_first_nights`, CARD_NIGHT_LINK 90): the night after a card viewing starts exactly where that
  ends (user request 2026-10-25: "the 看牌 phase can also be used to correct the beginning and the end of the first
  night"). Red light before the first card viewing's end, or inside one, is ignored (`_mute_cards`: the red tablecloth in a
  tour's close-ups started S22 first nights 10-40 s early). If no night starts within 90 s it was missed and is inserted:
  - **covered by the commentators** (`_covered_night_end`): hidden-roles broadcasts cut back to the set shown before the
    tour (S22E47 G2/G3, S22E48 G1, S23E24, S23E25 G3, S23E29 G3). It must return within COVER_WITHIN 30 s and stay for
    COVER_MIN 30 s (mean thumbnail difference < COVER_SAME 20, gaps < 12 s); the night ends when it leaves, or when the
    table it cuts back to loses its red light
  - otherwise it runs to the first sidebar (S22E48 G2: no red light and no studio picture, ends ~35 s late, never early)
- **Early role boards** (`broadcast.early_boards`, metadata `board_phases`): the full-screen board of all roles belongs to
  the end of the game. Its thumbnail is learned there; a picture like it earlier in the game, for up to 30 s in all, is
  read once (`role_board_visible`) and its fades are found at 0.1 s, with 1 s of cover around. The viewer covers the whole
  picture then
- **Fast scan**: decoding is most of the work, and every second frame of YouTube's H.264 is one no other frame refers to.
  FFmpeg leaves those out with `avdiscard;nonref`, which OpenCV hands on from OPENCV_FFMPEG_CAPTURE_OPTIONS (set only while
  the scan opens its captures): 40 % less CPU. A sample is then up to 3 frames late. GOTCHA: OpenCV doesn't count the frames
  left out, so CAP_PROP_POS_FRAMES is wrong on such a capture and a seek lands up to a few seconds late; the scan goes by
  CAP_PROP_POS_MSEC and seeks with a lead (SEEK_LEADS), and everything that needs an exact frame opens its own ordinary
  capture. On Windows FFmpeg may keep the environment it was loaded in, so the variable is set after a first capture;
  should it not arrive there, all frames are decoded, with the same results (not tried on Windows yet). Against a scan of
  every frame (28 games, 60,415 samples): 38 / 22 / 107 samples change sides of 2.0 / 1.7 / 1.5, 125 cut verdicts, 83 of the
  sidebar and 183 motions over 12 differ; nights and card viewings are the same
- `analyze_phases(path, scan=..., levels=...)` reuses saved `scan_video()` / `listen()` results, to work on the rest without
  the scan. Threaded and sequential scans give the same result (`benchmark.py --sequential`)
- **Performance** (2026-12-31, `benchmarks/benchmark_hardware.py` on this Mac mini: Apple M4, 4 performance + 6 efficiency
  cores, 16 GB): a whole analysis takes 0.7-2.3 min for games of 39 min to 2 h 28 (1.7-4.1 before the rewrite): decoding
  0.7-0.9 min per hour of video, 5.4-8.3 cores busy on average, peak 2.8-3.4 GB (main process + OCR child). Two at once take
  2.2 and 2.3 min against 1.1 and 1.7 alone, ~20% more throughput, 5.4 GB together. Efficiency cores only (`taskpolicy -c
  background`): 3.5 min instead of 1.1. The roles take 18-34 s alongside, listening 4 s. Decoding on the GPU through
  VideoToolbox was slower (the way back to the CPU). macOS's mediaanalysisd held 1-2 cores all the time. The README's
  Requirements section quotes these numbers; measure again after changes that move them. Downloads: the throttling note
  under Key Commands

### Card Viewing (看牌) Detection (analyze_cards.py, since 2026-10-25)
Before the first night every player checks their role card. Until S23E27 the director toured the twelve seats for it, 35-55 s
of close-ups joined by fast pans; since S23E28 (user report 2026-10-27) four fixed cameras show them all at once in a 2x2
split screen. Either way the night falls as it ends. A broadcast can deal twice (a game broken off before day 1): S21E05
G2, S23E24 G2/G3, S24E08 G2, S24E09 G3.
- **Split screen first** (`find_grids`): it costs nothing to look for, no older broadcast shows one before its first night,
  and the tour search would fine-scan the player introductions of every S24 game. Only when there is none, or when no red
  light follows it and a tour comes before it (the wolves' split screen in S22E48 G2's unlit night), the tours count
  - Coarse (`centre_lines`, on the scan's thumbnails): the seams lie on the frame's centre lines, which are thumbnail block
    edges. Contrast across the horizontal one over the lines beside it >= GRID_COARSE 1.6 (card grids 2.4-6.8)
  - Verify (`grid_seams`, 3 full frames, 2 must pass): the weakest of the four half seams >= GRID_SEAM 3.0 (card grids >=
    3.7, single pictures < 1, three-panel layouts <= 2.8). A seam may lie up to GRID_SEAM_SHIFT 4 px off the centre and
    spread over two pixels, its halves within 1 px of each other (S24E11: 2-3 px)
  - Night shows use 2x2 grids too (the wolves), so a grid counts only before any night: skipped when red light came on for
    GRID_NIGHT_RED 20 s of the last 180 (22 s or more before each of 41 wolves' grids, at most 12 before a card viewing),
    and the search stops after 60 s of red light in all. Not in daytime (`_day_before`), and a night has to follow: red light
    within 30 s (6 s for a grid shorter than 10 s: S24E01 G1's 4 s), or the commentators covering it and then the sidebar
    within 120 s (S23E29 G3; user report 2026-10-28). Only when no grid has either, the first one that the day's sidebar
    follows after 150-600 s counts too: a first night left unlit (S22E48 G2 had one, no split-screen game so far; tested by
    taking the light out of the scans)
  - After a re-deal the same four cameras return (GRID_SAME 25) without the sidebar in between
  - Edges (`_grid_edge`): outward at 0.25 s until a frame scores < 1.5; the grid dims with the studio at nightfall
- **Seat tour** (`find_tours`): the commentators, introductions and the night's table hold still, the tour keeps moving. The
  corner light can't tell it from the night (red tablecloth behind seats 10-12)
  - Coarse (`coarse_cores` on the scan's `motion`): runs of samples >= 12, gaps <= 12 s, >= 16 s long, starting in the first
    45 min
  - Fine (`fine_scan`, 0.5 s steps in +-60 s): split into shots, grown over shots < 15 s to the long still shot on each side
    (`grow_tour`), minus the table shot that hidden-roles broadcasts show for 5-10 s at nightfall (`_night_shot`)
  - Accept (`is_tour`): 25-80 s with pans >= 30 % and moving >= 30 %; a slower one (S21) at 15 % / 20 % when the red light
    follows within 30 s. Never in daytime: a false tour on day 1 would erase night 1, since red light before it is ignored.
    A later tour counts only as a re-deal, within 15 min and before the first day. At most 6 fine scans
- All 80 card viewings of the ground truth are found, none falsely, their ends within 0.5 s

### Roles and Masks (analyze_names.py)
Rewritten 2026-12-31 for S24 (above). Reads each seat's role from the sidebar, decides its side, and places the masks.
- **OCR**: PaddleOCR 3.7 with **PP-OCRv6 medium** det + rec (local copies in processing/models/, set up under a file lock on
  first use; PADDLE_PDX_DISABLE_MODEL_SOURCE_CHECK for offline starts; no document models). Chosen 2026-10 on 72 vertical
  labels: 69 right, v5 server 68, v5 mobile 59, Apple Vision 0. On the M4 the edges of one 1080p frame take ~7 s, whatever
  the thread count; CUDA is used if present, there is no Apple GPU support
- **Which frames** (`read_labels`): LOOK_FRAMES 64 frames between 16 % and 94 % of the game; those with the sidebar are
  found by its pixels (`broadcast.sidebar_presence`), without OCR
- **One reading for many frames** (`read_role_columns`): the two role columns (ROLE_COLUMNS: x 0.088-0.140 / 0.865-0.917, the
  same in every season) of TILE_FRAMES 4 frames, side by side in one picture: 2 s per frame instead of 7, and no note, name
  or badge gets in. Two such tiles, up to four while a seat has no label. Below y 0.95 only the ribbon is kept: the watermark
  touches seat 12's label. Fewer than 8 seats read this way (another layout): the outer 30 % of whole frames
  (`read_edges`, slower; tested by forcing it on S21-S24 games: the same roles)
- **Labels** (`_snap_role_kind`): vertical text only, exact names (ROLE_NAMES); then ROLE_ALIASES (what a season's font makes
  the OCR read in every frame: S21 艾巫 / 文巫 / 项言家, S22 自神), annotated roles (COMPOUND_ROLE_PREFIXES: 机械双刀 is the
  机械狼, 盗宝毒师 the 盗宝大师, whatever they learned or stole), containment, and edit distance 1. A label read the same way
  in 3 frames is kept as it is instead of being bent to a name one character away (诡术师 / 狼术师, 白泽 / 白痴; 九尾 before it
  was added), except with 4 characters or more (定序王丽 is 定序王子). **When a game shows a role as "Labels kept as read" or a
  seat as 未识别, add the role to ROLE_NAMES and to WOLF_ROLES or GOOD_ROLES**, or the misreading to ROLE_ALIASES
- **Side** (`faction` "wolf" / "good" / ""): by name where that tells (`_side_by_name`: 狼 in it, WOLF_ROLES, GOOD_ROLES);
  only 混血儿, 典狱长 and unknown roles go by the ribbon (`_side_by_ribbon`): the colour histogram of its upper half, the
  most alike among the same broadcast's ribbons whose names tell. Each of 264 ribbons in 22 games was closest to one of its
  own side; counting red against green pixels, the rule before, got 13 wrong and every S24 villager
- **Seats** from the row's height: rows sit at 0.103-0.117 + 0.16 i in every season (`_standard_row`), seat badges count only
  for rows elsewhere (an ornament read as "9" once moved S24E11 G1's whole left side). Every seat is in the role map: one
  whose label wasn't read gets its band from the fitted layout (`_fit_layout`) and role ""
- **Reveal bands**: the row's own label box ± BAND_PAD 0.035, at least BAND_GUARD 0.013 inside the midpoint to the next row,
  so no tip of a neighbour's ribbon shows, whose colour tells the side (user report 2026-10-15). `label` and `span` are
  stored and **player.js recomputes the band with its own copy of the two constants**, so tuning is a JS edit
- **Masks** (`build_masks`): from the role column outward 0.015, inward over the director's notes next to it ("验9查杀"),
  which give a role away as much as the label. NOTE_EXTEND 0.175 of the width covers lines of 11 characters; the longest line
  is measured (`_note_reach`: orange letters with a dark outline that stay while the picture behind them changes, between
  each look and the next three) and the mask follows it to at most 0.32 / 0.68, where the stage begins. Without labels
  DEFAULT_MASKS. User-made masks: S22E47 G1's were widened by hand to 0.172 in 2026-10, hence that default
- **Hidden-roles broadcasts** show 未知 until a role comes out in the game: two such frames set `hidden_roles` (titles don't tell).
  The viewer starts them with masks off and explains the empty panel. analyze.py writes **no nights** for them (user
  request 2026-10-26: "For hidden role games no night phase is needed at all"); the detector still finds them, and
  `--keep-edits` keeps nights the user added
- `processing/update_role_maps.py [ID...]` re-reads only the roles (~0.5 min per game) and leaves nights and hand-made masks
  alone, unlike ↻

### Pipeline (analyze.py)
- The night half runs in the main process, the role half in a subprocess (its own GIL and OCR), results through a temporary
  JSON file; a failing subprocess is repeated in the main process, its log printed. If the night half raises, the subprocess is
  killed. `--sequential` runs one after the other
- `--keep-edits` keeps edited nights and masks and puts the new detection into `original_*`

## Web Player Features
- Custom video controls at z-index 20 (above overlays)
- Night overlay: black screen during night phases
- Name masks: opaque overlay, visible only after first night ends, hidden during nights
- Masks are resizable via drag handles on edges, deletable via × button on hover
- **Role reveal panel** (right-edge slide-out, hover the ROLES tab): default all-blind. Revealing
  opens the mask over that player's row so the real role shows through (_fillSegments renders the
  opaque fill in segments with gaps at revealed rows). Two modes (button pair, remembered per
  browser, default By role):
  - **By seat**: rows are seat numbers 1-12; click to reveal that seat's role
  - **By role**: rows are the roles in play, with NO seat shown; clones are indexed (平民 1..4) and
    the index->seat assignment is a random permutation generated once per video and stored in
    localStorage (werewolf.roleorder.<id>) so labels stay stable but leak nothing. Pick one to
    'blend in' as that role; once revealed the row shows which seat it was
  Wolf-side players come in two kinds (PACK_WOLF_ROLES / LONE_WOLF_ROLES in player.js,
  `_wolfKind`): **pack** wolves wake together and know each other (狼人, 狼王, 白狼王, 黑狼王,
  狼美人, 狼术师 of 魔幻对决, 诡术师 of 诡术之境 -- two different roles), **lone** wolves neither meet
  the pack nor are known to it (机械狼, 假面, 盗宝大师, 九尾/九尾狐 of 青丘夜影, a 混血儿 that copied a
  wolf, 隐狼). Clicking a pack wolf reveals/hides the whole pack and never a lone wolf; clicking a
  lone wolf reveals that seat only. Wolf-side is the role map's `faction` (see "Roles and Masks") and
  the kind comes from the role name; an unknown wolf-side role is pack if its name contains 狼, else
  lone (never show more than the player would know). Rules checked on the web 2026-10-18 after the user corrected
  a first version that revealed every red ribbon as one team. In By seat mode the paw marker
  (dimmed for lone wolves) and its tooltip appear only on revealed rows (marking wolf seats up
  front gave the game away the moment the panel opened; user report 2026-10-15); By role rows
  keep it since the role name says wolf anyway. 白泽 (青丘夜影) is a correct role name, good side. Blind/All buttons; the revealed set persists per
  video. Needs a role map (re-analyze older videos). Hidden-roles broadcasts show an explanation only
- **Per-player wire frames on the masks** (`.name-mask-frame`, drawn by createNameMasks from the
  role map): one thin gold outline per seat band (dim while covered, glowing around a revealed row)
  with the seat number in the outer corner, so a mask reads as the sidebar's six slots. Gold was
  chosen because it is not the mask's dark navy/crimson. Videos without a role map get plain masks
- Masks default ON for every loaded video (spoiler-safe), OFF for hidden-roles broadcasts; the toggle
  is a per-video override. With no detected night phases masks stay on throughout (a detection
  failure must not leak)
- **Mute button** beside the volume slider; volume/mute persist per browser
- Headless UI checks run with Playwright installed in `processing/venv` (`processing/venv/bin/pip install playwright`;
  the chromium-headless-shell lives in ~/Library/Caches/ms-playwright). A scratch venv under /tmp decayed after
  three days (macOS purges unused /tmp files), which is why it moved here (2026-10-19)
- UI gotchas found by headless inspection (Playwright chromium-headless-shell works in this session;
  Google Chrome headless does not): (1) #role-panel must keep overflow visible -- its ROLES tab and
  hover trigger are ::after/::before placed outside the box, and overflow-y:auto clipped them so the
  panel could never open; the row list scrolls in .rp-body instead. (2) .name-mask has no border --
  the opaque .name-mask-fill must reach the box edge or a 1px sliver of video shows at the frame edge
  in Full mode; the crimson edge lines are inset box-shadows on the fill, and Full-mode masks overshoot
  the frame edge by 2px against subpixel rounding. (3) In fullscreen the browser forces the wrapper
  to fill the screen (UA !important rules; author CSS cannot resize it) and the video letterboxes
  inside, while masks are fractions of their container -- on a 16:10 MacBook screen every reveal
  gap drifted off its row. `_fitMasksToVideo` pins #name-masks to the video's content box on
  fullscreenchange/resize/loadedmetadata and clears the inline geometry on exit. (4) `#video-list li`
  sets `word-break: break-all` for long titles; episode headers override it with `white-space:
  nowrap` (only the date may ellipsize) -- without that, adding the "★n" count split "S01E01", the
  date and "2 games" mid-word in the 260px sidebar. The bookmark suite asserts one-line headers and
  info bar at 1600 and 1366 wide. (5) `load()` on a media element (switchVideo's reset, a new src)
  sets `paused` WITHOUT firing "pause", and drops the "pause" a `pause()` just before it had queued
  (HTML spec: the load algorithm removes pending media-element tasks): opening another game while
  one played left the pause icon over the paused game (user report 2026-10-26). The play button
  also redraws on "emptied" and "loadstart". (6) The same load rewinds to 0 while `duration` is NaN,
  so the timeupdate redraw (which needs a duration) left the progress bar alone, and a game opened
  without a resume point never seeks: the played and buffered bars kept the previous game's place
  until playback started (user report 2026-10-27). `_updateProgress` (time display + both bars,
  empty while the duration is unknown) also runs on "emptied" and "loadedmetadata"
- **Mask mode** (`Mask: Full` / `Mask: Roles` button, per-browser via localStorage, default Full):
  metadata.json always stores the OCR'd role-name box. Full mode renders each mask extended
  outward to its frame edge (`_renderedBox`), hiding player avatars/names too; only the inner
  edge handle is shown and resizes write back through the inverse transform (`_storeRenderedBox`),
  so switching back to Roles mode keeps the detected box. "+ Mask" in Full mode adds an
  edge-anchored mask on whichever side has none; in Roles mode it adds a center mask
- "+ Mask" button to manually add mask regions when auto-detection fails
- Night phase markers on progress bar (red segments, draggable handles)
- **Card viewing (看牌)** from metadata `card_phases`: teal segment(s) on the progress bar
  (`.card-marker`, tooltip "看牌 m:ss – m:ss", not editable) and teal rows in the left jump panel
  (`.card-jump-group`: a small card glyph + start/end buttons), placed before the night that follows
  them; the panel's tab reads PHASES (it was NIGHTS) and shows even for a game with no nights (hidden
  roles). The status line says "看牌 at m:ss". Masks now show from `min(first night end, first card
  end)` (and never during a night): the card viewing ends as night 1 begins, so a missed first night
  can no longer leave day 1 unmasked
- **Early role boards** (metadata `board_phases`, since 2026-12-31): while masks are on, `#board-overlay` covers the
  whole picture for the seconds the broadcast shows every player's role in mid-game (`_updateBoardCover`)
- **Covers are up before a jump's first picture** (`_coverSeekTarget` on "seeking"): the browser paints that picture
  before the next timeupdate, so the night overlay, the board cover and the masks used to come up one frame late, and
  faded in on top. They now go up as the seek starts and fade only on their way out
- **Edit persistence**: all edits (phase drags, add/remove phases, add/remove/resize
  masks, resets) POST to `/api/metadata` and are written into the video's
  metadata.json; auto-detected values are preserved in `original_night_phases` /
  `original_name_masks` on first save, and the Reset buttons restore those. Saves go one at a
  time (`saveMetadata` chains `_save`), each with the version the page loaded or the previous
  save returned; a 409 reloads the metadata (see /api/metadata)
- Fullscreen via Fullscreen API on wrapper element
- Sidebar with two tabs: video list + download management
- Download management: search YouTube, download+process, stop, delete
- **Several jobs at once** (since 2026-10-15): every search row has its own Download/Stop button and
  progress bars, and ↻ re-analyze can run on several library rows. The server keeps a job per video
  (one job per video at a time) and a FIFO queue with separate slot limits: `MAX_DOWNLOADS=3`
  (network-bound) and `MAX_ANALYSES=2` (each analysis keeps 5-8 cores busy and peaks at 2.8-3.4 GB;
  on this 10-core M4 two side by side give only ~20% more throughput than one after the other,
  see Performance above); override with env `WEREWOLF_MAX_DOWNLOADS` / `WEREWOLF_MAX_ANALYSES` before
  `scripts/start.sh`. Phases: download jobs go queued → downloading → waiting → processing → done,
  analyze jobs start at waiting; rows show "queued #n" while a job waits for a slot. The front end
  runs ONE poller (`pollJobs`, 2s) for all jobs and stops it when none is active; a library row
  with a running job gets `.busy` (spinning ↻, ↻ and × disabled); finishing a job refreshes the
  library and reloads the open video's metadata if it was re-analyzed. Elapsed times come from the
  server as durations (`phaseElapsedMs`), so LAN clients with a different clock show correct timers.
  Deleting a video with a running job is refused (409); stop it first.
- **Editing vite.config.js restarts the dev server** (Vite watches it): in-memory jobs are lost, and
  although the detached download/analysis processes keep running, nothing starts the analysis
  after an orphaned download finishes. Check `/api/job-status` AND `videos/*/*.part` before
  touching vite.config.js while someone may be using the app
- Library items have a ↻ **Re-analyze** button (`POST /api/analyze`): re-runs analyze.py on the
  downloaded video (e.g. after detection improvements) and reloads metadata if that video is open.
  Replaces manual edits (confirm dialog)
- **Library grouped by episode** (loadVideoList + parseTitle in main.js): one header per SxxEyy
  showing the broadcast date (YYMMDD in the title → 20YY-MM-DD) and game count, then one short row
  per game (第四局 · 机械狼通灵师) with the badge/↻/× controls; headers collapse on click, remembered
  per browser (werewolf.libgroup.<episode>). Each header also has an **×** (deleteEpisode) that
  removes every game of the episode after one confirmation listing them; games with a running job
  are kept and the dialog says so, and the button is disabled (updateGroupBusy) while any game of
  the episode is busy. removeVideo is the shared per-game delete used by both buttons. Rows keep data-id, and data-title holds the full title
  for the info bar. Titles without an SxxEyy code are listed ungrouped
- **Bookmarks and resume points** (main.js "Bookmarks and resume points", 2026-10-25): every game
  row has a star (faint outline, gold when bookmarked; clicking it never opens the game), episode
  headers show "★ n" (also when collapsed), a ☆/★ filter button in the library header shows only
  bookmarked games (remembered per browser, `werewolf.libfilter.starred`; empty filter shows a
  hint), and the info bar has the open game's star (keyboard B). Resume points are recorded only
  once the user engages -- plays, or seeks themselves -- (merely opening a game writes nothing):
  every 5s while playing, on pause/end, 800ms after a seek, when switching games, and on
  visibilitychange/pagehide via a keepalive fetch. A game with a point >= 30s that is not finished
  (finished = within 60s of the end or >= 97%) shows "▶ 25:13" and a thin progress line in its
  row, reopens there with "Resumed at … · Start over" in the info bar, and on load the app opens
  the most recently watched game in progress, else the first bookmarked game (marked to watch
  next), else the first game. Finished games show "✓ watched"
  and open from the start. State is server-side (`viewer_state.json` next to the video, written
  by POST /api/state) so it is shared by every device on the LAN; re-analysis does not touch it
  (it only rewrites metadata.json) and deleting a game removes it with the directory
- Info bar shows the open video's title (also set as the document title)
- **Visual polish pass (2026-10-15, reviewed with headless screenshots at 1600x1000 and 1366x768)**:
  the occasional editing actions (+ Night phase, + Mask, Reset masks/nights) live in an **✎ Edit
  popover** (`#edit-menu`, main.js) so the controls bar fits a laptop width (it used to cut off
  "Reset Nights" at 1366px); the phase indicator is a tinted status chip (gold day / indigo night,
  `.indicator.night`), not a button look-alike; both sidebars take the player column's height
  (`--stage-h` from a ResizeObserver in main.js) so the three columns end on one line and the
  lists scroll inside; library rows are a grid with the hidden-roles badge on its own line (the
  inline badge used to squeeze titles into four lines); the slide-out panels are centred in the
  area above the controls strip (`top: calc((100% - 56px) / 2)`) and capped so they never run
  under the controls; the night-jump tab is a labelled NIGHTS tab matching ROLES; the empty
  search column shows a hint
- Volume and user mute are remembered per browser (localStorage); the night auto-mute is never persisted
- Time display shows h:mm:ss above one hour
- Mute button (🔊/🔇) beside the volume slider. `userMuted` tracks a deliberate mute
  separately from the night auto-mute: dawn only unmutes if the user didn't mute, and
  unmuting during a night phase (masks on) takes effect at dawn rather than immediately
- Keyboard: Space=play, M=masks, F=fullscreen, arrows=±5s, N=next night start, Shift+N=previous,
  B=bookmark the open game, Escape=leave the fullscreen stand-in (below)

### Phones, tablets and touch (2026-10-28)
User request: "Now this project can only be viewed normally on desktop size and ratio screens/browsers, I
want you to make it mobile-compatible". Before, a 390px phone squeezed the player to zero width between
the two 260px sidebars and the page zoomed out to 571px. All of it lives at the end of style.css plus
player.js / main.js; the desktop at 1600x1000 is pixel-identical to before (1366: one row of the video's
bottom edge differs by < 24 levels).
- **Layouts by viewport width**: >= 1280px the three columns (below that the middle column would leave
  the player under 700px); 700-1279px a grid with the player across the top and library + search side
  by side below (`.sidebar-panel` height auto, the page scrolls; the video capped at
  `(100svh - 7rem) * aspect` so header + video fit one screen; a phone on its side, max-height 500px
  landscape, gets a compact header and `(100svh - 3.25rem)`); < 700px (PHONE_QUERY, main.js) one column:
  player, `#pane-tabs` (Library / Search, `data-pane` on #main-layout, the Search tab counts running
  jobs from pollJobs) and one list. Picking a game there jumps back to the player, instantly: loading the
  game changes the page height, and WebKit abandons a smooth scroll when that clamps the position
- **Upright phones** (`(max-width: 699px) and (orientation: portrait)`, DOCK_QUERY in player.js, the
  same query in style.css): the controls sit below the video, always shown (#night-overlay and
  #name-masks then size themselves to the video by aspect-ratio, not to the wrapper), and
  `_placePanels` moves #night-jump-buttons and #role-panel into `#player-dock` under the info bar
  (back onto the video in fullscreen and other layouts; the matchMedia change event re-places them).
  Docked By seat is a grid flowing 1-6 down the left column, 7-12 down the right (`.rp-by-seat`)
- **The controls bar follows the player's width** (container queries; #video-wrapper is `container:
  player / inline-size`): <= 760px tighter, the ✎ Edit menu opens leftwards, a hidden-roles game drops
  "(hidden roles)" from its mask button; 560-700px the time drops " / total" and the day/night chip its
  word (an hour-long game's controls still fit one line, ~550px); <= 560px two lines (flex-wrap, `order`,
  a zero-height `::after` line break); <= 360px the total goes too. `setParts` writes those labels as
  spans, so textContent (which the tests read) is unchanged. Range syntax (`560px < width <= 700px`)
  because widths are fractional: a phone on its side measured 600.9px, between "<= 600" and ">= 601"
- **Touch** keys on `(hover: none)` / `(pointer: coarse)`, not width: −10/+10 buttons, no volume
  slider (iOS ignores one), 34px+ targets, the progress bar with a 10px-padded hit area, a knob and
  `touch-action: none`, the search field at 16px (iOS zooms into smaller ones), the library's ↻/× shown
  at 0.6 opacity, the panels' invisible hover strips removed (their tabs grow). Panels open on hover only
  under `(hover: hover)`: a touch screen's emulated hover sticks
- **Pointer events** for every drag (mouse and finger alike): the progress seek (pointer captured by the
  bar), night handles (captured; the marker moves in place, since rebuilding the markers mid-drag removed
  the handle holding the capture; a press without movement no longer saves), mask resizing (grabbed by
  the hover zone, `touch-action: none` there while editing or a sideways drag pans; geometry relative to
  #name-masks, which also fixed resizing in fullscreen with letterboxing). The × on a night marker stops its pointerdown: the bar would capture the pointer and
  the click would go to the bar
- **Taps** (`_onPlayerPress`, capture phase, records pointerType and whether the controls were up): a
  touch tap on the video while overlaid controls are hidden only shows them; a panel opens on a tap whose
  target is the panel itself (its ::after tab) -- clicks bubbling up from its buttons must not reopen it
  (a jump button closes it); a press outside closes it (`_closePanelsOutside`), and one on the video
  that closed a panel does not also play/pause. Playing starts the hide timer (no mouse move follows a
  tap on play). On touch the hover-revealed × and handles on masks and markers are `display: none` (an
  invisible × at the top of a mask removed it on a tap); ✎ Edit > Show edit handles (touch-only item,
  `.editing` on the wrapper) shows them large, and the controls stay up while editing
- **Fullscreen** (`_isFullscreen`: the API, webkit-prefixed too, or the stand-in): iPhone Safari (and
  Playwright's WebKit) has no Fullscreen API for elements, only `video.webkitEnterFullscreen`, whose
  player shows the video unmasked; there, and when a request is refused, `.pseudo-fs` fixes the
  wrapper over the screen (html overflow hidden, touch-action none) and the masks are fitted to the
  letterboxed video as in real fullscreen. Android locks phones to landscape (try/catch). GOTCHA: a
  fixed element is placed against its nearest ancestor with a transform, a backdrop-filter or a filling
  transform animation, not the screen; #player-container had both (fadeIn with fill `both`), so the
  stand-in shrank to the card. Its animation fill is now `backwards`, and `html.pseudo-fs` removes its
  backdrop-filter
- #video-wrapper clips its content (the closed panels wait just outside its edges, which a wrapper
  narrower than the card no longer hid) with `overflow: clip`, not hidden: the Full masks overshoot the
  right edge by 2px, and a hidden overflow is a scroll container that a tap's scroll-into-view shifted
- The video has `playsinline` (without it an iPhone plays it in its own fullscreen player: no masks, no
  night overlay), `disablepictureinpicture`, `disableremoteplayback` and `x-webkit-airplay="deny"`
  (picture-in-picture and casting would show it unmasked); the wrapper has `-webkit-touch-callout: none`
- **H.264 only** (user report 2026-10-28, iPhone 14 + Chrome: "when i hit the play button nothing
  happens, the canvas still all black"; then 2026-10-29: "migrate everything in the project to H.264").
  The downloads were AV1 1080p60 + Opus, and every iOS browser is WebKit, which decodes AV1 only with
  an AV1 hardware decoder (A17 Pro: iPhone 15 Pro and later; M3 Macs) and takes no Opus in MP4 at all
  (Playwright's WebKit: canPlayType "" for `audio/mp4; codecs="opus"`). download.py now fetches
  YouTube's own H.264 + AAC version as video.mp4 (`format_spec`: formats 299 + 140, moov first via
  `-movflags +faststart`; a video without H.264 gets the best other codec and a warning): ~3.6 Mbit/s
  against AV1's 2.6-2.9, 1.71 GB per hour vs 1.35 over the 10 library games (1.27x overall, 1.19-1.45x
  per game). The timeline is the AV1's: on every game the same video duration and frame count, the same
  frames at the same times (fMxD6khxj2Q: mean difference ~1.7/255), so stored times, edits and resume
  points carry over. On the way (2026-10-28) the H.264 file was a second copy, video.h264.mp4, for
  browsers without AV1 (`--h264-copy`, a player fallback). The analysis on the copies matched the AV1
  results on all 10 library games (2026-10-29): nights and card viewings to the hundredth of a second
  (no R/G sample changed side of 2.5, max |diff| 0.49; the scan 1.5-1.6x faster, H.264 decodes
  cheaper), and the role OCR read the same labels in the same 8 frames: same seats, roles and
  factions, the hidden-roles game found as such, masks within 0.001 of the width, reveal bands within
  0.002 of the height. Only 2 of the 70 sidebar probes counted two labels more or fewer, which changed
  nothing (probes choose the scan window and the hidden-roles verdict). So the copies replaced the 10
  library games' AV1 files (16.8 GB freed), and the 28 other ground-truth games (9 S21 in videos/, 19
  S22/S23 in videos-dev/) were downloaded again as H.264 and replayed against the AV1 analysis of the
  same code (cached AV1 scans + results; scratch migrate_gt.py): all 28 the same frame count and
  duration; over 37.7 h of video (67,772 scan samples) one R/G sample changed side of 2.5, 30 frame
  diffs crossed CUT_THRESH and 4 motions CARD_COARSE, and 27 games came out with identical nights and
  card viewings. The 28th, 9Yij3uRUp1M, ends its unlit first night 1.25 s later (13:53.75 vs
  13:52.50): that end is the first sidebar sighting narrowed to ~2 s, and the probe at 13:52.5 caught
  the sidebar fading in, where OCR read 3 labels on the AV1 frame and 1 on the H.264 one (12 on both
  0.5 s later). Every ground truth still passes (GROUND_TRUTH, CARD_GROUND_TRUTH, FIRST_NIGHT_GT). The
  H.264 files take 1.23-2.13 GB per hour of video (1.65 overall; the S21 broadcasts the most), the
  scan 0.96-1.21 min per hour (3 threads), and every game on disk is H.264 + AAC since 2026-10-29.
  Local conversion was the alternative: VideoToolbox
  H.264/HEVC ran 3.75x real time (~16 min per hour of video, AV1 decoding the bottleneck). The player
  has no fallback any more: a video that can't play (`_onVideoError`, or a play() refused with
  NotSupportedError while the same source is still loaded) puts `#video-message` on the video itself
  (the status-line note went unnoticed): for a decode or unsupported-source error it says to delete
  video.mp4 and run download.py again, otherwise "The video failed to load (...)"
- **One format for every browser?** (user question 2026-10-29: H.264 only, or H.265?) YouTube serves
  no H.265: its 1080p60 formats are H.264 (299; 312 over HLS), VP9 (303; 617 over HLS) and AV1 (399),
  and their sizes move: in that day's listings of four games AV1 was 0.74-1.08x the H.264 (HYxFL5DLI8Y's
  AV1 had been re-encoded at 4.0 Mbit/s after our 2.75 Mbit/s download) and VP9 0.77-1.16x. H.265 means
  converting each game here; tested on one daytime minute (HYxFL5DLI8Y 25:00, the AV1 at 3.2 Mbit/s as
  reference): x265 medium CRF 24 gave 3.1 Mbit/s at SSIM 0.982 / PSNR 37.6 dB, as close to the AV1 as
  YouTube's own H.264 (4.4 Mbit/s, 0.981 / 37.4) but a second generation, at about real time on this
  Mac; hevc_videotoolbox ignored -b:v (~5 Mbit/s whatever the target), was visibly blurrier at 5 Mbit/s
  (0.951 / 33.4) and needed ~12 Mbit/s (-q:v 65) to match. Browsers mostly play H.265 (Safari and every
  iOS browser, Chrome/Edge 107+, Firefox 137+; on Windows/Linux only with a hardware decoder), but it
  saves nothing worth an hour of encoding per game. The user chose H.264 only (above)
- Home screen: manifest.webmanifest + the apple-mobile-web-app meta tags (standalone, no Safari bars);
  `viewport-fit=cover` with safe-area insets on #app and on the fullscreen controls and panel tabs. iOS
  ignores `background-attachment: fixed`, so on `(hover: none)` the backdrop image is drawn on the
  fixed `body::before` with a blur filter instead
- Verified with Playwright's Chromium (mobile emulation) and WebKit (`run.py mobile --webkit`; WebKit is
  in the Playwright cache since 2026-10-28); not on a real phone. GOTCHA: Playwright's `full_page`
  screenshots drop the mobile emulation (hover/pointer media flip to desktop): shoot the viewport

## Browser tests (tests/e2e)
- `processing/venv/bin/python3 tests/e2e/run.py [player|bookmarks|mobile|jobs] [--fresh] [--webkit]` (Playwright in
  processing/venv: `pip install -r tests/requirements.txt`; on Windows `processing\venv\Scripts\python.exe`, where
  the harness starts Vite with node directly and stops it with taskkill). Each suite gets a **fresh copy of the
  synthetic demo library** and its own Vite server on a free port (127.0.0.1, `WEREWOLF_DEMO=1`,
  `WEREWOLF_VIDEOS_DIR`), so tests click, edit, bookmark, re-analyse and delete freely and never touch
  videos/. The demo games are rendered and analysed by the real pipeline once and cached in
  tests/.cache/ (gitignored; `--fresh` or deleting it re-analyses after pipeline changes; a renderer
  newer than the rendered games re-renders them)
- `player`: regression walk of the core viewer (library grouping, masks and modes, per-seat frames,
  role panel by role/seat with pack-wolf reveal, the 看牌 marker / panel row / jump / no masks or
  overlay during it, night overlay/auto-mute/jumps, mute, edit + reset persistence, fullscreen mask
  fit, covers up from a jump's first picture on, the cover of an early role board, the play icon and
  progress bar after a game switch, hidden-roles behaviour incl. no nights; 62 checks). `bookmarks`: the /api/state contract
  (validation, 403/413, merge, 30 concurrent writers, corrupt file) and the UI (row/info-bar/B-key
  stars, header counts, filter + empty hint, resume save/restore/Start over, periodic and pause
  saves, switch and tab-close saves, watched games, another device, touch, survival of
  re-analysis, deletion and re-download). The bookmark suite runs a re-analysis and a re-download,
  so a full run takes several minutes. `mobile` (2026-10-28, 54 checks, ~60 s): an upright phone
  (layout order, no sideways scroll, inline-video attributes, controls below the video, overlays on the
  video only, 34px targets, taps, ±10 s, a finger dragging the progress bar, docked panels, seat grid,
  no invisible ×, Library/Search tabs, jump back to the player, a night handle and a mask edge dragged
  by touch, browser fullscreen), an iPhone without the Fullscreen API (the stand-in, its panels and
  taps), the phone turned sideways (one-line controls even for an hour-long game), a tablet, and a
  1366 laptop without any of it; then a video.mp4 that can't play (a fixture of zeros): the message
  on the video, naming the re-download, gone again when another game opens. Touch drags are CDP
  touch events on Chromium; `--webkit` (for this suite: the others expect Chromium's Fullscreen API)
  replays them as touch-type pointer events. The synthetic finger stops before it lifts: lifted at CDP speed
  the drag is a fling, and Chromium on Windows drops the next tap as the one stopping the fling (touch
  events arrive, no click; 0 of 3 taps clicked against 3 of 3). `jobs` (2026-11-02, 18 checks, ~30 s, added with
  Windows support because no suite covered Stop): a stop during a download and during an analysis ends every process
  naming the game, removes the partial game or keeps the video, a delete is refused during a job and works right
  after it, a game can be deleted while its video streams, a save waits out a reader holding the file open, and on
  Windows (5 more checks) a request for a file another program holds exclusively doesn't end the server
- **Run mutating UI tests here, not against the real server**: the earlier scratch walks used the
  real library and left `original_*` fields in metadata.json (which mark user corrections); the
  scratch scripts under /tmp were also purged by macOS after a few days, hence the move into the repo

## Demo mode (synthetic broadcasts, no real footage)
- `processing/demo/make_demo_video.py [OUT_DIR]` renders three made-up 12-player games with ffmpeg
  (H.264; the CJK font is STHeiti on macOS, Microsoft YaHei on Windows): player cards with invented names, role ribbons at the layout the analysis expects,
  red-tinted nights with the sidebar hidden, a wolves'-discussion close-up inside a night, and the
  天黑请闭眼 / 天亮请睁眼 banners. One game is a hidden-roles broadcast (未知 ribbons). Since 2026-10-26
  (user request: "a silhouette of a person in the middle, like what happen when people are talking
  in actual 大师赛") the middle is a broadcast's speaking shot, not a drawn table: the player with the
  floor at a desk with a seat name plate and a mic, drawn as a simple backlit person icon (`person_mask`:
  a round head floating over a rounded body, no neck, the same for everyone; a first, more detailed
  silhouette with hairstyles read as uncanny, user feedback), the next speaker every SPEECH = 6 s
  (same backdrop, so a change is a small frame difference, not a cut). Around each night (HOLD = 8 s
  either side) the camera stays on one player, who wears an eye mask under the red light, so the
  light changes on a still shot as the detector expects. The tour close-ups, the commentators and the
  wolves' close-up use the same icon. The tour puts its figures on LIGHT wall panels: the card
  detector measures the pans on 32x18 grey thumbnails, and a dark figure on the old dark panels made a
  pan step change the thumbnail by at most ~24.7 (< CARD_CUT 25): pans 5%, tour rejected; light panels
  give pans ~47%, moving ~46% (old design 37% / 42%). Check a renderer change with the e2e suites
  (`--fresh`), which assert the 看牌 tour. Game 1 (420 s) opens like a real broadcast: a still studio
  shot (0-50 s), the card-viewing tour of the 12 seats (50-90 s, 1.6 s holds + eased pans) and a cut
  to night 1 (90-160 s); night 2 is 280-330 s. Output: `processing/demo/library/<id>/video.mp4 +
  info.json` and `catalogue.json` (gitignored). The games have no sound track, so the sound evidence has nothing to do there
- `tests/e2e/readme_screenshots.py [NAME ...]` retakes the README screenshots (overview, night,
  mask-roles-mode, reveal-role, reveal-seat, hidden-roles, edit-menu, jobs) on throwaway demo
  servers at 1600x1000, device scale 2, saved 1400 wide, plus phone (390x844, saved 780 wide) and
  phone-sideways (844x390 in the fullscreen stand-in, saved 1200 wide); bookmarks.png (a library
  crop) is not covered
- Run the server with `WEREWOLF_DEMO=1` to make `/api/search` list the catalogue and downloads
  copy the rendered game in (`processing/demo/fake_download.py`, ~12s with progress); analysis
  then runs for real on the synthetic video. `WEREWOLF_VIDEOS_DIR=<dir>` points the server at
  another library so the demo never touches `videos/`. The README screenshots in
  `docs/screenshots/` were taken this way (a second server on `--port 5174`), so no tournament
  footage, titles or players appear in the repository

## API Endpoints (vite.config.js middleware)
- `GET /api/videos` - list videos with metadata.json (`hiddenRoles` flag for the library badge, plus the
  viewer state: `bookmarked`, `position`, `duration`, `watchedAt`; nulls when absent; a corrupt
  viewer_state.json reads as empty)
- `POST /api/state` - merge viewer state into `videos/<id>/viewer_state.json` (body: {videoId,
  bookmarked?: boolean, position?: seconds, duration?: seconds}; duration only with position; both
  0..48h; 400 on anything else or an empty update, 404 if the game has no video.mp4, 403
  cross-origin). The read-modify-write is synchronous (no interleaving) and written via tmp+rename.
  Returns the merged state
- `GET /api/downloaded` - list all video dirs with hasVideo/hasMetadata flags
- `POST /api/search` - search @JCDSS channel via yt-dlp (body: {query}); in demo mode, the rendered catalogue. Merges two
  sources, deduped by id, both filtered by all query keywords: (1) the 200 most recent
  uploads (cached 5 min) — covers broad queries, which YouTube's search tab caps at ~20;
  (2) the channel search tab `@JCDSS/search?query=…` — finds older episodes that have
  aged out of the recent window (the channel posts ~3 games/day, so 200 uploads ≈ 2 months;
  this is why S22E39/S22E41 returned "no results" in 2026-10 before source 2 was added)
- `POST /api/download` - queue a download+process job (body: {videoId}); 409 if that video already has a running job. Returns `{started, videoId, phase}`
- `POST /api/analyze` - queue a re-analysis of a downloaded video (body: {videoId}); 404 if no video.mp4, 409 if that video already has a running job
- `GET /api/job-status` - `{jobs: [...], active: n, limits: {downloads, analyses}}`; each job: `{videoId, kind: "download"|"analyze", phase: queued|downloading|waiting|processing|done, active, done, error, stopped, phaseElapsedMs, timings: {download, analysis} (ms), queuePosition}`. Finished jobs stay listed for 10 min
- `POST /api/stop` - stop one job (body: {videoId}); a stop while queued/downloading deletes the partial dir, a stop during analysis keeps the download
- `POST /api/delete` - delete video dir (body: {videoId}); 409 while a job runs for it
- `POST /api/metadata` - persist edited night_phases/name_masks to metadata.json (body: {videoId, version, night_phases, name_masks}); preserves originals in original_* fields. **Stale saves are refused (409, `stale: true`)**: metadata.json is served with `X-Metadata-Version` (first 16 hex of the content's SHA-1) and `Cache-Control: no-store`, the page sends that version back, and a save made against another version is refused; the page then reloads the current metadata and asks the user to redo the edit. Returns the new `version`. Added 2026-10-25 after a tab that had loaded S22E49 G1 before a production re-analysis saved a mask edit and wrote its stale nights back (the whole nights + masks copy is sent on every save). A missing version is still accepted (scripts, old pages)
- metadata.json also carries `role_map` (per-player role/number/name/y-band) from analysis, read by the role-reveal panel,
  and `card_phases` ([{start, end}], the card viewings; two after a re-deal) and `board_phases` (role boards shown in
  mid-game), which /api/metadata leaves alone
- `GET /<videoId>/*` - serve files from ../videos/

### Security (server is LAN-exposed: host 0.0.0.0, allowedHosts true)
- `videoId` validated against `/^[A-Za-z0-9_-]{6,20}$/` everywhere (blocks path traversal into rm/spawn/paths)
- Static file serving is confined to `videos/` via a resolved-path prefix check
- POST endpoints reject cross-origin requests (Origin header vs Host)
- Malformed URLs (bad percent-encoding) return 400 instead of crashing the middleware
- All `spawn()` calls have `error` handlers (missing binaries can't crash the server)
- Request bodies are capped at 1 MB (413); the server is LAN-exposed and bodies are buffered in memory

## Ground Truth (processing/benchmarks/ground_truth.py)
What the analysis should find in 75 broadcasts, read off their frames by eye: 9 of S21, 9 of S22, 21 of S23 and the first 36 of S24.
Card viewings, nights, early role boards, and for the open ones the role label of all 12 seats. The file's docstring explains
the fields; a comment above a game says what is special about it (re-deals, unlit nights, purple days, covered nights).
Times with a fraction are exact to 0.25 s, the others to 1 s. The S21-S23 games' nights were read again on 2026-12-31, on
strips of exact frames 0.25 s apart, because the detector disagreed with the marks of 2026-03 to 2026-10. Those were off by up
to 8 s (S21's still had the overlay's buffers in them), the detector by 0.25 s at most but for two ends of S23E24 G2, where
it is 1.75 s late.
- **Conventions**: a night runs from the red light coming on to it going off, a night after a card viewing from the end of
  that; an unlit one from the nightfall picture on the studio screen to the dawn picture. The detector's buffers come on top
- **`benchmark.py [ID ...] [--roles] [--sequential]`** runs the detector on the games it finds in videos/ and videos-dev/ and
  allows 3 s of difference at each boundary (`also` and `late` where a game has more than one right answer). It prints how
  many boundaries are within 0.5 s and 1 s too, so that a drift inside those 3 s shows
- **Results 2026-12-31** (the finished code, before S24E12 was up; 33 games on their real files, the 27 S24 ones deleted
  earlier fetched once more for it, and 41 on their cached scans, all of those on the real files earlier that day): all 74
  games right, with the roles and sides of the 67 that have them. Of 446 night boundaries 95.7 % lie within 0.5 s and 97.3 % within 1 s of the mark.
  Five are more than 3 s off, where `also` / `late` allow it: three nights without red light, which end at the next sign of
  a day (S22E48 G2's first +36 s, S24E08 G1's third +14 s, S23E28 G3's fifth, only heard, +6 s), and two whose light goes
  off and on again near one end (S21E02 G2's last, S24E03 G2's second)
- **On disk**: 9 S21 games and the user's S23E38/E39 ones in videos/, 19 S22/S23 games in videos-dev/. The S24 games were
  deleted after their tests (2-3.8 GB each, `download.py --output-dir videos-dev/ID` brings one back)
- **Adding a game**: contact sheets do it. A frame every 20 s over the whole game shows where the nights are, one every 2 s
  around each change gives the shot, nine exact frames 0.5 s apart the boundary; two late frames of the role columns give the
  roles (a 混血儿's ribbon shows its side; S22 recolours a 机械狼's over the game). Write the values down before running the
  detector, or its answer colours the reading: twice it was the first reading that was wrong, not the detector
  (S24E07 G1's last night by 50 s, S23E24 G2's last two nights, which had the nightfall picture's time)
- `original_*` fields in a metadata.json are the user's corrections: S22E47 G1, S22E48 G3 and S22E49 G1 have some
