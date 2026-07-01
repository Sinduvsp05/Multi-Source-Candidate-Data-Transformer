# Multi-Source Candidate Data Transformer

An end-to-end data pipeline built for the Eightfold Engineering Intern assignment. The transformer ingests candidate information from multiple sources (Structured ATS files + Unstructured GitHub profiles), performs Entity Resolution (matching profiles across sources), merges work histories and education histories, standardizes and normalizes formats (phone, date, country, skills), and projects the final output using a custom runtime configuration.

---

## 🛠️ Technology Stack & Architecture

- **Core**: Python 3 (standard libraries only for ingestion, base mapping, and serialization)
- **Web UI**: Flask, HTML5, Vanilla CSS, and JavaScript
- **Testing**: `unittest` for pipeline verification
- **Data Schemas**: JSON input and output payloads

### Pipeline Steps
```mermaid
graph TD
    A[Ingest Raw Source Data] --> B[Convert Unstructured to Structured]
    B --> C[Canonical Extraction & Normalization]
    C --> D[Entity Resolution & Match Check]
    D --> E[Record Merging & Confidence Scoring]
    E --> F[Runtime Configuration Projection]
    F --> G[JSON Schema Validation]
    G --> H[Emit Canonical/Projected JSON]
```

1. **Ingest**: Reads local JSON files or fetches remote payloads via HTTP/HTTPS (e.g. GitHub profile URLs).
2. **Convert & Extract**: Translates raw unstructured data from GitHub API responses (bio text, repository topics, primary languages) into structured JSON profiles, standardizing types and formats (E.164 phone formats, YYYY-MM dates, ISO country codes, canonicalized skills).
3. **Entity Resolution**: Matches candidate records across sources using primary keys (email, phone) or secondary keys (name similarity checks matching reversed order names like "Sindu Patlolla" and "PATLOLLA SINDU").
4. **Merging & Provenance**: Merges records into a single profile. Standardizes confidence ratings and populates detailed provenance fields logging the origin of every merged field value.
5. **Configurable Projection**: Reshapes the output based on a runtime config (field subsets, remappings, missing value behaviors).
6. **Schema Validation**: Validates the output against structural constraints before saving.

---

## 🚀 Execution Instructions

### Prerequisites
- Python 3.x and Flask installed.

### 1. Run the Interactive Web UI Dashboard
Exposes a visual dashboard built in alignment with Eightfold.ai's branding. It lets you paste ATS input JSONs, modify configurations at runtime, and view circular confidence scores, timelines, and provenance side-by-side:

```powershell
python app.py
```
*Open your browser and navigate to **`http://127.0.0.1:5000`**.*

### 2. Run the Full Automated Workflow via CLI
The pipeline automatically extracts the GitHub URL from your ATS JSON file, queries the GitHub API, caches the results to avoid rate limits, merges the profiles, and outputs the final projected schema:

#### Using Default Configuration (All fields + confidence & provenance metadata):
```powershell
python main.py --ats sample_data/ats_sample.json --config config/default_config.json --output outfolder/transformed_candidate.json
```

#### Using Custom Configuration (Remapped fields, flat skills list, metadata omitted):
```powershell
python main.py --ats sample_data/ats_sample.json --config config/custom_config.json --output outfolder/transformed_candidate.json
```

This generates:
- `github_sample_data/github_sample.json`: Structured conversion of the GitHub profile.
- `github_sample_data/github_raw_api_data.json`: Raw unstructured API responses.
- `outfolder/transformed_candidate.json`: Final merged and projected candidate output profile.

### 3. Run with Local Pre-Fetched Files
If you already have a local structured GitHub profile file, you can pass it to the `--github` argument directly to bypass URL fetching entirely:

```powershell
python main.py --ats sample_data/ats_sample.json --github github_sample_data/github_sample.json --config config/default_config.json --output outfolder/transformed_candidate.json
```

---

## 🧪 Running Unit Tests

Run the test suite to verify normalizations, entity resolution matching rules, conflicts, and config projection:

```powershell
python -m unittest tests/test_pipeline.py
```

---

## 💡 System Design Highlights for the Interview

- **Why Flask instead of Streamlit?**: 
  - *Brand Alignment*: Streamlit locks layouts into rigid, recognizable layouts that look identical. Flask enables 100% control over the HTML structure, typography, and styling variables, allowing us to align color palettes and layouts directly with Eightfold's branding.
  - *Production-Grade Architecture*: Streamlit serves pages via continuous state reruns which is inefficient. Flask uses a clean REST API structure to decouple the data processing layer from the presentation layer.
- **API Rate Limit Caching**: Public unauthenticated GitHub requests are rate-limited to 60 requests/hour. To handle this and guarantee robustness during grading/interview runs, a file-based caching mechanism is built in `github_sample_data/github_profiles.json`. Misses fetch live API data; hits serve from cache instantly.
- **Robust Entity Resolution**: Handled case-insensitive name matching, partial name overlaps, and reversed name parts (e.g. matching `Sindu Patlolla` with `PATLOLLA SINDU` using token sorting and Levenshtein similarity).
- **Extensible Configuration Layer**: Remapping handles complex path queries such as array indices (`emails[0]`) and object array projection (`skills[].name`) dynamically.
- **Scale Ready**: Designed with pure, fast Python structures ready to be wrapped in multi-processing workers or generator-based stream pipelines for massive dataset operations.
