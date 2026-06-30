# Multi-Source Candidate Data Transformer ETL Pipeline

A Python-based ETL pipeline that ingests candidate profiles from multiple structured and unstructured sources, normalizes fields, merges duplicate records, scores field-level and overall confidence, and projects candidates through a runtime-configurable schema.

---

## 1. Setup Instructions

The pipeline runs on Python 3.7+ and relies solely on the Python Standard Library (no third-party dependencies are required for core operations, keeping it highly portable and lightweight).

### Local Installation
1. Clone or copy the project files to your workspace directory:
   ```bash
   cd "c:\Users\dhara\eightfold egent"
   ```
2. (Optional) Create and activate a virtual environment:
   ```bash
   python -m venv venv
   # On Windows:
   .\venv\Scripts\activate
   # On Unix/macOS:
   source venv/bin/activate
   ```
3. To run the tests, install `pytest`:
   ```bash
   pip install pytest
   ```

### Optional External Parsers
For reading binary PDF and Microsoft Word resumes natively, the pipeline dynamically loads the following packages if they are available:
```bash
pip install pypdf python-docx
```
*If these packages are not installed, the pipeline will log a warning and fallback gracefully without crashing.*

---

## 2. Running the Pipeline

### Running the End-to-End ETL Pipeline
Use the `run.py` entrypoint wrapper to process candidate files.

#### Default Canonical Schema Run
```bash
python run.py --inputs sample_data/* --out output_canonical.json
```

#### Configuration-Projected Schema Run
```bash
python run.py --inputs sample_data/* --config sample_config.json --out output_projected.json
```

### Running the Test Suite
Ensure tests are functional using:
```bash
pytest -v
```

---

## 3. Merge / Conflict Resolution Policy

Candidate merging resolves duplicate entries across sources based on the following algorithm:

1. **Duplicate Candidate Grouping**:
   - Matches candidates across sources using `email` as a primary key.
   - Falls back to `normalized(full_name) + normalized(phone)` if no email overlap is present.
   - Operates in $O(N)$ time by building lookup indices (representing connections as a graph and traversing connected components), avoiding costly $O(N^2)$ pairwise scans.

2. **Factual Conflict Resolution**:
   - Resolves conflicts for scalar fields (e.g. `full_name`, `headline`, `years_experience`) using a predefined **Source Priority** scoring:
     `recruiter_csv (5) > ats_json (4) > linkedin_json (3) > github_url (2) > resume (1) > recruiter_notes (0)`
   - If priorities are tied, the **Most-Recent-Wins** policy takes precedence by comparing computed source recency dates derived from experience timelines.

3. **Timeline & List Aggregation**:
   - **Experience & Education**: Merges and deduplicates job history entries that represent the same employment (i.e. company names are similar and date intervals overlap) or study period, picking the highest-priority source for field values.
   - **Emails, Phones, Links & Skills**: Merges all lists, stripping duplicates, and lists all distinct items.

4. **Traceable Provenance**:
   - Every resolved value carries detailed origin metadata (`field`, `source`, `method`) describing exactly which source contributed the value and how it was extracted.

---

## 4. Confidence Scoring

Confidence scoring is deterministic and explainable (no opaque ML models).

### Field-Level Confidence
Calculated per-field as:
$$\text{Field Confidence} = \left( \frac{\text{Count of sources agreeing on resolved value}}{\text{Count of sources offering a value for this field}} \right) \times \text{Reliability Weight of Winning Source}$$

#### Source Reliability Weights
* `recruiter_csv`: `1.0` (structured)
* `ats_json`: `0.8` (semi-structured)
* `linkedin_json`, `github_url`, `resume`, `recruiter_notes`: `0.6` (unstructured)

*Note: For aggregate lists like `skills` or `experience`, individual item confidences are scored and averaged to represent the overall field confidence.*

### Overall Candidate Confidence
Computed as the **weighted average** of all populated field-level confidences, using the following **Schema Importance Weights**:
* `full_name`, `emails`: `2.0`
* `phones`, `skills`, `experience`: `1.5`
* `location`, `years_experience`, `education`: `1.0`
* `headline`: `0.5`

*Unpopulated fields (fields with no data in any source) are excluded from both the numerator and denominator so candidate profiles are not penalized for missing details.*

---

## 5. Edge Cases Handled

* **Missing / Malformed Files**: Pipeline catches all file access and parser errors. It logs a warning, skips the problematic file/field, and continues executing without crashing.
* **Empty Field Entries**: Converts blank or invalid formatting (like invalid dates) to `None` values and does not propagate garbage data.
* **Regex Phone Parsing**: Cleans character class brackets and avoids standard regex parsing exceptions on Windows/Linux platforms. Handles 7 to 10-digit formats (North American local format) and standardizes them to E.164.
* **Skill Normalization Punctuation**: Cleans trailing punctuation (periods, commas, semicolons) from raw extracted text skills before mapping them to canonical terms (e.g. `AWS.` -> `AWS`).
* **Source Recency Sentinel**: Resolves "Present" or active roles as a high recency score (`9999-12`) to ensure current roles are prioritized as the most-recent data.

---

## 6. Deliberately Descoped

* **Advanced Contact Parsing**: Full international phone country resolution (other than North American standard +1 assumptions) was descoped to keep regex normalization deterministic.
* **Deep Semantic Mapping for Companies/Schools**: Checking if "Microsoft Corp" is similar to "MSFT" relies on simple clean character substring matches; advanced TF-IDF or vector embeddings were excluded to ensure no external dependency footprint.
* **Authenticated GitHub API Requests**: Configured GitHub API fetching without token headers (which has a 60 requests/hr rate limit) but integrated a robust mock/cache fallback to ensure pipeline execution is always 100% successful offline.
