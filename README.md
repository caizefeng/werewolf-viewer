# Werewolf Viewer

A spoiler-free player for recorded 12-player werewolf (狼人杀) tournament broadcasts. It finds the card viewing, the night phases and the on-screen role labels by itself, blacks out the nights, covers the roles, and lets you reveal exactly as much as the player you want to watch as would know.

![The player with role masks on both sides, per-seat wire frames and the role panel](docs/screenshots/overview.png)

> Every screenshot in this README comes from the built-in **demo mode**, which renders made-up games with invented players. No tournament footage is included.

## Why

Tournament broadcasts show each player's role in a sidebar the whole time, and the night segments show who the wolves pick. Watching a recording as if you were at the table means hiding both, and then peeking at the one role you chose to play. That is what this viewer does, automatically, for a whole library of games.

## Features

### Nights go dark on their own

The analysis samples the video every two seconds and puts four things together: the red light the studio uses at night, the player sidebar that only shows by day, the 天黑请闭眼 / 天亮请睁眼 pictures on the studio screen, and the sound, since the commentators talk through the night while the players' microphones are closed. So a night stays one night while the cameras are elsewhere for minutes, and one the studio left unlit is found too. The nights become a black overlay with muted audio, red markers on the progress bar, and a **PHASES** panel on the left edge that jumps to the start or end of the card viewing or of any night. `N` and `Shift+N` skip between nights.

![Night overlay with the PHASES panel open: the 看牌 row in teal, then the nights; teal and red markers on the progress bar](docs/screenshots/night.png)

### The card viewing (看牌) is marked

Before the first night the broadcast tours the twelve seats while each player looks at their role card. Nothing on screen labels it, so the analysis recognises the tour by its camera work: forty-odd seconds of seat close-ups joined by fast pans, between the still commentators' shot and the table at nightfall. It works for open and hidden-roles broadcasts alike, and finds both deals when a game is restarted. Newer broadcasts show the card viewing as a split screen instead, four table cameras at once for twenty seconds to a minute and a half, and the analysis recognises that layout too. The card viewing shows as a teal segment on the progress bar and as the first row of the PHASES panel, so you can skip the pre-game and start right where the cards are dealt.

The card viewing also anchors the first night, which begins the moment it ends. The first night's overlay starts exactly there, and a first night the red light did not reveal is still found: a studio that never switched the red light on gets a night that lasts until its screen announces the dawn, or until the player sidebar returns.

### Roles are covered, seat by seat

OCR reads the vertical role labels in the sidebar. Each side gets an opaque mask that covers the role column and the director's running notes next to it, as wide as the longest note of the game, drawn with one thin gold **wire frame per seat** so you can still see the table layout. The masks appear once the card viewing or the first night ends (nothing to hide before that) and stay off during nights. Should the broadcast put the full role board up in the middle of a game, which has happened by mistake, the whole picture is covered for that moment.

Two coverages are available from the controls bar:

| `Mask: Full` (default) | `Mask: Roles` |
|---|---|
| Extends to the frame edge, hiding avatars and player names as well | Covers only the role column and the notes next to it |

![The player with Roles coverage, where only the role column is covered](docs/screenshots/mask-roles-mode.png)

### Reveal exactly what one player would know

Hover the **ROLES** tab on the right edge, or tap it on a touch screen. Everything starts blind.

- **By role** lists the roles in play with no seats shown. Clones are numbered (平民 1 … 4) in a random order fixed per game, so picking "平民 2" tells you nothing until you reveal it. Once revealed, the row says which seat that was.
- **By seat** lists seats 1 to 12. Click one to open its mask.
- **Wolves reveal what they know.** Picking a pack wolf (狼人, 狼王, 狼术师, 诡术师 …) opens every pack wolf's row at once, the way they meet on the first night. Lone wolves that never meet the pack (机械狼, 假面, 盗宝大师, 九尾) reveal only themselves, and the pack never shows them. Side and kind come from the role's name. A 混血儿 joins the side of the player it chose, so there the ribbon behind the label decides, compared with those of the roles whose side is known.
- `Blind` and `All` reset either way. Your choices persist per game in the browser.

