# 🧴 AI Skincare Ingredient Checker

Reads an ingredient label from a photo, checks it against your skin profile, and flags listed fragrance
allergens, actives commonly advised not to be layered, and your own declared allergies, **with a source for every flag**.

> **Not medical advice.** General information only. See a dermatologist or doctor about allergies, skin conditions or
> pregnancy, and patch test new products.

## How it works

```
photo ─▶ vision LLM or Tesseract ─▶ split ─▶ normalise (exact → alias → fuzzy) ─▶ canonical IDs
                                                                  │
                                    ┌─────────────────────────────┴───────────────┐
                                    ▼                                             ▼
                      rule engine (code decides flags)              RAG: notes for each flag
                      + source check (no source = dropped)          (exact ID lookup first, embeddings as fallback)
                                    └──────────────┬──────────────────────────────┘
                                                   ▼
                          LLM rewords flags in plain language (or template text if no API key)
                                                   ▼
                              report: flags + sources + disclaimer
```

Design rule: **the code decides what is flagged; the LLM only explains.** It cannot add a flag, and any flag without a
resolving source ID is removed before display.

Features: photo / paste / barcode input · profile-aware checks · side-by-side comparison with cross-product layering
conflicts · weekly routine planner (backtracking constraint solver) · "ask a question" over sourced notes · evaluation harness.

## Project layout

```
app/            splitter, normalizer, rules, rag, explain, vision, routine, pipeline, cli
data/           ingredients.json, rules.json, notes.json, sources.json   (the curated knowledge, edit these)
eval/           evaluation harness + dataset.json (add your 30 labels here)
tests/          58 pytest tests
streamlit_app.py  the UI
Dockerfile, docker-compose.yml, render.yaml, .github/workflows/ci.yml
```

## 1. Run it in your IDE (VS Code / PyCharm)

Requires Python 3.11+ and (optional) Tesseract for the OCR reader.

```bash
unzip skincare-checker.zip && cd skincare-checker      # or open the folder in your IDE
python -m venv .venv
source .venv/bin/activate                              # Windows: .venv\Scripts\activate
pip install -r requirements-dev.txt

# optional: Tesseract OCR  (macOS: brew install tesseract | Ubuntu: sudo apt install tesseract-ocr | Windows: UB Mannheim installer)
cp .env.example .env                                   # Windows: copy .env.example .env
# edit .env and set ANTHROPIC_API_KEY=... (optional; get one at console.anthropic.com)

pytest -q                                              # 58 tests should pass
python -m app.cli "Aqua, Retinol, Glycolic Acid, Parfum" --allergy linalool --no-llm
streamlit run streamlit_app.py                         # opens http://localhost:8501
```

* **VS Code:** `Ctrl+Shift+P` → *Python: Select Interpreter* → `.venv`. Testing sidebar → configure **pytest**.
  Debug Streamlit with a launch config: `"module": "streamlit", "args": ["run", "streamlit_app.py"]`.
* **PyCharm:** *Settings → Project → Python Interpreter → Add → Existing → `.venv`*. Run configuration: module `streamlit`, parameters `run streamlit_app.py`.

**Without an API key** typed/pasted text, OCR (if Tesseract is installed), barcode lookup, rules, routines and sourced
notes all work. The API key adds the vision-LLM photo reader and plain-language wording.

## 2. Run it in Docker

```bash
docker build -t skincare-checker .
docker run --rm -p 8501:8501 --env-file .env skincare-checker     # http://localhost:8501
# or
docker compose up --build
```

The image includes Tesseract, runs as a non-root user, has a health check, and honours `$PORT` (needed by most hosts).

## 3. Push to GitHub

```bash
git init
git add .
git commit -m "Initial commit: AI Skincare Ingredient Checker"
git branch -M main
# create an EMPTY repo named skincare-checker on github.com (no README/license), then:
git remote add origin https://github.com/YOUR-USERNAME/skincare-checker.git
git push -u origin main
```

Check `git status` first: `.env` must NOT be listed (it is in `.gitignore`). The included GitHub Action then runs the
tests and evaluation on every push and publishes the Docker image to `ghcr.io/YOUR-USERNAME/skincare-checker`
(repo *Settings → Actions → General → Workflow permissions → Read and write*).
Also edit `LICENSE` (your name) and `OBF_USER_AGENT` in `.env.example` (your repo URL).

## 4. Deploy (pick one)

**A. Render (Docker, free tier)** (easiest)
1. render.com → *New → Blueprint* → connect the GitHub repo (it reads `render.yaml`).
2. Add the secret `ANTHROPIC_API_KEY` in the dashboard (or leave blank to run without AI).
3. Deploy. You get `https://skincare-checker.onrender.com`. Free instances sleep when idle.

