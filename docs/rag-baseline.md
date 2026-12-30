# NexGoAI RAG Architecture and Baseline

Reviewed: 2026-11-24

## Scope and evidence

This baseline describes the current implementation in
[backend/pdf_processing.py](../backend/pdf_processing.py),
[backend/embeddings.py](../backend/embeddings.py),
[backend/retrieval.py](../backend/retrieval.py),
[backend/models.py](../backend/models.py),
[backend/main.py](../backend/main.py), and
[backend/services.py](../backend/services.py). It is an architecture review,
not a behavior change. Application-level claims are based on the code and its
focused unit tests. Database index/query-plan and database-backed timing claims
are explicitly marked unverified where the local PostgreSQL service could not
be reached.

## Current architecture

```mermaid
flowchart TD
    U[User uploads PDF] --> API[FastAPI upload endpoint]
    API --> V[Validate name, MIME, PDF header, 10 MB limit]
    V --> P[pypdf text extraction<br/>up to 500 pages; no OCR]
    P --> C[Whitespace normalization and per-page<br/>1000-character chunks, 150 overlap]
    C --> E[FastEmbed passage_embed<br/>BAAI/bge-base-en-v1.5<br/>768 dimensions; batches of 32]
    E --> DB[(PostgreSQL<br/>documents + document_chunks<br/>vector(768))]

    Q[User question and selected document IDs] --> QE[FastEmbed query_embed<br/>same local model]
    QE --> SQL[Cosine distance search<br/>selected document filter; LIMIT 5]
    DB --> SQL
    SQL --> CTX[Format excerpts and page citations]
    H[(Conversation history)] --> PROMPT[Recent history + question + excerpts]
    CTX --> PROMPT
    Q --> PROMPT
    PROMPT --> GROQ[Groq chat model<br/>streaming or invoke]
    GROQ --> SAVE[Persist user/assistant messages]
```

### Ingestion path

1. `POST /api/v1/documents` reads at most 10 MiB plus one byte, validates the
   filename/content type/PDF signature, and rejects encrypted, over-500-page,
   oversized, or textless PDFs.
2. `pypdf` extracts text page by page. Whitespace is collapsed before chunking.
   The chunker uses a 1,000-character target and 150-character overlap, trying
   the last space/newline in the second half of the target window as a boundary.
   Chunk boundaries do not cross PDF page boundaries.
3. FastEmbed generates passage vectors in batches of 32. The configured
   `BAAI/bge-base-en-v1.5` model returns 768 dimensions, matching the ORM's
   `Vector(768)` column.
4. The document and all chunks/vectors are added to PostgreSQL in one ORM
   commit. Parsing and embedding happen in the request before that commit; this
   is not a background indexing job.

### Query and response path

1. Chat loads up to the latest 10 stored messages and embeds the current query
   with FastEmbed's `query_embed` path. Query embedding is sent to a worker
   thread so synchronous model inference does not block the async event loop.
2. If document IDs were selected, SQLAlchemy filters chunks to those IDs,
   orders by PostgreSQL/pgvector cosine distance (`embedding <=> query_vector`),
   and returns at most five chunks. With no selected documents, retrieval is
   skipped.
3. The five-or-fewer excerpts are formatted with filename and page number.
   Source labels are de-duplicated for the citation footer.
4. The context, recent history, and question are sent to Groq. The service
   applies a 9,000-character budget across question/context/history, and the
   model is configured with a 1,024-token completion cap. Responses are saved
   with the user message.

The document library is shared by the unauthenticated API. The frontend is
intended for trusted local use; do not expose the backend publicly without
adding authentication and per-user document ownership.

## Vector and retrieval behavior

| Property | Current behavior |
| --- | --- |
| Embedding model | `BAAI/bge-base-en-v1.5` via FastEmbed |
| Query/document modes | `query_embed` for a question; `passage_embed` for PDF chunks |
| Vector dimension | 768; database column declared as `vector(768)` |
| Similarity | Cosine distance, PostgreSQL `<=>` operator |
| Candidate scope | Only chunks whose `document_id` is in the caller's selected IDs |
| Result count | Fixed `Top-K = 5` |
| Relevance threshold | None; up to five nearest chunks are returned even when all are weak matches |
| Reranking/hybrid search | None in the current retrieval path |