![By role mode with the wolf team revealed: three rows open on the masks](docs/screenshots/reveal-role.png)

![By seat mode with two seats revealed](docs/screenshots/reveal-seat.png)

Each opening is cut strictly to that player's own label, with a guard so a neighbour's coloured ribbon tip never shows.

### Hidden-roles broadcasts are recognised

Some games are broadcast with roles shown as 未知 until the show reveals them. The analysis detects this from the sidebar, flags the game in the library, starts it with masks off, and explains in the role panel why there is nothing to reveal. Such a game gets no night phases either: the show keeps you blind itself, so there is nothing to black out, and the commentary over its nights stays audible.

![A hidden-roles game: badge in the library, masks off, explanation in the role panel](docs/screenshots/hidden-roles.png)

### Bookmarks and resume points

Star any game in the library to keep it at hand, whether you are about to watch it or are halfway through. Episode headers count their starred games, even when collapsed, and the ☆ button above the list narrows it to bookmarked games only. The open game has its own star in the info bar, and `B` toggles it.

The viewer also remembers where you stopped. A game you were watching shows its resume time and a thin progress line in the library, reopens at that point with a *Start over* option, and is the game the app opens when you come back; with nothing in progress, the app opens your first starred game. Games watched to the end are marked watched and start from the beginning. Bookmarks and resume points are stored by the server, so they follow you from the laptop to the phone.

<img src="docs/screenshots/bookmarks.png" alt="Library with two starred games, star counts on the episode headers, and the open game showing its resume time and progress line" width="320">

### A library that fills itself

Search the channel from the right-hand panel and press **Download**. Each row has its own Download/Stop button and progress bars, several jobs run at once, and the rest queue behind the slot limits (3 downloads, 2 analyses by default). The library groups games by episode; each row has **↻** to re-run the analysis and **×** to delete.

![Three jobs: two analysing, one queued behind the analysis slots](docs/screenshots/jobs.png)

### Everything is editable

Dragging a night boundary, resizing a mask from its inner edge, or using **✎ Edit** (add a night phase at the current time, add a mask, reset either) saves to the game's metadata immediately. The detected values are kept, so **Reset** always returns to them.

A tab that has been open for a while can't overwrite newer data. If the game changed after the page loaded it (re-analysed, or edited in another tab or on another device), the save is refused, and the page loads the current version and asks you to redo the edit.

![The Edit popover in the controls bar](docs/screenshots/edit-menu.png)

### Keyboard

| Key | Action |
|---|---|
| `Space` | Play / pause |
| `←` `→` | Seek 5 s |
| `M` | Toggle masks |
| `N` / `Shift+N` | Next / previous night |
| `F` | Fullscreen (masks follow the letterboxed video) |
| `B` | Bookmark the open game |

### Phones and tablets

The server listens on the whole local network, so a phone or tablet on the same Wi-Fi opens the viewer at the computer's address, port 5173. On a Windows PC, allow Node.js through the firewall when it asks.

- **Holding a phone upright.** The controls sit under the video, so nothing covers it. The PHASES and ROLES panels sit below the player as part of the page, and *By seat* lays the twelve seats out as the broadcast does: 1 to 6 on the left, 7 to 12 on the right. Library and Search share a tab bar, and the Search tab shows how many jobs are running.
- **Turned sideways, or on a tablet.** The panels slide out from the video's edges when you tap their tabs, and a tap anywhere else closes them. A tap on the video brings up the controls; once they show, a tap plays or pauses.
- **Touch controls.** Drag the progress bar with a finger, or skip with the −10 / +10 buttons. *✎ Edit → Show edit handles* brings out the handles and × buttons that a mouse finds by hovering, so night phases and masks can be edited by touch too.
- **Fullscreen keeps the masks.** An iPhone can make only a bare video fullscreen, in its own player, where neither the masks nor the night overlay can follow. So there the viewer fills the screen itself, and turning the phone sideways fills it with the video. Picture-in-picture and casting are switched off for the same reason: both would show the video unmasked. Added to the home screen, the viewer opens without Safari's toolbars.
- **One format for every browser.** Downloads are YouTube's H.264 version with AAC audio, which every browser plays, iPhones included. YouTube's AV1 version is about a fifth smaller, but an iPhone plays AV1 only from the iPhone 15 Pro on, and Safari can't play its Opus audio inside MP4 at all. Night, card-viewing and role detection give the same results on both. A game whose video still can't play says why on the video instead of staying black.

