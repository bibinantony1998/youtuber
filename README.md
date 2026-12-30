# Shorts Studio — Automated 9:16 Cartoon YouTube Shorts & Instagram Reels Pipeline

An automated, local-first pipeline and native macOS desktop app (**Shorts Studio**) that turns any custom topic—or a trending wildcard topic—into a fact-checked, voiced, captioned, 1080×1920 flat 2D cartoon **YouTube Short & Instagram Reel** in ~90 seconds.

- **Showcase & App View UI (GitHub Pages)**: [bibinantony1998.github.io/youtuber](https://bibinantony1998.github.io/youtuber/)
- **Latest macOS Installer (`.dmg`)**: [Download `ShortsCreator.dmg`](https://github.com/bibinantony1998/youtuber/releases/latest/download/ShortsCreator.dmg)

---

## Highlights

- **100% Free Local Media Stack**:
  - **Kokoro ONNX** (`voice.py`) for calm storytelling narration with automatic pace-fitting (`45–55s`).
  - **Local `faster-whisper`** (`captions.py`) for word-level highlighted phone captions.
  - **Original SVG/PNG Asset Kit** (`core/assets.py`) with **24 layered characters** (up to 3 moving per scene with walk-ins, jumps, nods, blinking & speaking pulse), **18 emotions**, **36 9:16 backgrounds**, **24 props**, and **12 motion actions**.
  - **Self-Generated Royalty-Free Music** (`core/music.py`) synthesized with NumPy.
  - **FFmpeg + Pillow Renderer** (`render.py`) producing Reels-compliant `1080×1920` H.264 Main + AAC `48kHz` stereo MP4s under `60s`.
- **Dual Publishing (YouTube Shorts + Instagram Reels)**:
  - **YouTube Shorts** (`upload.py`) via YouTube Data API v3 OAuth (independent from Instagram so one failure won't block the other).
  - **Instagram Reels** (`upload_instagram.py`) via Meta Instagram Graph API Resumable Upload (direct local MP4 upload, auto-detects host & User ID, `25`/day quota guard).
- **Fact-Checked Storytelling**:
  - Gathers `3+` reputable sources (`Wikipedia`, `Brave Search`, `Wikipedia references`, `OpenAlex`) into `research/<run_id>.json`.
  - Second-pass verification (`verify.py`) checks every number, date, quote, and claim against the cited sources (with 1 targeted revision pass, failing safely before rendering or uploading).
- **3 Ways to Trigger**:
  1. **Native macOS Desktop App (`ShortsCreator.dmg`)** — interactive **Create**, **Queue**, and **Settings & Updates** UI.
  2. **One-Word Terminal Launcher (`./short`)** — custom topic, queued topics (`topics.txt`), or wildcard trending fallback.
  3. **Optional Daily On-Boot Schedule (`./short schedule`)** — runs once per day on laptop login/wake (`launchd`, off by default).
- **Safety & Quota Guardrails**:
  - **Public / Private** upload selector with an optional first-`20`-uploads private guard (`channel.force_private_until_run`).
  - Advisory lock (`data/pipeline.lock`) prevents overlapping runs.
  - Skips tragedies, crime, politics/elections, medical claims, adult content, private individuals, and minors; tracks `data/history.json` so topics never repeat.
  - Enforces daily LLM, YouTube, and Instagram (`25`/day) quota budgets (`core/quota.py`).
  - Desktop copies are automatically saved using the generated Short's clean title (e.g., `How UPI Revolutionized Digital Payments.mp4`).

---

## Desktop App (`ShortsCreator.dmg`)

1. Download [`ShortsCreator.dmg`](https://github.com/bibinantony1998/youtuber/releases/latest/download/ShortsCreator.dmg) (or build locally with `./scripts/build_dmg.sh`) and drag **Shorts Creator** into **Applications**.
2. **Create Tab**:
   - **Custom Topic**: Topic input is required (validated before launch); click **Create Short**.
   - **Wildcard / Queue**: Pulls from `topics.txt` or shuffles non-repeating trending topics (skipping anything already recorded in `data/history.json`).
   - **Continuous Auto-Pilot Loop**: Toggle on in Wildcard mode to continuously create and upload Shorts; automatically pauses when LLM/YouTube quota runs out and restarts when quota resets.
   - Choose **Upload to YouTube** (`Public` / `Private`) and/or **Upload to Instagram Reels** independently.
   - Watch the **7-step live progress bar** (`Topic` → `Research` → `Script & Verify` → `Voice & Captions` → `Render MP4` → `YouTube Upload` → `Instagram Reel`) and click **Reveal in Finder**, **Play Video**, **Open on YouTube**, or **Open on Instagram**.
3. **Queue Tab**:
   - View, add, and remove queued topics stored in `topics.txt`.
4. **Settings & Updates Tab**:
   - Save `GEMINI_API_KEY`, optional `YOUTUBE_API_KEY`, pick `client_secret.json`, and click **Connect YouTube Account** / **Reconnect YouTube OAuth** (`upload.py --auth-only`).
   - Connect your own Creator/Business Instagram account (Meta Graph API token + optional `INSTAGRAM_USER_ID`, auto-detects host and User ID) via **Save & Connect Instagram** or disconnect with **Disconnect Instagram**.
   - Switch Kokoro voice, `publish_mode`, optional 20-run private guard, or project folder.
   - Click **Check for Updates** to pull newer `ShortsCreator.dmg` releases directly from GitHub Releases.

---

## Quick Terminal Commands (`./short`)

From the project root:

```bash
# Make a Short for a specific topic (saves "<Short Title>.mp4" to ~/Desktop)
./short "How UPI transformed digital payments in India"

# Queue topics for later runs
./short add "ISRO Chandrayaan-3 mission"
./short list

# Run the next queued topic (or auto-pick a trending wildcard if queue is empty)
./short

# Make & upload to YouTube (requires client_secret.json; first 20 uploads stay private if enabled)
./short upload "How container shipping reshaped global trade"

# Make & upload to Instagram Reels only
./short instagram "How quantum computers work"

# Make & upload to BOTH YouTube Shorts and Instagram Reels
./short both "How quantum computers work"

# Continuous Auto-Pilot Wildcard loop (pauses automatically on quota limits & restarts on reset)
./short loop

# Optional daily on-boot macOS scheduler (not enabled unless you run this)
./short schedule         # daily dry-run saved to ~/Desktop
./short schedule-upload  # daily upload to YouTube (requires client_secret.json)
./short unschedule

# Auth helpers
.venv/bin/python upload.py --auth-only
.venv/bin/python upload_instagram.py --auth-only
.venv/bin/python upload_instagram.py --disconnect
```

---

## Credentials Needed

Zero credentials are bundled in the app or repo — every user enters their own keys locally in `.env` or **Settings & Updates**:

1. **Google AI Studio Gemini API Key** *(Free Tier — required for topic framing, research distillation, scripting, verification, and metadata)*:
   - Create a key at [Google AI Studio](https://aistudio.google.com/apikey).
   - Add it in the app's **Settings & Updates** tab or paste `GEMINI_API_KEY=...` in `.env`.
2. **YouTube Data API v3 + OAuth (`client_secret.json`)** *(Optional — only needed when uploading to YouTube)*:
   - Enable **YouTube Data API v3** in [Google Cloud Console](https://console.cloud.google.com/).
   - Configure **OAuth consent screen** (External, add your account under Test users) and create **Credentials → OAuth client ID → Desktop app**.
   - Import the downloaded JSON via **Settings & Updates → Choose client_secret.json...** and click **Connect YouTube Account**.
   - *(Optional)* Set `YOUTUBE_API_KEY` in `.env` / Settings to include `mostPopular` YouTube trending videos in wildcard discovery.
3. **Instagram Graph API (Reels Upload)** *(Optional — only needed when publishing to Instagram Reels)*:
   - Create a Meta Graph API token with `instagram_basic` and `instagram_content_publish` for your Creator/Business account.
   - Paste it into **Settings & Updates → Instagram Reels Connection** (or `INSTAGRAM_ACCESS_TOKEN=...` in `.env`).
   - Leave `INSTAGRAM_USER_ID` blank to auto-detect. Host auto-detects from the token prefix (`EAA…` → `graph.facebook.com`, `IGAA…` → `graph.instagram.com`).
   - Uses Meta's **Resumable Upload** directly from the local MP4 (no S3 bucket or external file hosting required).

---

## Local Setup (From Source)

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
brew install ffmpeg cairo librsvg
cp .env.example .env

# Run test suite
.venv/bin/pytest -v

# Rebuild ShortsCreator.dmg locally (outputs dist/ShortsCreator.dmg + ~/Desktop/ShortsCreator.dmg)
./scripts/build_dmg.sh
```

---

## Pipeline Modules (All Standalone)

| File | Stage | Purpose |
| --- | --- | --- |
| `topic.py` | 1 | Picks topic (`--topic` override → `topics.txt` queue → Google Trends IN / Wikipedia Top / YouTube Trending) |
| `research.py` | 2 | Fetches 3+ reputable sources and saves cited facts to `research/<run_id>.json` |
| `script.py` | 3 | Generates 8–12 scene JSON script with hook, asset IDs, 2-line cards, and source citations |
| `verify.py` | 4 | Second-pass deterministic + LLM factual audit against `research/<run_id>.json` |
| `voice.py` | 5 | Kokoro ONNX per-scene TTS + merged `narration.wav` + `scene_timings.json` |
| `captions.py` | 6 | Local `faster-whisper` word-level timestamps & caption chunks (`captions.json`) |
| `render.py` | 7 | Composes layered 2D scenes, animations, highlighted captions, and music → `1080×1920` MP4 |
| `meta.py` | 8 | Builds `<70`-char `#Shorts` title, source-cited description with AI disclosure, and tags |
| `upload.py` | 9 | YouTube Data API v3 OAuth uploader (Public/Private switch, optional first-20 private guard, synthetic media disclosure) |
| `upload_instagram.py` | 10 | Meta Instagram Graph API Resumable Uploader for Reels (local MP4 upload, auto-detected host/User ID, `25`/day limit) |
| `run.py` | — | Orchestrates stages 1–10 with overlap lock, retries, independent uploads, `--dry-run`, `--topic`, `--privacy`, `--instagram`, `--auto-loop`, `--copy-to`, `--daily-once` |

---

## Automated GitHub Releases & GitHub Pages

- **Push to `main` → Auto Release `.dmg`** (`.github/workflows/release.yml`): runs `pytest -v`, builds `ShortsCreator.dmg` (`v1.1.<run_number>`) on `macos-15`, verifies it with `hdiutil verify`, and publishes a GitHub Release automatically.
- **Push to `main` → Auto Deploy Showcase** (`.github/workflows/pages.yml`): deploys `docs/` to GitHub Pages.
  - One-time GitHub repo setup: **Settings → Pages → Build and deployment → Source: GitHub Actions**.
- **PR Checks** (`.github/workflows/ci.yml`): runs `pytest -v` on pull requests to `main`.

---

## Changing Settings (`config.yaml`)

- **Publishing**: `channel.publish_mode` (`private` | `unlisted` | `public`) and `channel.force_private_until_run` (`0` = disabled, `20` = optional first-20 private guard).
- **Instagram Reels**: `instagram.graph_host` (`graph.facebook.com` | `graph.instagram.com`), `instagram.api_version` (`v21.0`), and `instagram.share_to_feed` (`true`).
- **Voice**: `voice.voice` (`am_michael`, `am_adam`, `af_heart`, `af_bella`, `bm_george`) and `voice.speed`.
- **LLM Provider**: `llm.provider` (`gemini`, `openai_compatible`, or `ollama`) and `llm.model` / `llm.fallback_models`.
- **Region & Quotas**: `topic.region_code` (`IN`), `quota.daily_youtube_units_limit`, `quota.daily_llm_requests_limit`, `quota.daily_instagram_uploads_limit` (`25`).
