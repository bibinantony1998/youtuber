# Automated YouTube Shorts Pipeline

A standalone, locally orchestrated Python pipeline that finds a trending business/history/science topic, researches it from 3+ reputable sources, writes and fact-checks a 45–55 second scene-by-scene script, generates local Kokoro TTS narration, transcribes word-level timestamps with local Whisper, renders an original 9:16 (1080×1920) flat 2D cartoon Short with highlighted captions and synthesized background music, and uploads it to YouTube (private by default for the first 20 runs).

---

## What Credentials You Need to Provide

All visual assets, narration (Kokoro ONNX), word timestamps (faster-whisper), background music, and video rendering run **100% locally and free** on this machine. You only need:

1. **Google AI Studio Gemini API Key** *(Free Tier — needed for Stage 4+)*
   - Visit [Google AI Studio](https://aistudio.google.com/apikey) and click **Create API key**.
   - Put it in `.env` as `GEMINI_API_KEY=...`.
   - *(Optional)* You can also switch `llm.provider` in `config.yaml` to `ollama` (local) or `openai_compatible`.

2. **Google Cloud Project + YouTube Data API v3** *(Free quota — needed for Stage 6 upload, optional for Stage 4 YouTube trending)*
   - Create/select a project in [Google Cloud Console](https://console.cloud.google.com/).
   - Go to **APIs & Services → Library** and enable **YouTube Data API v3**.
   - *(Optional)* Create an **API Key** under **Credentials** and put it in `.env` as `YOUTUBE_API_KEY=...` (if omitted, `topic.py` still uses Google Trends RSS and Wikipedia Top Pageviews).

3. **YouTube OAuth 2.0 Client (`client_secret.json`)** *(Needed for Stage 6 upload)*
   - In Google Cloud Console → **APIs & Services → OAuth consent screen**: choose **External**, fill app name/email, and add your Google account under **Test users**.
   - Go to **Credentials → Create Credentials → OAuth client ID → Desktop app**.
   - Download the JSON file and save it in this project root as `client_secret.json`.
   - On the first upload run, a browser window opens once to authorize upload scope and saves `token.json` locally so future scheduled runs work unattended.

4. **Optional Notifications** *(Stage 7)*
   - By default, run results are logged to `logs/notifications.log`.
   - If you want Telegram alerts, create a bot via `@BotFather` and set `TELEGRAM_BOT_TOKEN` and `TELEGRAM_CHAT_ID` in `.env`, then set `notifications.method: "telegram"` in `config.yaml`.

---

## Setup Steps

```bash
# 1. Create and activate virtual environment (Python 3.11+)
python3 -m venv .venv
source .venv/bin/activate

# 2. Install Python dependencies
pip install -r requirements.txt

# 3. Ensure FFmpeg is installed (macOS Homebrew)
brew install ffmpeg cairo

# 4. Copy environment template and fill in secrets
cp .env.example .env
```

Local voice (`models/kokoro/`) and Whisper (`base.en`) weights are downloaded automatically on first use (no API key required).

---

## Project Layout

| Path | Purpose |
| --- | --- |
| `config.yaml` | All pipeline, LLM, voice, caption, video, quota, and safety settings |
| `.env` | Secret API keys and tokens (never committed) |
| `assets/` | Original layered SVG/PNG character kit, backgrounds, and props |
| `topic.py` | Stage 4: Picks a safe, non-repeated trending topic (`IN` region) |
| `research.py` | Stage 4: Gathers 3+ reputable sources into `research/<run_id>.json` |
| `script.py` | Stage 4: Generates 8–12 scene JSON script strictly from cited facts |
| `verify.py` | Stage 4: Second-pass factual verification against `research/<run_id>.json` |
| `voice.py` | Stage 3: Kokoro TTS per scene + merged narration WAV + scene timings |
| `captions.py` | Stage 3: Local `faster-whisper` word-level timestamps & caption chunks |
| `render.py` | Stage 2/3: Composes 1080×1920 scenes, animations, captions, music → MP4 |
| `meta.py` | Stage 5: Generates YouTube title (`<70` chars + `#Shorts`), description with sources & AI disclosure, tags |
| `upload.py` | Stage 6: Uploads via YouTube Data API v3 (forces `private` for first 20 runs) |
| `run.py` | Stage 5: End-to-end orchestrator with retries, lock file, logging, `--dry-run`, `--topic` |
| `core/` | Shared config, quota tracking, LLM client, asset kit builder, music synthesizer |

---

## Changing Settings (`config.yaml`)

- **Publishing mode**: Change `channel.publish_mode` (`private` | `unlisted` | `public`). Note: `channel.force_private_until_run: 20` keeps the first 20 runs `private` automatically for safety.
- **Region & language**: Change `channel.region_code` and `topic.region_code` (default `IN`).
- **Voice**: Change `voice.voice` (e.g., `am_michael`, `am_adam`, `af_heart`, `af_bella`, `bm_george`) and `voice.speed`.
- **LLM provider**: Change `llm.provider` (`gemini`, `openai_compatible`, or `ollama`) and `llm.model`.
- **Quotas**: Adjust `quota.daily_youtube_units_limit` and `quota.daily_llm_requests_limit`.

---

## Desktop App (`ShortsCreator.dmg`) & GitHub Releases

You can launch the native macOS desktop app **Shorts Studio** (`ShortsCreator.dmg` on your Desktop or in `dist/ShortsCreator.dmg`) without opening Terminal:

- **Create tab**: Choose **Custom Topic** or **Wildcard / Queue**, watch live pipeline step progress, and open/reveal finished MP4s (named after the Short's title).
- **Queue tab**: Add or remove queued topics in `topics.txt`.
- **Settings & Updates tab**:
  - Save `GEMINI_API_KEY`, optional `YOUTUBE_API_KEY`, pick `client_secret.json`, and click **Connect YouTube Account** for one-time OAuth sign-in.
  - Choose Kokoro voice, `publish_mode`, and check **GitHub Releases** (`Check for Updates` → `Download & Open DMG`).
- **Automatic GitHub Releases on push to `main`** (`.github/workflows/release.yml`):
  Every push to `main` automatically runs tests, builds `ShortsCreator.dmg` (`v1.1.<run_number>`), verifies it, and publishes a GitHub Release so **Check for Updates** in the app can download it with one click:
  ```bash
  git add .
  git commit -m "Update Shorts Studio"
  git push origin main
  ```
- **Rebuild `.dmg` locally**:
  ```bash
  ./scripts/build_dmg.sh
  ```

---

## Quick Terminal Commands (`./short`)

You can run the entire pipeline easily from Terminal using `./short`:

```bash
# Make a video from your topics.txt queue (or auto-pick a trending wildcard topic if empty) and save to ~/Desktop
./short

# Make a video for a specific topic right now and save to ~/Desktop
./short "How UPI transformed digital payments in India"

# Add a topic to your topics.txt queue for future runs / daily schedule
./short add "ISRO Chandrayaan-3 mission"

# See what topics are queued
./short list

# Enable / disable daily on-boot auto-generation to ~/Desktop (once per day)
./short schedule
./short unschedule
```

---

## Running Individual Modules & Full Pipeline

```bash
# Dry run with automatic trending topic (no YouTube upload)
.venv/bin/python run.py --dry-run

# Dry run with a specific topic
.venv/bin/python run.py --dry-run --topic "How UPI transformed digital payments in India"

# Full run including upload
.venv/bin/python run.py

# Render sample test video (Stage 2/3)
.venv/bin/python render.py --sample

# Run standalone modules
.venv/bin/python topic.py
.venv/bin/python research.py --topic "ISRO Chandrayaan-3" --run-id test_run
```