`DocumentChunk.document_id` is declared with a normal SQLAlchemy index. The
application model/setup does not declare an HNSW or IVFFlat index on
`embedding`. That is a code-level observation only; the live PostgreSQL catalog
could not be read in this review, so actual database indexes may differ.

### EXPLAIN ANALYZE and live index status

The requested database inspection was attempted using the configured local
database endpoint. It refused connections on `localhost:5432`. No PostgreSQL
listener or registered `launchctl` service was found. Starting the installed
PostgreSQL 18 data directory required the `postgres` account password, which
was not available to the non-interactive session. Therefore:

- Actual index definitions and row counts are **not verified**.
- `EXPLAIN (ANALYZE, BUFFERS)` for the selected-document cosine `Top-K` query
  could not be run; no plan or query latency is claimed here.
- No benchmark rows were inserted. The user approved rollback-only synthetic
  writes, but the unavailable database prevented the storage benchmark.

The query whose plan should be captured when PostgreSQL is available is
equivalent to the following parameterized query (bind the two placeholders to
the selected document IDs and the 768-dimensional query vector):

```sql
EXPLAIN (ANALYZE, BUFFERS)
SELECT id
FROM document_chunks
WHERE document_id = ANY(:selected_document_ids)
ORDER BY embedding <=> :query_vector
LIMIT 5;
```

Record the database/pgvector versions, table row counts, all relevant indexes,
and the full plan (including buffers and actual rows) with that result. The
filter is important: an approximate vector index must be evaluated with this
document scope because filtering can reduce the number of approximate
candidates returned.

## Baseline latency measurements

### Method

Measured locally on 2026-11-24 using an in-memory synthetic, selectable-text
PDF; no source PDF or benchmark file was persisted. The PDF had 20 pages and
31,811 bytes; extraction produced 40 chunks. Timings use `time.perf_counter`.
Parsing was measured seven times. Warm document embedding was measured three
times after the first call; warm query embedding was measured five times after
the model was loaded. The document corpus and query were synthetic and do not
represent a production dataset.

Environment: macOS 27.2.1, arm64, Python 3.9.6, FastEmbed 0.7.4,
NumPy 2.0.2, pypdf 6.21.4. The first embedding call downloaded model artifacts
from Hugging Face and initialized the model; its total is a cold-start number,
not pure inference time. No external Groq generation was included.

### Results

| Stage | Samples | Median | Min | Max | Notes |
| --- | ---: | ---: | ---: | ---: | --- |
| PDF extraction and chunking | 7 | 17.38 ms | 17.18 ms | 18.98 ms | 20-page, 31,811-byte synthetic PDF; 40 chunks |
| Document embedding, first call | 1 | 83.51 s | — | — | Includes model artifact download, initialization, and 40-chunk inference |
| Document embedding, warm | 3 | 4.19 s | 4.17 s | 4.39 s | 40 chunks; vectors validated at 768 dimensions |
| Query embedding, warm | 5 | 33.85 ms | 23.69 ms | 35.60 ms | One query vector; 768 dimensions |
| PostgreSQL persistence | 0 | Not measured | — | — | Database unavailable; no rows persisted |
| SQL cosine retrieval | 0 | Not measured | — | — | Database unavailable; EXPLAIN ANALYZE unavailable |
| End-to-end ingestion/retrieval | 0 | Not measured | — | — | Storage and SQL stages were unavailable |

The independent warm parsing and document-embedding medians sum to about
4.21 seconds for this synthetic 40-chunk input. This is a component estimate,
not a paired end-to-end measurement; it excludes model download, database
insertion, request/serialization overhead, and Groq response generation.

## Architectural limitations

1. **No live vector-plan evidence yet.** The model declares a document-ID index
   but no vector index. Without live catalog and plan output, the actual access
   path and scaling behavior cannot be asserted. A cosine ordering without an
   ANN index may require an exact scan/sort over eligible rows.
2. **Approximate index filtering needs workload-aware validation.** Search is
   scoped to selected document IDs. An HNSW/IVFFlat index can return too few
   matching candidates when the document filter is selective unless search
   parameters/iterative scans or another strategy account for post-filtering.
   For small selected subsets, the existing document-ID B-tree plus exact
   cosine sort may be faster and more predictable.
3. **Fixed character chunks are not semantic/token-aware.** A character target
   can split sentences, headings, tables, or code and does not correspond to a
   stable model token budget. Page-local chunking preserves source page labels
   but can split concepts that span pages.
