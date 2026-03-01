# Local Document Analyst

An on-premise automation pipeline that monitors a local folder, extracts text from documents (PDF/TXT),
sends content to a local Ollama model for structured processing (summary + classification + JSON extraction),
enriches results using a local API (Flask), and stores outputs in a local PostgreSQL database.

On-premise · Docker · n8n · Ollama · Flask microservice · PostgreSQL

## 1. Project Summary

A fully local automation pipeline that processes documents using n8n and a local Ollama LLM.
The system watches a local "drop folder", extracts text from incoming documents, sends it to Ollama for
summary + classification + structured JSON extraction, enriches the data via a local Metadata API,
and stores results in a local database. The pipeline also produces a final JSON output file.

## 2. Core Objectives

| Feature | Implementation |
|---|---|
| Automation with n8n | End-to-end n8n workflow: trigger → extract → LLM → API enrich → DB insert |
| Fully local AI model (Ollama) | HTTP call to `http://ollama:11434/api/generate` inside isolated Docker network |
| Local microservice (Flask) | `metadata-api` container exposes `/enrich` for category/keywords/sensitivity mapping |
| Structured extraction + summarization | Prompt enforces JSON-only output: summary, category, key_topics, risk_level |
| Local DB storage | PostgreSQL container stores records in `documents` table |
| Human-readable output | Results visible in DB; output JSON files written to `output_docs/` |

## 3. System Architecture

Components:

- **n8n** (Docker): workflow orchestration
- **Ollama** (Docker): local LLM inference (Llama 3.1)
- **Metadata API** (Docker): Flask service for enrichment
- **PostgreSQL** (Docker): local DB storage
- **Filesystem**: `incoming_docs/` and `output_docs/` mapped into n8n

High-level Diagram:

```
User drops file → incoming_docs/
        │
        ▼
   n8n Local File Trigger
        │
        ▼
 Read File + Extract Text (TXT / PDF)
        │
        ▼
   Ollama (Message a model) → JSON analysis
        │
        ▼
 Metadata API (/enrich)
        │
        ▼
  ┌─────┴─────┐
  │            │
  ▼            ▼
PostgreSQL   JSON output file
(Insert)     (output_docs/)
```

All containers run in an isolated Docker bridge network: `document-analyst-network`.

## 4. Functional Flow (End-to-End)

1. User drops a document into `incoming_docs/`.
2. n8n detects the new file (Local File Trigger).
3. n8n reads the file and extracts text (PDF/TXT).
4. n8n sends extracted text to Ollama for summary, classification, and structured JSON extraction.
5. n8n calls the local Metadata API to map categories, keywords, and sensitivity level.
6. n8n stores results in PostgreSQL and writes a JSON output file to `output_docs/`.

## 5. Repository & Folder Structure

```
local-document-analyst/
├─ docker-compose.yml
├─ .env
├─ incoming_docs/        # drop folder (trigger)
├─ output_docs/          # output artifacts
├─ data/                 # optional local files
└─ api/
   ├─ Dockerfile
   ├─ requirements.txt
   └─ app.py
```

## 6. Docker Setup

All services run in an isolated bridge network: `document-analyst-network`.

Environment (`.env`):

```
BASE_PATH=/path/to/local-document-analyst
DB_USER=doc_user
DB_PASSWORD=supersecurepassword
```

> Run Docker Compose from the project folder (CLI) to keep build contexts correct.

## 7. How to Run

Prerequisites:

- Docker Desktop running
- Docker Compose v2 (`docker compose`)
- (Optional) `psql` installed for DB verification

Build and start:

```bash
cd /path/to/local-document-analyst
docker compose down
docker compose up -d --build
docker ps
```

Install LLM model (first time only):

```bash
docker exec -it ollama ollama pull llama3.1
docker exec -it ollama ollama list
```

Open n8n UI: http://localhost:5678

Verify services (optional):

```bash
curl http://localhost:11434
curl http://localhost:5000/health
```

