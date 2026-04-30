# NETTO Markendiscount Quality Check

KI-gestuetzte Qualitaetssicherung fuer NETTO-Markendiscount-Handzettel, Aktionsflyer und Angebots-PDFs.

Diese Anwendung basiert funktional auf der bisherigen PENNY-Lektoratsleistung-App und uebernimmt die zentralen Pruefmodule: Rechtschreibpruefung, Abgleich mit der Werbeliste, Plausibilitaetscheck, CI-Konformitaetspruefung und Rechtskonformitaet. Zusaetzlich enthaelt die NETTO-Version ein neues Modul fuer Wettbewerbsanalyse, das mehrere Handzettel gemeinsam auswertet und aehnliche Produkte ueber Dokumentgrenzen hinweg vergleicht.

Eine englische Version dieser Dokumentation liegt in [README-ENG.md](README-ENG.md).

## Funktionen

- **Rechtschreibpruefung**: prueft extrahierten PDF-Text auf Rechtschreib-, Grammatik- und Formulierungsfehler.
- **Abgleich Werbeliste**: extrahiert Produkte aus dem Flyer und vergleicht sie mit einer Excel-Werbeliste.
- **Plausibilitaetscheck**: analysiert gerenderte PDF-Seiten visuell und meldet auffaellige oder unplausible Inhalte.
- **CI-Konformitaet**: prueft visuelle Marken- und Layoutregeln, kombiniert KI-Analyse mit lokalen Font-Checks.
- **Rechtskonformitaet**: prueft Seiten visuell auf rechtliche bzw. regelbasierte Auffaelligkeiten.
- **Wettbewerbsanalyse**: nimmt zwei oder mehr Handzettel an, extrahiert Produkte pro Dokument und vergleicht aehnliche Produktgruppen nach Preis, Angebot, Menge, Grundpreis, Aktionslogik und weiteren relevanten Wettbewerbsaspekten.
- **PDF-Export**: erzeugt annotierte PDFs mit gespeicherten Findings und Markierungen.

## Wettbewerbsanalyse

Das Modul `wettbewerbanalyze` ist die wichtigste Erweiterung gegenueber der urspruenglichen PENNY-App. Es verarbeitet mehrere PDFs in einem gemeinsamen Upload, extrahiert Produkte seitenweise, gruppiert sie in vergleichbare Kategorien und erstellt anschliessend Kategorievergleiche zwischen den Handzetteln.

Typische Vergleichsaspekte:

- Produktname, Marke und Variante
- Packungsgroesse, Inhalt, Menge und Grundpreis
- Normalpreis, Angebotspreis und App- oder Club-Angebote
- Rabattlogik, Preisvorteile und Aktionshinweise
- Auffaellige Unterschiede zwischen aehnlichen Produkten

Aktueller Status: Das Modul ist noch in einer fruehen Ausbaustufe. Es ist fuer kleinere Testlaeufe gedacht und sollte aktuell mit maximal ca. **20 Seiten ueber alle hochgeladenen Handzettel hinweg** genutzt werden. Durch Anpassungen an Pipeline, Chunking, Queueing, Zwischenspeicherung und Vergleichsworkflow kann die Kapazitaet spaeter deutlich skaliert werden, perspektivisch auch auf **500+ Seiten**.

## Technischer Aufbau

Die App besteht aus einem FastAPI-Backend, einer statischen HTML/CSS/JavaScript-Oberflaeche, mehreren LangChain/OpenAI-Agenten und einer SQLite-Datenbank fuer Uploads, Runs, Seitenoutputs und Findings.

Standard-Architektur:

1. Nutzer laden ein oder mehrere PDFs im Browser hoch.
2. Das Frontend erstellt eine `upload_id` ueber das Backend.
3. Das Backend speichert Dateien in `db/storage` und Metadaten in SQLite.
4. Analyse-Endpunkte verarbeiten Seiten einzeln und streamen Fortschritt als NDJSON.
5. Ergebnisse werden pro Run und pro Seite persistiert.
6. Export-Endpunkte lesen die gespeicherten Findings und erzeugen annotierte PDFs.

