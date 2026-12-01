# 🧴 AI Skincare Ingredient Checker

**An AI-powered skincare analysis tool that helps users understand what's inside their skincare products.**

🔗 **Live Demo:** https://skin-appuct-checker-e3nrorkhifvwhkidg4kvxj.streamlit.app/

📂 **GitHub Repository:** [Add your GitHub repository link here]

## 🚀 Overview

AI Skincare Ingredient Checker analyzes skincare product ingredient labels using image recognition, ingredient normalization, rule-based checks, and Retrieval-Augmented Generation (RAG).

Users can upload a product label, paste an ingredient list, or enter a barcode. The system identifies ingredients, compares them against a personalized skin profile, and highlights potential concerns with a verifiable source for every flag.

It can identify:
- Declared ingredient allergies.
- Listed fragrance allergens.
- Actives that are commonly advised not to be layered.
- Potential ingredient conflicts across multiple products.

**Core design principle: The code decides what gets flagged; the LLM only explains the results.**

Every displayed flag must resolve to a valid source ID. Unsupported flags are automatically removed before the report is generated.

> ⚠️ This project provides general skincare information, not medical advice. Users should consult a qualified dermatologist or doctor regarding allergies, skin conditions, or pregnancy-related concerns. Patch testing is recommended when introducing new products.

## ✨ Key Features

- **Ingredient Recognition:** Extract ingredients from product label photos using vision models or Tesseract OCR.
- **Smart Ingredient Normalization:** Matches ingredient names using exact matching, aliases, and fuzzy matching.
- **Personalized Skin Profile:** Checks ingredients against user-declared allergies and skin preferences.
- **Rule-Based Detection:** Identifies fragrance allergens and commonly advised layering conflicts.
- **Source-Backed RAG:** Retrieves relevant knowledge and references for every displayed flag.
- **Product Comparison:** Compare two skincare products and identify potential cross-product layering conflicts.
- **Weekly Routine Planner:** Uses a backtracking constraint solver to generate routines while respecting configured constraints.
- **Ask a Question:** Query the curated skincare knowledge base using retrieved, sourced information.
- **Evaluation Framework:** Measures OCR accuracy, ingredient normalization, flag precision/recall, and source coverage.

## 🏗️ System Architecture

The project follows a hybrid AI + deterministic rule-engine architecture.

```text
Product Image / Text / Barcode
             |
             ▼
      Ingredient Extraction
      (Vision LLM / Tesseract)
             |
             ▼
       Text Splitting
             |
             ▼
    Ingredient Normalization
      Exact → Alias → Fuzzy
             |
             ▼
       Canonical Ingredient IDs
             |
       ┌─────┴─────┐
       ▼           ▼
  Rule Engine     RAG Pipeline
  Deterministic   Source Retrieval
  Flag Detection  Exact ID → Embeddings
  Source Check    Fallback
       |           |
       └─────┬─────┘
             ▼
       Validated Flags
             |
             ▼
      LLM Explanation
      (Template Fallback)
             |
             ▼
     Final Analysis Report
      Flags + Sources
       + Disclaimer
```

**Important engineering decision:** The LLM does not independently decide whether an ingredient is harmful or create new warnings. The deterministic rule engine controls flag generation, while the RAG pipeline retrieves supporting references. The LLM only translates validated findings into understandable explanations.

## 🛠️ Tech Stack

| Component | Technology |
|---|---|
| Programming Language | Python 3.11+ |
| User Interface | Streamlit |
| AI / LLM | Anthropic Claude |
| Image Understanding | Vision LLM |
| OCR | Tesseract |
| RAG | Custom Retrieval Pipeline |
| Embeddings | Hashing TF-IDF / Sentence Transformers |
| Data Storage | JSON-based Knowledge Base |
| Testing | Pytest |
| Deployment | Streamlit Community Cloud |
| Containerization | Docker |
| CI/CD | GitHub Actions |

## 📁 Project Structure