**B. Streamlit Community Cloud** (no Docker)
1. share.streamlit.io → *New app* → pick the repo, main file `streamlit_app.py`.
2. *Advanced settings → Secrets*: `ANTHROPIC_API_KEY = "sk-ant-..."`. `packages.txt` installs Tesseract.

**C. Hugging Face Spaces (Docker)**
1. New Space → SDK **Docker**. Add this header at the top of the Space's README:
   ```
   ---
   title: Skincare Ingredient Checker
   sdk: docker
   app_port: 7860
   ---
   ```
   and set `PORT=7860` under *Settings → Variables*. Add `ANTHROPIC_API_KEY` under *Secrets*, then push the repo to the Space.

**D. Any VPS / Fly.io / Cloud Run:** run the image from `ghcr.io`, set `ANTHROPIC_API_KEY`, expose `$PORT`.

**Protect your API key on a public site.** The app caps AI calls per session (`MAX_LLM_CALLS_PER_SESSION`), but a public
app with your key can still be abused. Set a monthly spend limit in the Anthropic console, or deploy without a key.

## 5. Evaluate on 30 real labels

1. Photograph 30 labels into `eval/images/` (include curved bottles, small print, multilingual labels).
2. Add one case per label to `eval/dataset.json`: `image`, `truth_text` (typed from the physical pack), `truth_ids`, `profile`, `expected_flags`.
   `python -m eval.evaluate --suggest` prints current matches so you only have to correct them.
   `python -m scripts.fetch_off_labels <barcodes>` drafts cases from Open Beauty Facts (verify against the pack: it is crowdsourced).
3. Run:
   ```bash
   python -m eval.evaluate                    # normalisation + flags from truth text
   python -m eval.evaluate --reader ocr       # Tesseract baseline on the photos
   python -m eval.evaluate --reader vision    # vision LLM on the photos
   ```
   Metrics: reading precision/recall/F1 and character error rate, normalisation accuracy (and false-match rate on
   ingredients not in the database), flag precision/recall/F1, and % of flags with a valid source (must be 100%).
   Write up the OCR-vs-vision comparison and the failure cases for your report.

The 4 cases shipped in `dataset.json` are **synthetic samples** that show the format; do not report their scores.

## 6. Before you publish this for other people: review the data

`data/` contains starter content, written in cautious wording ("commonly advised", "may irritate"):

* **Verify every source.** Source links point to landing pages (AAD, ACOG, FDA, CosIng, EUR-Lex). Open the relevant page,
  confirm it supports the note, and replace the URL with the exact page. `sources.json` marks which are `reviewed`.
* **Fragrance allergens:** the 26 original EU allergens are included. Regulation (EU) 2023/1545 extends the list to many more; add them to `ingredients.json` with category `eu_allergen`.
* **Add ingredients** by editing `data/ingredients.json` (`id`, `inci`, `aliases`, `categories`, `function`, `note`, `source`). Add a rule in `data/rules.json`. `pytest` runs `KnowledgeBase.validate()` to catch broken sources, duplicate aliases and unused categories.
* Some "don't layer" advice is contested (the niacinamide + vitamin C rule is shown as info for that reason).

## Known limitations

* Photo reading is the weakest link: curved packaging, glare and tiny print cause misses. The text box lets users correct the transcription before analysis; use it.
* Ingredients not in the database are listed as "not recognised" and are not checked.
* Order and concentration matter in reality but labels rarely give concentrations; the tool does not estimate them.
* A bare "Parfum" can hide allergens; the tool flags that but cannot know what is inside.
* Default embeddings are a lightweight hashing TF-IDF (no downloads). Set `EMBEDDER=sbert` and `pip install -r requirements-optional.txt` for sentence-transformers.
* Not a medical device. No flag means "nothing in this database matched", not "safe".

## Configuration (`.env`)

| Variable | Default | Purpose |
|---|---|---|
| `ANTHROPIC_API_KEY` | empty | Enables vision reader + AI wording |
| `ANTHROPIC_MODEL` | `claude-sonnet-5-5` | Model for vision/explanations |
| `FUZZY_THRESHOLD` | `87` | Fuzzy match cutoff (0-100) |
| `EMBEDDER` | `hashing` | `hashing` or `sbert` |
| `MAX_LLM_CALLS_PER_SESSION` | `20` | Per-visitor cap on AI calls |
| `DATA_DIR` | `./data` | Alternative knowledge folder |