| Upright | Sideways, fullscreen |
|---|---|
| <img src="docs/screenshots/phone.png" width="300" alt="An upright phone: the video with the controls below it, the PHASES and ROLES panels docked under the player, the wolf pack revealed"> | <img src="docs/screenshots/phone-sideways.png" width="560" alt="A phone on its side in fullscreen, the ROLES panel tapped open over the video"> |

## How it works

**Scan** (`processing/analyze_night.py`). Three threads take a frame every 2 s and keep four things of it: how red its bottom corners are, how much a small thumbnail changes over the next quarter second, a 32x18 thumbnail, and the two role columns of the sidebar. The decoder leaves out the frames no other frame depends on, every second one in YouTube's H.264, which saves 40% of the work. Everything after that uses these samples, and opens the video again only for exact times and for OCR.

**What repeats** (`processing/broadcast.py`). The player sidebar, the studio screen's pictures and the final role board look the same, pixel for pixel, whenever a broadcast shows them. Each is learned from the video itself, confirmed by one OCR reading, and then recognised in every sample without OCR. A new season's colours and layout need no change, since none are stored.

**Card viewing** (`processing/analyze_cards.py`). The split screen of newer broadcasts is looked for first: a 2x2 grid whose seams lie on the frame's centre lines, found on the thumbnails and confirmed on full frames, with its two cuts refined to 0.25 s. Night shows use such grids too (the wolves), so a grid counts only before any night light and when the night follows it: its red light, or, in a hidden-roles broadcast that shows no red light, the commentators covering the night until the sidebar returns with the first day. Without a grid it looks for the seat tour: stretches where the camera keeps moving are re-scanned at 0.5 s, split into shots, and grown to the long still shot on each side; a stretch counts when it lasts 25-80 s and enough of it is pans or cuts. A later card viewing counts only as a re-deal, before the first day.

**Night detection** (`processing/analyze_night.py`). In the studio's night light the red of the bottom corners outweighs green and blue by 2.4 to 4 times, by day, purple light included, by 0.8 to 1.6. That gives bursts of red, since other cameras show half of a night. Two bursts belong to one night unless there is a day between them: the sidebar, the dawn or nightfall picture on the studio screen, or the light itself going off or coming on while the camera stayed on the table. A nightfall picture that no red light follows starts a night too, up to the dawn picture. Boundaries are refined to 0.25 s, and the first night starts exactly where the card viewing ends.

**Sound** (`processing/sound.py`). By day the players talk, at night only the commentators do, over music. A small linear classifier learns the difference from the nights and days found so far, in the same game, and then listens for a night that neither the light nor the pictures gave away. It only ever adds a night, never removes one, and only where the picture agrees: no sidebar, no card viewing, no role board, and nothing the broadcast shows in its breaks. Without ffmpeg or a sound track this step is left out.

**Role map** (`processing/analyze_names.py`). PaddleOCR (PP-OCRv6 medium) reads the role columns of four frames at a time, put side by side in one picture, in less than a third of the time the frames' whole edges would take. Known role names count, misreads are snapped to the nearest name, annotated labels such as 机械通灵 map to 机械狼, and a label the list does not know yet is kept as read when every frame agrees on it. The seat follows from the row's height, and every seat gets a reveal band from a 6-row layout, so seat reveal works even where a label was not recognised. How far the director's notes reach is measured too: they are what stays in place while the picture behind them changes. Only seat numbers identify players; names are never extracted.

**Checked by hand.** The card viewings, nights and roles of 74 broadcasts from four seasons were marked by eye on their frames (`processing/benchmarks/ground_truth.py`); of six hidden-roles ones only the first night. The analysis finds all of them and none that isn't there; `processing/benchmarks/benchmark.py` repeats the check on the games you have.

