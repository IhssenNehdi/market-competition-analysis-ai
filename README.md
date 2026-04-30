# NETTO Markendiscount Quality Check

AI-supported quality assurance for NETTO Markendiscount flyers, promotional leaflets, and offer PDFs.

This application carries over the core functionality of the previous PENNY Lektoratsleistung app: spelling review, advertising-list comparison, plausibility checks, CI/brand-conformity checks, and legal-conformity checks. The NETTO version additionally includes a new competition-analysis module that accepts multiple flyers, extracts products from each document, and compares similar products across those documents.

German documentation is available in [README.md](README.md).

## Features

- **Spelling review**: checks extracted PDF text for spelling, grammar, wording, and copy issues.
- **Advertising-list comparison**: extracts products from the flyer and compares them against an Excel advertising list.
- **Plausibility check**: visually analyzes rendered PDF pages and reports suspicious or implausible content.
- **CI conformity**: checks visual brand and layout rules using a combination of AI analysis and local font checks.
- **Legal conformity**: performs visual rule-based checks for legal or compliance-related issues.
- **Competition analysis**: accepts two or more flyers, extracts products per document, and compares similar product groups by price, offer, quantity, base price, promotion mechanics, and other relevant competition aspects.
- **PDF export**: generates annotated PDFs with stored findings and visual markers.

## Competition Analysis

The `wettbewerbanalyze` module is the main addition compared with the original PENNY app. It processes multiple PDFs within one upload session, extracts products page by page, groups them into comparable categories, and then creates category-level comparisons across the uploaded flyers.

Typical comparison aspects:

- product name, brand, and variant
- package size, content, quantity, and base price
- regular price, offer price, and app or club offers
- discount logic, savings claims, and promotion labels
- relevant differences between similar products

Current status: this module is still in an early stage. It is intended for smaller test runs and should currently be used with a maximum of about **20 pages across all uploaded flyers**. By improving the pipeline, chunking, queueing, caching, and comparison workflow, the capacity can later scale substantially, potentially to **500+ pages**.

## Technical Overview

The app consists of a FastAPI backend, a static HTML/CSS/JavaScript frontend, several LangChain/OpenAI agents, and a SQLite database for uploads, runs, page outputs, and findings.

Standard flow:

1. Users upload one or more PDFs in the browser.
2. The frontend creates an `upload_id` through the backend.
3. The backend stores files in `db/storage` and metadata in SQLite.
4. Analysis endpoints process pages one by one and stream progress as NDJSON.
5. Results are persisted per run and per page.
6. Export endpoints read stored findings and generate annotated PDFs.

## Tech Stack

- Python 3.12
- FastAPI and Uvicorn
- SQLite with WAL mode
- PyMuPDF for PDF rendering, text extraction, and font analysis
- LangChain and OpenAI
- model initialization via `gpt-5-mini`
- Pandas, OpenPyXL, and rank-bm25 for advertising-list matching
- static frontend with HTML, CSS, and vanilla JavaScript
- frontend CDN dependencies, including `pdf.js` and `fuzzysort`

## Project Structure

Important files:

- `server.py`: FastAPI app, uploads, analysis endpoints, streaming, and export.
- `db.py`: SQLite schema and persistence helpers.
- `agents.py`: AI agents for text, vision, comparison, CI, legal, and competition analysis.
- `Prompts.py`: prompt definitions for the agents.
- `models_and_keys.py`: OpenAI/LangChain model initialization.
- `ExportPDF.py`: annotated PDF export.
- `Font_check.py`: local CI font validation with PyMuPDF.
- `BM25_Excel_Search_Engine.py`: BM25 search for Excel advertising lists.
- `pipelines.py`: older or supporting workflow helpers.
- `frontend/NETTO-App.html`: current frontend entry point.
- `frontend/NETTO-App.css`: UI styling.
- `frontend/NETTO-App.js`: frontend logic for upload, analysis, display, and export.

Development and utility files:

- `Test_Funtions.py`: manual test script, not part of the normal app runtime.
- `tokencount.py`: token and cost-estimation helper, not part of the normal app runtime.
- `Trash/`: older experiments, historical files, and test artifacts.

## Requirements