4. **Text-only PDF support.** Scanned/image PDFs are rejected; there is no OCR,
   layout/table extraction, or quality signal for poor text extraction.
5. **Fixed Top-K with no relevance gate.** Every query can receive five
   excerpts regardless of score gap or absolute relevance. There is no
   diversity control, adjacent-chunk expansion, hybrid lexical search, or
   reranker.
6. **Synchronous ingestion request.** PDF parsing, local model startup/inference,
   and vector persistence all precede the upload response. Large PDFs or a cold
   model can create long requests and tie up API workers; there is no job state,
   retry queue, or progress endpoint.
7. **Cold-start cost is material.** The measured first embedding call was
   dominated by first-use model download/initialization, while warm embedding
   of the same 40 chunks took seconds. The API does cache the model in-process,
   so deployment restarts and multiple workers can repeat initialization.
8. **No deduplication/version metadata.** The stored schema retains filename,
   page number, text, and vector, but no content hash, model/version identifier,
   chunking version, or idempotency key. Re-uploading the same file can create
   duplicate indexed content and model upgrades are hard to audit.
9. **Prompt truncation is character-based.** The service bounds current
   question/context/history by characters rather than the selected model's
   tokenizer; source citations are appended separately after generation.
10. **Benchmark coverage is component-only until DB access is restored.** The
    synthetic latency results do not characterize real user PDFs, database
    filtering, connection pool behavior, concurrency, or Groq latency.
11. **Health check does not check dependencies.** `/health` always returns
    `{"status":"healthy"}` and does not probe PostgreSQL or the embedding model,
    so it is a liveness response rather than a readiness check for RAG.

## Proposed improvements

Prioritize measurement and retrieval quality before introducing more moving
parts:

1. **Capture a real PostgreSQL baseline first.** Restore local DB access; record
   document/chunk counts, table/index definitions, `EXPLAIN (ANALYZE, BUFFERS)`
   for representative selected-document sets, and p50/p95 retrieval latency.
   Include small and large/selective document scopes. This determines whether
   an ANN index is warranted at the current corpus size.
2. **Benchmark exact search against HNSW and IVFFlat on representative data.**
   If exact scan/sort is the bottleneck, compare cosine HNSW and IVFFlat with
   the real `document_id` predicate. Measure recall@5 against exact results,
   latency, index build time, and storage. Tune pgvector iterative scan/search
   settings when filters reduce approximate candidates. Do not add an ANN index
   solely by default: small document-scoped corpora may favor the B-tree filter
   and exact ranking.
3. **Add a retrieval evaluation set before changing ranking.** Curate
   representative questions with expected source pages/chunks, then track
   recall@5/MRR and answer citation correctness. Use this set to compare
   Top-K, similarity thresholds, hybrid BM25/vector candidates, and an optional
   cross-encoder reranker. This makes relevance improvements measurable rather
   than relying on latency alone.
4. **Evaluate semantic/token-aware chunking.** Compare heading/paragraph-aware
   chunks and token-sized limits with the current 1,000-character baseline;
   preserve page and section metadata and maintain controlled overlap. Choose
   based on retrieval recall and context budget, not chunk size alone.
5. **Move ingestion to a bounded background job if upload latency is high.**
   Keep validation synchronous, then expose queued/indexing/ready/failed state
   and retryable stages. Bound worker concurrency because each process may
   initialize its own embedding model.
6. **Version indexed content and make ingestion idempotent.** Store file
   content hash, embedding model/version, chunking version, and stable chunk
   identity. This enables duplicate handling, diagnostics, and a safe
   re-embedding migration.
7. **Add OCR/layout extraction only if corpus evidence needs it.** Scanned PDFs
   are explicitly unsupported today; OCR adds compute and can reduce text
   accuracy. Establish a scan-detection and extraction-quality threshold before
   selecting an OCR service/library.
8. **Use tokenizer-aware prompt accounting and calibrated context selection.**
   Once retrieval quality is measured, allocate the model context budget to
   question/history/excerpts using the actual tokenizer, while keeping cited
   source metadata attached to each excerpt.

## Reproducibility and next data needed

To complete the database portion, start the configured PostgreSQL 18 service
and ensure the `vector` extension and application tables are available. Then
repeat the selected-document plan and synthetic ingestion benchmark using a
rollback-only transaction. Record the DB/pgvector version, document/chunk
counts, indexes, query plan, and p50/p95 over multiple repetitions. Keep the
cold model-download result separate from warm inference measurements.