```text
skincare-checker/
│
├── app/
│   ├── splitter.py
│   ├── normalizer.py
│   ├── rules.py
│   ├── rag.py
│   ├── explain.py
│   ├── vision.py
│   ├── routine.py
│   ├── pipeline.py
│   └── cli.py
│
├── data/
│   ├── ingredients.json
│   ├── rules.json
│   ├── notes.json
│   └── sources.json
│
├── eval/
│   ├── evaluate.py
│   └── dataset.json
│
├── tests/
├── streamlit_app.py
├── Dockerfile
├── docker-compose.yml
├── render.yaml
├── requirements-dev.txt
└── .github/workflows/ci.yml
```

## ⚙️ Run Locally

**Requirements:** Python 3.11+ and optionally Tesseract OCR.

```bash
git clone YOUR_GITHUB_REPOSITORY_URL
cd skincare-checker

python -m venv .venv

# Windows
.venv\Scripts\activate

# Install dependencies
pip install -r requirements-dev.txt

# Configure environment
copy .env.example .env
```

Add your optional Anthropic API key to `.env`:

```env
ANTHROPIC_API_KEY=your_api_key
```

Run tests:

```bash
pytest -q
```

Run the application:

```bash
streamlit run streamlit_app.py
```

Open: http://localhost:8501

The application also supports a no-API-key mode with text input, OCR (when installed), barcode lookup, rule-based checks, routines, and sourced knowledge retrieval.

## 🐳 Docker Support

The application is containerized for consistent development and deployment.

```bash
docker build -t skincare-checker .

docker run --rm -p 8501:8501 --env-file .env skincare-checker
```

Alternatively:

```bash
docker compose up --build
```

The Docker image includes Tesseract OCR, runs as a non-root user, supports health checks, and respects the configurable PORT environment variable.

## 🧪 Evaluation & Testing

The project includes an evaluation harness to assess the reliability of ingredient extraction and analysis.

The evaluation framework measures:

- Ingredient extraction precision, recall, and F1.
- Character Error Rate (CER).
- Ingredient normalization accuracy.
- False ingredient matching rate.
- Flag precision, recall, and F1.
- Percentage of flags supported by valid sources.

The evaluation workflow supports three modes:

```bash
python -m eval.evaluate
python -m eval.evaluate --reader ocr
python -m eval.evaluate --reader vision
```

The included dataset contains four synthetic examples to demonstrate the evaluation format. Additional real-world product labels should be added before reporting meaningful performance metrics.

## 🔐 Reliability & Safety Considerations

Building a skincare recommendation tool requires more than simply sending ingredient names to an LLM.

This project incorporates several reliability mechanisms:

1. **Deterministic Decisions:** Rules, rather than the LLM, determine which ingredients trigger flags.
2. **Source Validation:** Every displayed flag must have a resolvable supporting source.
3. **Unknown Ingredient Handling:** Unrecognized ingredients are reported instead of being incorrectly classified.
4. **Graceful Fallback:** The application can operate without an external LLM API.
5. **API Protection:** Session-based limits help control AI API usage.
6. **Testing:** Automated tests validate normalization, rules, source integrity, and pipeline behavior.

## ⚠️ Current Limitations

- OCR accuracy can decrease with curved packaging, glare, and small text.
- Ingredients missing from the knowledge base cannot be reliably evaluated.
- Ingredient concentrations and actual product formulations are not inferred.
- A generic `Parfum` label does not reveal every fragrance component.
- Some skincare layering recommendations are debated and are presented cautiously.
- No detected flag does not guarantee that a product is safe for an individual.

## 🔮 Future Improvements

- Expand the ingredient database with verified scientific and regulatory references.
- Evaluate against 30+ real-world product labels.
- Improve multilingual ingredient recognition.
- Enhance ingredient matching and retrieval accuracy.
- Add more personalized skincare routine constraints.
- Improve product comparison and ingredient interaction coverage.
- Dockerize and expand deployment options.

## 🌐 Try the Application

**Live Demo:** https://skin-appuct-checker-e3nrorkhifvwhkidg4kvxj.streamlit.app/

Explore the application by uploading a skincare product label, entering an ingredient list, or comparing products.

---

*Built to explore the intersection of AI, RAG, computer vision, deterministic rule engines, and reliable user-facing applications.*