## Tech Stack

- Python 3.12
- FastAPI und Uvicorn
- SQLite mit WAL-Modus
- PyMuPDF fuer PDF-Rendering, Text- und Font-Analyse
- LangChain und OpenAI
- Modellinitialisierung ueber `gpt-5-mini`
- Pandas, OpenPyXL und rank-bm25 fuer Werbelisten-Abgleich
- Statisches Frontend mit HTML, CSS und Vanilla JavaScript
- CDN-Abhaengigkeiten im Frontend, unter anderem `pdf.js` und `fuzzysort`

## Projektstruktur

Wichtige Dateien:

- `server.py`: FastAPI-App, Uploads, Analyse-Endpunkte, Streaming und Export.
- `db.py`: SQLite-Schema und Persistenzfunktionen.
- `agents.py`: KI-Agenten fuer Text-, Bild-, Vergleichs-, CI-, Rechts- und Wettbewerbsanalyse.
- `Prompts.py`: Promptdefinitionen fuer die Agenten.
- `models_and_keys.py`: OpenAI/LangChain-Modellinitialisierung.
- `ExportPDF.py`: Export annotierter PDFs.
- `Font_check.py`: lokale CI-Font-Pruefung mit PyMuPDF.
- `BM25_Excel_Search_Engine.py`: BM25-Suche fuer Excel-Werbelisten.
- `pipelines.py`: aeltere bzw. unterstuetzende Workflow-Helfer.
- `frontend/NETTO-App.html`: aktueller Frontend-Einstieg.
- `frontend/NETTO-App.css`: Styling der Oberflaeche.
- `frontend/NETTO-App.js`: Frontend-Logik fuer Upload, Analyse, Anzeige und Export.

Entwicklungs- und Hilfsdateien:

- `Test_Funtions.py`: manuelles Testskript, nicht Teil des normalen App-Runtimes.
- `tokencount.py`: Token- und Kostenschaetzung, nicht Teil des normalen App-Runtimes.
- `Trash/`: alte Experimente, historische Dateien und Testartefakte.

## Voraussetzungen

- Python `3.12.x`
- `pip`
- gueltiger `OPENAI_API_KEY`
- Internetzugang fuer OpenAI-Modellaufrufe und CDN-Dateien im Frontend

## Installation

### 1. Projekt oeffnen

```bash
cd "/Users/ihsnah/Desktop/NETTO APP"
```

### 2. Virtuelle Umgebung erstellen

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

### 3. Abhaengigkeiten installieren

```bash
pip install --upgrade pip
pip install -r requirements.txt
```

### 4. Environment konfigurieren

Im Projektordner eine `.env`-Datei anlegen:

```env
OPENAI_API_KEY=your_openai_api_key_here
```

Optionale Variablen:

```env
RUNS_DB_PATH=db/runs.sqlite3
RUNS_STORAGE_DIR=db/storage
FRONTEND_ORIGINS=http://localhost:5500,http://127.0.0.1:5500,http://localhost:5501,http://127.0.0.1:5501,null
CI_INCLUDE_THINKING=0
```

## Lokal starten

### Backend

```bash
uvicorn server:app --reload --port 8001
```

### Frontend

In einem zweiten Terminal aus dem Projektordner:

```bash
python3 -m http.server 5501
```

Dann im Browser oeffnen:

```text
http://localhost:5501/frontend/NETTO-App.html
```

Das Frontend spricht standardmaessig mit:

```text
http://localhost:8001
```

## Typische Nutzung

### Einzel-PDF pruefen

1. PDF im Frontend hochladen.
2. Optional Excel-Werbeliste hochladen.
3. Analysemodus auswaehlen, zum Beispiel Rechtschreibpruefung oder CI-Konformitaet.
4. Streaming-Ergebnisse pro Seite abwarten.
5. Findings im UI pruefen.
6. Annotiertes PDF exportieren.