**Jobs** (`web/vite.config.js`). The dev server's middleware runs one job per game in a FIFO queue with separate download and analysis slots, and reports every job's phase, elapsed time and queue position. Downloads use yt-dlp; analysis runs night and role detection in parallel processes.

## Requirements

**Platform.** macOS 11 or later on Apple Silicon, 64-bit Windows on an x86 CPU with AVX, or 64-bit Linux on an x86 CPU with AVX. These are the systems PaddlePaddle, the OCR engine, has packages for. Intel Macs, ARM boards such as the Raspberry Pi, and x86 chips without AVX (some Celeron, Pentium and Atom models) can't run the analysis. Development is on macOS, Windows is tested natively on Windows 11 (no WSL needed), and Linux should work but hasn't been tested.

**Software.** Python 3.11 to 3.13 (PaddlePaddle has no packages for 3.14), Node.js 20+ with corepack, ffmpeg (for yt-dlp merges, the analysis of the sound and the demo renderer), and a JavaScript runtime for yt-dlp's challenge solver (`brew install deno`, or `winget install DenoLand.Deno` on Windows). Windows also needs the Visual C++ Redistributable, which PaddlePaddle's OCR acceleration library loads at startup.

**Hardware.**

| | Minimum | Recommended |
|---|---|---|
| CPU | Any of the above; fewer or slower cores just take longer | 8 cores or more: one analysis keeps 5 to 8 busy |
| Memory | 8 GB, with one analysis at a time (`WEREWOLF_MAX_ANALYSES=1`) | 16 GB: an analysis peaks at 2.8 to 3.4 GB, two at once near 5.5 GB |
| Disk | 1.5 GB for the Python environment, OCR models and web packages | Plus about 1.7 GB per hour of video: YouTube's 1080p60 H.264, 1.2 to 2.1 GB per hour |
| GPU | Not needed | |

Everything runs on the CPU by default. With the CUDA build of PaddlePaddle the OCR runs on an NVIDIA GPU, but video decoding stays on the CPU. Apple GPUs are not used. On Windows, tested with an RTX 4080 SUPER, this switches a venv to that build:

```powershell
processing\venv\Scripts\python -m pip uninstall -y paddlepaddle
processing\venv\Scripts\python -m pip install --no-deps paddlepaddle-gpu==3.2.2 -i https://www.paddlepaddle.org.cn/packages/stable/cu126/
```

### Processing time

Measured on a Mac mini with an Apple M4 (4 performance and 6 efficiency cores, 16 GB) under macOS 26, one game at a time. A game appears in the library once its download and analysis are both done.

| Game length | Video file | Analysis |
|---|---|---|
| 39 min | 1.0 GB | 0.7 min |
| 59 min | 1.6 GB | 0.9 min |
| 1 h 02 min | 1.8 GB | 1.1 min |
| 1 h 37 min | 3.4 GB | 1.7 min |
| 1 h 55 min | 3.8 GB | 1.9 min |
| 2 h 28 min | 4.5 GB | 2.3 min |

- **Where the time goes.** Decoding takes 0.7 to 0.9 minutes per hour of video. The scan samples a frame every 2 s and lets the decoder skip the frames no other frame needs, which saves 40% of the work. Meanwhile a separate process reads the role labels in about half a minute. What is left, OCR checks on a few dozen pictures, a closer look at the card viewing and a few seconds of listening to the commentators, adds 0.1 to 0.4 minutes.
- **Two at once**, the server's default: the 1 h 02 and 1 h 37 games finished side by side in 2.2 and 2.3 minutes, half a minute sooner than back to back, because one analysis already keeps most of the M4 busy. Together they peaked at 5.4 GB.
- **A slower CPU.** The analysis is CPU-bound, so its time scales with CPU speed. Restricted to its six efficiency cores (`taskpolicy -c background`), the same Mac took 3.5 minutes instead of 1.1 for the 1 h 02 game.
- **Downloads** depend on your connection and on YouTube. Here the H.264 downloads of 28 games ran at 4 to 37 MB/s, so a one-hour game (about 1.7 GB) took 1 to 7 minutes; at 50 Mbit/s it would take about 4.5. Now and then YouTube throttles a download to about 2 MB/s (some 12 minutes for that game); stopping it and downloading again gets a fresh connection.

