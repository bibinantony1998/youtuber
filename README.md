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
  - First `20` uploads are forced `private` regardless of `channel.publish_mode`.
  - Advisory lock (`data/pipeline.lock`) prevents overlapping runs.
  - Skips tragedies, crime, politics/elections, medical claims, adult content, private individuals, and minors; tracks `data/history.json` so topics never repeat.
  - Enforces daily LLM & YouTube API quota budgets (`core/quota.py`).
  - Desktop copies are automatically saved using the generated Short's clean title (e.g., `How UPI Revolutionized Digital Payments.mp4`).

---

## Desktop App (`ShortsCreator.dmg`)

1. Download [`ShortsCreator.dmg`](https://github.com/bibinantony1998/youtuber/releases/latest/download/ShortsCreator.dmg) (or build locally with `./scripts/build_dmg.sh`) and drag **Shorts Creator** into **Applications**.
2. **Create Tab**:
   - **Custom Topic**: Topic input is required (validated before launch); click **Create Short**.
   - **Wildcard / Queue**: Pulls from `topics.txt` or shuffles non-repeating trending topics (skipping anything already recorded in `data/history.json`).
   - **Continuous Auto-Pilot Loop**: Toggle on in Wildcard mode to continuously create and upload Shorts; automatically pauses when LLM/YouTube quota runs out and restarts when quota resets.
   - Watch the **6-step live progress bar** (`Topic` → `Research` → `Script & Verify` → `Voice & Captions` → `Render MP4` → `YouTube Upload`) and click **Reveal in Finder**, **Play Video**, or **Open on YouTube**.
3. **Queue Tab**:
   - View, add, and remove queued topics stored in `topics.txt`.
4. **Settings & Updates Tab**:
   - Save `GEMINI_API_KEY`, optional `YOUTUBE_API_KEY`, pick `client_secret.json`, and click **Connect YouTube Account** (`upload.py --auth-only`).
   - Switch Kokoro voice, `publish_mode`, or project folder.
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
./short schedule
./short unschedule
```

---

## Credentials Needed

1. **Google AI Studio Gemini API Key** *(Free Tier — required for topic framing, research distillation, scripting, verification, and metadata)*:
   - Create a key at [Google AI Studio](https://aistudio.google.com/apikey).
   - Add it in the app's **Settings & Updates** tab or paste `GEMINI_API_KEY=...` in `.env`.
2. **YouTube Data API v3 + OAuth (`client_secret.json`)** *(Optional — only needed when uploading to YouTube)*:
   - Enable **YouTube Data API v3** in [Google Cloud Console](https://console.cloud.google.com/).
   - Configure **OAuth consent screen** (External, add your account under Test users) and create **Credentials → OAuth client ID → Desktop app**.
   - Import the downloaded JSON via **Settings & Updates → Choose client_secret.json...** and click **Connect YouTube Account**.
   - *(Optional)* Set `YOUTUBE_API_KEY` in `.env` / Settings to include `mostPopular` YouTube trending videos in wildcard discovery.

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
| `upload.py` | 9 | YouTube Data API v3 OAuth uploader (private for first 20 runs, synthetic media disclosure) |
| `run.py` | 10 | Orchestrates 1–9 with overlap lock, retries, `--dry-run`, `--topic`, `--copy-to`, `--daily-once` |

---

## Automated GitHub Releases & GitHub Pages

- **Push to `main` → Auto Release `.dmg`** (`.github/workflows/release.yml`): runs `pytest -v`, builds `ShortsCreator.dmg` (`v1.1.<run_number>`) on `macos-latest`, verifies it with `hdiutil verify`, and publishes a GitHub Release automatically.
- **Push to `main` → Auto Deploy Showcase** (`.github/workflows/pages.yml`): deploys `docs/` to GitHub Pages.
  - One-time GitHub repo setup: **Settings → Pages → Build and deployment → Source: GitHub Actions**.
- **PR Checks** (`.github/workflows/ci.yml`): runs `pytest -v` on pull requests to `main`.

---

## Changing Settings (`config.yaml`)

- **Publishing**: `channel.publish_mode` (`private` | `unlisted` | `public`) and `channel.force_private_until_run` (`20`).
- **Voice**: `voice.voice` (`am_michael`, `am_adam`, `af_heart`, `af_bella`, `bm_george`) and `voice.speed`.
- **LLM Provider**: `llm.provider` (`gemini`, `openai_compatible`, or `ollama`) and `llm.model` / `llm.fallback_models`.
- **Region & Quotas**: `topic.region_code` (`IN`), `quota.daily_youtube_units_limit`, `quota.daily_llm_requests_limit`.