- Python `3.12.x`
- `pip`
- valid `OPENAI_API_KEY`
- internet access for OpenAI model calls and frontend CDN files

## Installation

### 1. Open the project

```bash
cd "/Users/ihsnah/Desktop/NETTO APP"
```

### 2. Create a virtual environment

macOS / Linux:

```bash
python3 -m venv .venv
source .venv/bin/activate
```

Windows PowerShell:

```powershell
python -m venv .venv
.venv\Scripts\Activate.ps1
```

### 3. Install dependencies

```bash
pip install --upgrade pip
pip install -r requirements.txt
```

### 4. Configure environment

Create a `.env` file in the project root:

```env
OPENAI_API_KEY=your_openai_api_key_here
```

Optional variables:

```env
RUNS_DB_PATH=db/runs.sqlite3
RUNS_STORAGE_DIR=db/storage
FRONTEND_ORIGINS=http://localhost:5500,http://127.0.0.1:5500,http://localhost:5501,http://127.0.0.1:5501,null
CI_INCLUDE_THINKING=0
```

## Running Locally

### Backend

```bash
uvicorn server:app --reload --port 8001
```

### Frontend

In a second terminal from the project root:

```bash
python3 -m http.server 5501
```

Open in the browser:

```text
http://localhost:5501/frontend/NETTO-App.html
```

The frontend talks to this backend by default:

```text
http://localhost:8001
```

## Typical Usage

### Single-PDF checks

1. Upload a PDF in the frontend.
2. Optionally upload an Excel advertising list.
3. Select an analysis mode, such as spelling review or CI conformity.
4. Wait for streamed page-level results.
5. Review findings in the UI.
6. Export the annotated PDF.

### Competition analysis

1. Upload two or more flyer PDFs.
2. Start `Wettbewerbsanalyse`.
3. Products are extracted per PDF and page.
4. Categories are grouped across documents.
5. Comparable products are analyzed by price, quantity, offer, and relevant promotion details.
6. Results are stored and displayed in the UI.

## API Overview

Important endpoints:

- `POST /api/uploads/start`: start a single-PDF upload.
- `POST /api/uploads/start_multi`: start a multi-PDF upload for competition analysis.
- `POST /api/pdfcheck`: spelling review.
- `POST /api/plausicheck`: plausibility check.
- `POST /api/infocheck_pdf`: Excel advertising-list comparison.
- `POST /api/cicheck`: CI conformity check.
- `POST /api/rechtskonformitaet`: legal-conformity check.
- `POST /api/wettbewerbanalyze`: competition analysis for multiple PDFs.
- `GET /api/wettbewerb/{run_id}/categories`: fetch categories for a competition run.
- `GET /api/wettbewerb/{run_id}/category_dump`: fetch category debug/prompt data.
- `POST /api/wettbewerb/{run_id}/compare`: rerun or target category comparisons.
- `POST /api/export_pdf`: export an annotated PDF.
- `GET /api/uploads/{upload_id}/latest_runs`: fetch latest completed runs for an upload.
- `GET /api/runs/{run_id}`: load a stored run including page outputs.

Many analysis endpoints stream `application/x-ndjson` with events such as `start`, `page_result`, `page_error`, `category_done`, and `done`.

## Data Storage

Default paths:

- database: `db/runs.sqlite3`
- uploads: `db/storage`

Main persisted entities:

- `documents`: stored files and hashes
- `uploads`: logical upload sessions
- `upload_items`: links documents to uploads
- `runs`: analysis runs per tool
- `run_outputs`: run-level results
- `run_page_outputs`: page-level results
- `issues`: normalized findings with bounding boxes
- `wettbewerb_products`: extracted products from competition runs
- `wettbewerb_category_matches`: stored category comparisons

## Notes and Known Limits

- The application is local/prototype-oriented and is not currently hardened as a production server.
- Competition analysis exists functionally, but is not yet optimized for very large flyers.
- For competition analysis, currently stay around a maximum of 20 total pages.
- Some internal prompt or history references may still come from the PENNY origin version and should be cleaned up during further NETTO refinement.
- Export for classic check modules is implemented; a complete competition-analysis report is still expandable.
- Development and test files such as `Test_Funtions.py` and `tokencount.py` are not part of the normal runtime path.