On Windows 11, measured on a PC with an AMD Ryzen 7 7800X3D (8 cores, 16 threads, 32 GB), one game at a time. These figures, and the comparison with the Mac below, are from the version of November 2026, which decoded every frame and read more of them; the present one should be faster there too but hasn't been timed on Windows yet.

| Game length | Video file | Analysis | With an RTX 4080 SUPER |
|---|---|---|---|
| 39 min | 1.1 GB | 1.6 min | 1.0 min |
| 47 min | 1.3 GB | 1.9 min | 1.2 min |
| 51 min | 1.4 GB | 1.2 min | |
| 1 h 38 min | 2.6 GB | 2.6 min | 2.0 min |
| 2 h 28 min | 4.5 GB | 3.6 min | |

- **Where the time goes.** Decoding took 1.2 to 1.5 minutes per hour of video, about the same as on the M4 at the time. OCR is where this machine gains: a frame took 2 s (0.17 s on the GPU) against 7 to 8 s, because PaddlePaddle's Windows build has oneDNN and the Mac's doesn't. An analysis peaks at 2 to 3 GB. The 51-minute game is a hidden-roles broadcast, with few OCR checks.
- **The same results.** Eight games from three seasons, open and hidden roles, were analysed on Windows and on the Mac from the same video files. Both found the same nights and card viewings to the hundredth of a second, and the same roles and factions, with masks within 0.1% of the frame's width and reveal bands within 0.01% of its height. The GPU gave the same results on the three games it was run on.
- **Two at once** doesn't pay on this CPU: the 47-minute and 1 h 38 games took 4.7 and 4.8 minutes side by side against 4.5 back to back, peaking at 5.5 GB. Starting the server with `$env:WEREWOLF_MAX_ANALYSES = 1` runs them one after the other.

To time your own machine, run `python3 processing/benchmarks/benchmark_hardware.py VIDEO_ID ...` on games you have downloaded. It analyses them through a temporary library, so their metadata is left alone, and prints the same figures; `--together` runs them side by side.

## Setup

### macOS and Linux

```bash
git clone https://github.com/caizefeng/werewolf-viewer.git
cd werewolf-viewer

python3 -m venv processing/venv
source processing/venv/bin/activate
pip install -r processing/requirements.txt      # yt-dlp, PaddleOCR, OpenCV

corepack enable
cd web && pnpm install && cd ..

scripts/start.sh        # http://localhost:5173/ (LAN-reachable); scripts/stop.sh to stop
```

### Windows

Windows runs natively, with no WSL and no elevated terminal. In PowerShell:

```powershell
# Skip what you already have, then open a new terminal so PATH picks them up
winget install Git.Git Python.Python.3.11 Schniz.fnm Gyan.FFmpeg DenoLand.Deno Microsoft.VCRedist.2015+.x64

git clone https://github.com/caizefeng/werewolf-viewer.git
cd werewolf-viewer

py -3.11 -m venv processing\venv
processing\venv\Scripts\python -m pip install -r processing\requirements.txt

scripts\start.cmd       # http://localhost:5173/ (LAN-reachable); scripts\stop.cmd to stop
```

The first start sets up Node.js (fnm reads `web\.node-version`) and the web packages by itself, and creates the production worktree. If you would rather not use fnm, any Node.js 20 to 24 on `PATH` works, or a newer one with pnpm installed.

The scripts below are `scripts\start.cmd`, `stop.cmd`, `deploy.cmd` and `dev-library.cmd`, with the same arguments as their `.sh` counterparts. A `.cmd` file runs whatever the PowerShell execution policy is. These things differ from macOS:

- **Keep the clone's path short.** Windows limits a file path to 260 characters unless long paths are switched on, and the Python packages go deep, so `pip install` fails when the clone's own path is longer than about 90 characters. Either clone somewhere like `C:\src\werewolf-viewer` or, in an elevated PowerShell, run `Set-ItemProperty HKLM:\SYSTEM\CurrentControlSet\Control\FileSystem LongPathsEnabled 1`. Even with long paths on, Windows won't load a DLL from a path over 260 characters, so stay under about 150 characters regardless. Spaces and Chinese characters in the path are fine.
- **Firewall.** The first start makes Windows ask whether Node.js may accept connections. Allow it for the network your phone or tablet is on, or decline if only this PC will use the viewer.
- **Stopping the server ends its jobs.** `scripts\stop.cmd` also ends any running download or analysis; on macOS those carry on detached. Check `/api/job-status` first. A stopped download picks up from its partial file when you start it again.
- **Paddle 3.2.2 instead of 3.3.1.** `processing\requirements.txt` picks the version. Paddle's Windows builds have oneDNN, which makes OCR about 8 times faster, and 3.3 crashes in it on the text-detection model. The analysis gives the same results either way (see [Processing time](#processing-time)).
- **Removing the production worktree.** `.prod\processing\venv` and `models` are directory junctions into the main tree. `git worktree remove` follows junctions and would delete the real ones, so `deploy.cmd` locks the worktree against it. To remove it, take the junctions out first:

  ```powershell
  cmd /c rmdir .prod\processing\venv
  cmd /c rmdir .prod\processing\models
  Remove-Item -Recurse -Force .prod
  git worktree unlock .prod
  git worktree prune
  ```

### Instances

The server runs as two instances, so work in progress never reaches the one people are watching:

| | `scripts/start.sh prod` (default) | `scripts/start.sh dev` |
|---|---|---|
| URL | `:5173` | `:5174`, marked "dev" in the header |
| Code | `.prod/`, a git worktree pinned to a commit | this working tree, hot-reloading |
| Library | `videos/` | `videos-dev/` (`scripts/dev-library.sh ID...` hard-links games in) |

`scripts/deploy.sh [REF]` moves production to a commit (default `HEAD`). It refuses while a production download or analysis is running.

OCR models (about 130 MB) download into `processing/models/` on first use.

### Command line

The command line does the same work as the UI:

```bash
python3 processing/download.py --video-id="VIDEO_ID"     # quote IDs that start with a dash
python3 processing/analyze.py --video-id="VIDEO_ID"      # writes videos/VIDEO_ID/metadata.json
python3 processing/analyze.py --video-id="VIDEO_ID" --keep-edits   # re-analyse, keep edited nights / masks
python3 processing/update_role_maps.py [VIDEO_ID ...]    # re-scan roles only, keeps manual edits
```

On Windows the interpreter is `processing\venv\Scripts\python` instead of `python3`:

```powershell
processing\venv\Scripts\python processing\analyze.py --video-id=VIDEO_ID
```

### Environment variables

| Variable | Default | Meaning |
|---|---|---|
| `WEREWOLF_MAX_DOWNLOADS` | 3 | Concurrent downloads |
| `WEREWOLF_MAX_ANALYSES` | 2 | Concurrent analyses (each keeps 5 to 8 cores busy and peaks at 2.8 to 3.4 GB) |
| `WEREWOLF_VIDEOS_DIR` | `videos/` | Where games are stored |
| `WEREWOLF_DEMO` | unset | Serve the rendered demo games instead of YouTube |

On Windows, set them in PowerShell before starting the server, for example `$env:WEREWOLF_MAX_ANALYSES = 1`. The YouTube channel searched by default is set by `CHANNEL_URL` in `web/vite.config.js`.

### Demo mode

To try the viewer without downloading anything, render the synthetic games and run a server against a scratch library. The games look like a broadcast's speaking shot: the player who has the floor is a simple backlit person icon at a desk with a seat name plate, and the role sidebar runs down both sides.

```bash
source processing/venv/bin/activate
python3 processing/demo/make_demo_video.py          # three games into processing/demo/library/
cd web && WEREWOLF_DEMO=1 WEREWOLF_VIDEOS_DIR=/tmp/demo-library pnpm exec vite --port 5174
```

On Windows, in PowerShell (the demo games use the Microsoft YaHei font):