### Wettbewerbsanalyse

1. Zwei oder mehr Handzettel-PDFs hochladen.
2. `Wettbewerbsanalyse` starten.
3. Produkte werden pro PDF und Seite extrahiert.
4. Kategorien werden dokumentuebergreifend gruppiert.
5. Vergleichbare Produkte werden hinsichtlich Preis, Menge, Angebot und relevanter Aktionsdetails verglichen.
6. Ergebnisse werden gespeichert und im UI dargestellt.

## API-Uebersicht

Wichtige Endpunkte:

- `POST /api/uploads/start`: Single-PDF-Upload starten.
- `POST /api/uploads/start_multi`: Multi-PDF-Upload fuer Wettbewerbsanalyse starten.
- `POST /api/pdfcheck`: Rechtschreibpruefung.
- `POST /api/plausicheck`: Plausibilitaetscheck.
- `POST /api/infocheck_pdf`: Abgleich mit Excel-Werbeliste.
- `POST /api/cicheck`: CI-Konformitaetspruefung.
- `POST /api/rechtskonformitaet`: Rechtskonformitaetspruefung.
- `POST /api/wettbewerbanalyze`: Wettbewerbsanalyse fuer mehrere PDFs.
- `GET /api/wettbewerb/{run_id}/categories`: Kategorien einer Wettbewerbsanalyse abrufen.
- `GET /api/wettbewerb/{run_id}/category_dump`: Debug-/Promptdaten fuer eine Kategorie abrufen.
- `POST /api/wettbewerb/{run_id}/compare`: Kategorien erneut oder gezielt vergleichen.
- `POST /api/export_pdf`: annotiertes PDF exportieren.
- `GET /api/uploads/{upload_id}/latest_runs`: letzte abgeschlossene Runs pro Upload abrufen.
- `GET /api/runs/{run_id}`: gespeicherten Run inklusive Seitenoutputs laden.

Viele Analyse-Endpunkte streamen `application/x-ndjson` mit Events wie `start`, `page_result`, `page_error`, `category_done` und `done`.

## Datenspeicherung

Standardpfade:

- Datenbank: `db/runs.sqlite3`
- Uploads: `db/storage`

Persistierte Hauptobjekte:

- `documents`: gespeicherte Dateien und Hashes
- `uploads`: logische Upload-Sessions
- `upload_items`: Zuordnung von Dokumenten zu Uploads
- `runs`: Analyse-Runs je Tool
- `run_outputs`: Run-Level-Ergebnisse
- `run_page_outputs`: Seiten-Level-Ergebnisse
- `issues`: normalisierte Findings mit Bounding Boxes
- `wettbewerb_products`: extrahierte Produkte aus Wettbewerbslaeufen
- `wettbewerb_category_matches`: gespeicherte Kategorievergleiche

## Hinweise und bekannte Grenzen

- Die Anwendung ist lokal/prototypisch aufgebaut und aktuell nicht als produktionsgehaerteter Server konzipiert.
- Die Wettbewerbsanalyse ist funktional vorhanden, aber noch nicht fuer sehr grosse Handzettel optimiert.
- Fuer die Wettbewerbsanalyse aktuell mit maximal ca. 20 Gesamtseiten arbeiten.
- Einzelne interne Prompt- oder Historienreferenzen koennen noch aus der PENNY-Ursprungsversion stammen und sollten bei weiterer NETTO-Schaerfung bereinigt werden.
- Der Export fuer klassische Pruefmodule ist implementiert; ein vollstaendiger Wettbewerbsanalyse-Bericht ist noch ausbaufaehig.
- Entwicklungs- und Testdateien wie `Test_Funtions.py` und `tokencount.py` gehoeren nicht zum normalen Runtime-Pfad.