PostgreSQL access:
- From host: `localhost:5432`
- From containers (n8n): `postgres:5432`

## 8. n8n Workflow Nodes

Pipeline (in order):

- **Local File Trigger** → watches `/files/incoming_docs`
- **Read/Write Files from Disk** → reads the triggered file
- **Switch** (mode: Rules) → routes by `fileExtension` (txt / pdf)
- **Extract TXT** or **Extract PDF** → extracts text from the file
- **Set Prompt** → prepares the prompt with extracted text
- **Message a model** → sends the prompt to Ollama for analysis
- **Parse Response** → parses the model output into structured fields
- **HTTP Request** → POST to `metadata-api:5000/enrich`
- **Insert to DB** (executeQuery) → inserts enriched record into PostgreSQL
- **Convert to File** → **Read/Write Files from Disk** (Write) → writes output JSON to `output_docs/`

> In n8n v2+, the Local File Trigger may be disabled by default. Enable it via environment: `NODES_EXCLUDE=[]` and restrict file access: `N8N_RESTRICT_FILE_ACCESS_TO=/files`.

## 9. Ollama Integration & Prompt

The workflow uses n8n's "Message a model" node to send the prompt to Ollama. The Set Prompt node prepares the message with the extracted document text, and the Parse Response node extracts the structured fields from the model's output.

Required Output Structure (JSON-only):

```json
{
  "summary": "short summary",
  "category": "document category",
  "key_topics": ["topic1", "topic2"],
  "risk_level": "low | medium | high"
}
```

Prompt Template:

```
You are an AI document analyst.

Analyze the following document and return ONLY valid JSON in this exact structure:

{
  "summary": "short summary",
  "category": "document category",
  "key_topics": ["topic1", "topic2"],
  "risk_level": "low | medium | high"
}

Document:

{{DOCUMENT_TEXT_HERE}}
```

## 10. Local Metadata API

Purpose: Enrich LLM output with additional mappings (category/keywords/sensitivity) via a local Flask microservice.

Endpoints:

```
GET  /health   → {"status":"ok"}
POST /enrich   → returns enriched JSON
```

Example `/enrich` input:

```json
{
  "summary": "...",
  "category": "...",
  "key_topics": ["..."],
  "risk_level": "medium"
}
```

Example `/enrich` output:

```json
{
  "summary": "...",
  "category": "...",
  "key_topics": ["..."],
  "risk_level": "medium",
  "sensitivity": "low|medium|high",
  "processed_by": "metadata-api"
}
```

## 11. Database Storage (PostgreSQL)

Connection details:

- From n8n: host `postgres`, port `5432`
- From host (optional): host `localhost`, port `5432`

Table schema:

```sql
CREATE TABLE IF NOT EXISTS documents (
  id SERIAL PRIMARY KEY,
  summary TEXT,
  category TEXT,
  risk_level TEXT,
  sensitivity TEXT,
  key_topics TEXT,
  processed_by TEXT,
  created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);
```

`key_topics` is stored as a comma-separated string.

## 12. Validation & Testing

Quick tests:

- Drop a TXT file → verify record inserted into DB
- Drop a PDF file → verify record inserted into DB

Verify DB inserts:

```bash
psql -h localhost -U doc_user -d documents
SELECT id, category, risk_level, sensitivity, created_at FROM documents ORDER BY id DESC LIMIT 10;
```

## 13. Troubleshooting

**Local File Trigger not visible in n8n:**
- Enable nodes via env: `NODES_EXCLUDE=[]`
- Restart n8n container

**n8n resets after restart:**
- Ensure n8n data is persisted: map a volume to `/home/node/.n8n`

**Ollama model not responding:**
- Make sure the model is pulled: `docker exec -it ollama ollama list`
- Verify Ollama is reachable: `curl http://localhost:11434`

**Docker build context errors:**
- Run `docker compose` from the project directory (CLI).
- Avoid GUI stacks that relocate build contexts (e.g., `/data/compose/...`).