```powershell
processing\venv\Scripts\python processing\demo\make_demo_video.py
fnm env --shell powershell | Out-String | Invoke-Expression      # Node on PATH in this terminal
cd web
fnm use --install-if-missing
corepack pnpm install --frozen-lockfile
$env:WEREWOLF_DEMO = 1; $env:WEREWOLF_VIDEOS_DIR = "$env:TEMP\demo-library"
node node_modules\vite\bin\vite.js --port 5174
```

Search for `demo cup`, download the three games, and the real pipeline analyses them. The screenshots above are taken the same way, by a script:

```bash
python3 tests/e2e/readme_screenshots.py              # retake docs/screenshots/ on the demo games
python3 tests/e2e/readme_screenshots.py reveal-role  # just one
```

## Tests

Browser end-to-end tests drive the real UI with Playwright against a throwaway server on a copy of the demo library, so they never touch your own games:

```bash
pip install -r tests/requirements.txt && playwright install chromium   # once, in processing/venv
python3 tests/e2e/run.py              # player regression walk, bookmarks/resume, phones and tablets, jobs
python3 tests/e2e/run.py bookmarks    # one suite
python3 tests/e2e/run.py --fresh      # re-analyse the demo games first (after pipeline changes)
python3 tests/e2e/run.py mobile --webkit   # phones and tablets on WebKit, Safari's engine (playwright install webkit)
```

On Windows:

```powershell
processing\venv\Scripts\python -m pip install -r tests\requirements.txt
processing\venv\Scripts\playwright install chromium
scripts\start.cmd dev; scripts\stop.cmd dev                      # once, to install web\node_modules
processing\venv\Scripts\python tests\e2e\run.py
```

## Project structure

```
werewolf-viewer/
├── processing/
│   ├── analyze.py              # pipeline: night + role detection in parallel, writes metadata.json
│   ├── analyze_night.py        # the scan and the night phases (red light, sidebar, studio screen)
│   ├── analyze_cards.py        # card viewing (看牌): the split screen or the seat tour
│   ├── broadcast.py            # what repeats in a broadcast, recognised without OCR
│   ├── sound.py                # day or night by ear: the players or the commentators
│   ├── analyze_names.py        # role map and masks (PaddleOCR)
│   ├── update_role_maps.py     # re-scan roles only, preserving manual edits
│   ├── download.py             # yt-dlp download with client fallbacks
│   ├── platform_compat.py      # what differs on Windows: venv layout, UTF-8 output, file locks
│   ├── demo/                   # synthetic game renderer + demo download stand-in
│   └── benchmarks/             # ground truth and its check, hardware timing
├── web/
│   ├── vite.config.js          # dev server: API, job queue, file serving
│   └── src/                    # main.js (library, search, jobs), player.js (player, masks, reveal), style.css
├── scripts/                    # start / stop [prod|dev], deploy, dev-library: .sh, and .cmd + .ps1 for Windows
├── tests/e2e/                  # browser end-to-end tests (demo library, Playwright)
├── docs/screenshots/           # README images (demo games)
├── videos/                     # downloaded games + metadata (gitignored)
└── videos-dev/                 # the dev instance's library (gitignored)
```

## API

| Method | Endpoint | Description |
|---|---|---|
| GET | `/api/videos` | Analysed games, with `hiddenRoles` and each game's bookmark and resume point |
| GET | `/api/downloaded` | Every game directory with `hasVideo` / `hasMetadata` |
| POST | `/api/search` | Search the channel, body `{query}` |
| POST | `/api/download` | Queue download + analysis, body `{videoId}` |
| POST | `/api/analyze` | Queue a re-analysis of a downloaded game, body `{videoId}` |
| GET | `/api/job-status` | Every job: phase, elapsed time, timings, queue position |
| POST | `/api/stop` | Stop one job, body `{videoId}` |
| POST | `/api/delete` | Delete a game, body `{videoId}` (refused while its job runs) |
| POST | `/api/metadata` | Save edited night phases and masks, body `{videoId, version, night_phases, name_masks}`; `version` is the `X-Metadata-Version` header the page loaded metadata.json with, and a stale one gets 409 |
| POST | `/api/state` | Save a game's bookmark and resume point, body `{videoId, bookmarked?, position?, duration?}` |

## Tuning

Night detection constants live at the top of `processing/analyze_night.py`:

| Constant | Default | Meaning |
|---|---|---|
| `RED_THRESH` / `KEEP_THRESH` | 2.0 / 1.7 | Corner redness that starts a burst of night light / keeps it going |
| `MIN_BURST` | 6 s | A shorter burst counts only if the light was seen to change |
| `MIN_DAY` | 16 s | In a gap this long, a light seen to go off or come on separates two nights |
| `MAX_GAP` / `MAX_GAP_SCREENS` | 180 s / 300 s | Longest gap within a night, without / with the studio screen's pictures |
| `MIN_PHASE_DURATION` | 15 s | Shorter nights are dropped |
| `HEARD_MIN` | 40 s | Shortest night that only the sound tells of |
| `ENTRY_BUFFER` / `EXIT_BUFFER` | 2 s / 1 s | Overlay lead before red-on and lag after red-off |

Card-viewing thresholds (`CARD_*`: tour length, pan and motion shares, re-deal window; `GRID_*` for the split screen) are at the top of `processing/analyze_cards.py`. The mask's reach over the notes is `NOTE_EXTEND` and `MASK_LIMIT` in `processing/analyze_names.py`, where a new role goes into `ROLE_NAMES` and into `WOLF_ROLES` or `GOOD_ROLES`. Reveal band geometry is `BAND_PAD` and `BAND_GUARD` in `web/src/player.js`.

## License

Copyright (C) 2026 Zefeng Cai

Werewolf Viewer is free software: you can redistribute it and/or modify it under the terms of the [GNU Affero General Public License, version 3](LICENSE), as published by the Free Software Foundation. It is distributed in the hope that it will be useful, but WITHOUT ANY WARRANTY; without even the implied warranty of MERCHANTABILITY or FITNESS FOR A PARTICULAR PURPOSE. See the GNU Affero General Public License for more details.

In short: anyone may use, study, change and share it, but whoever shares a changed version, as a download or as a service that people use over a network, must make its complete source available under the same license. For other terms, for example to build it into a closed-source product, ask the author on [GitHub](https://github.com/caizefeng).

### Additional permission

A few libraries the project can run with are not under licenses the AGPL can be combined with (listed under Third-party software below). This permission lets anyone distribute the project together with them, for example in an installer or a container image:

> **Additional permission under GNU AGPL version 3 section 7**
>
> If you modify this Program, or any covered work, by linking or combining it with aistudio-sdk; the Intel Math Kernel Library, the Intel OpenMP runtime or Intel Integrated Performance Primitives, as included in the PaddlePaddle and OpenCV packages; the Microsoft Visual C++ runtime; or NVIDIA CUDA or cuDNN (or a modified version of any of these libraries), containing parts covered by the terms of their licenses, the licensors of this Program grant you additional permission to convey the resulting work.

### Third-party software

This repository contains only the project's own code, docs and images. What it runs on is installed separately (pip, pnpm, Homebrew or winget) and keeps its own license; if you bundle any of it with the project (an installer, a container image), those licenses apply to the bundle too. All of it is open source, and everything the project loads into its own processes is under a license the AGPL can be combined with (MIT, BSD, Apache 2.0, ISC, PSF, MPL 2.0, LGPL, GPL 2.0 or later), except the libraries named in the additional permission:

- `aistudio-sdk`, which PaddleX requires and imports: Baidu publishes it without a license ("All Rights Reserved" in its files).
- On Windows: Intel's MKL and OpenMP runtimes in the PaddlePaddle wheel and Intel IPP in the OpenCV wheels (free to redistribute, closed source), Microsoft's Visual C++ runtime, and NVIDIA's CUDA and cuDNN if you use a GPU.

The OCR models are Apache 2.0, the page's fonts (Cinzel, Manrope, Uncial Antiqua) are under the SIL Open Font License, and the background image was generated with Google Gemini.
