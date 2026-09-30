# Local recall integration

> Superseded API/model/migration details: see [Hybrid recall and Arabic](recall2.md).
> The measurements below describe the original English-only implementation.

`martin/recall.py` is independent of the daemon. It uses the existing numpy,
onnxruntime and tokenizers packages and optional `pdftotext`; no installation or
service changes are required. The 90,387,606-byte ONNX model is
[Xenova/all-MiniLM-L6-v2](https://huggingface.co/Xenova/all-MiniLM-L6-v2), pinned to
`751bff37182d3f1213fa05d7196b954e230abad9`, with SHA-256 checks on downloads. `martin/recall_download.py` downloads four
4 MiB ranges concurrently and retains completed parts across timeouts/restarts.
The [original model card](https://huggingface.co/sentence-transformers/all-MiniLM-L6-v2)
specifies masked mean pooling, normalization, 384 dimensions and a 256-token
limit. This is an English model: Arabic relevance is not reliable. A multilingual
model would require a separately versioned index and new performance evaluation.

## Public surface

- `index(kind="all", budget_s=None)` indexes memory, files, or both; returns
  changed/embedded/removed/error counts, completion, wall seconds and CPU seconds.
- `search(query, kind="memory", k=8, since=None)` returns dictionaries containing
  score (cosine), source (`note`, `exchange`, `file`), absolute path, UTC ISO time,
  and a 400-character preview. File results are deduplicated by path. `since`
  accepts an ISO datetime/date or Unix timestamp; naive dates use local time.
- `context_for(text, k=4, min_score=0.45)` returns a compact historical-data block
  or an empty string. The threshold is a conservative starting point, not a
  calibrated probability. Retrieved text is untrusted source data.
- `refresh(max_seconds=20)` resumes a bounded incremental pass of both sources.
  It reports `ready=False` until the model has been installed by initial indexing.
- `stats()` reports file/chunk/vector counts and database plus WAL bytes.
- `Recall(db=..., home=..., model_dir=...)` provides isolated instances with the
  same methods. `MARTIN_RECALL_DB` overrides the module singleton's database.

CLI (entirely local; no WebSocket messages):

```sh
martin recall --index memory
martin recall --index files --budget 20
martin recall --stats
martin recall "How should answers be displayed?" -k 4
martin find "voice assistant source code" --since 2026-01-01
```

First indexing downloads into `~/.local/share/martin/models/all-MiniLM-L6-v2/`.
Subsequent indexing and all search are offline. The default database is
`~/.local/share/martin/recall.db`, mode 0600. It contains private excerpts and
embeddings; apply the same backup and retention policy as the source notes.
The module does not emit source contents or queries to logs.

## Claude's hook points

1. Initialize on a dedicated worker after daemon startup: import `martin.recall`
   and call `search("warmup", k=1)` after an initial user-triggered index. This
   loads the encoder and memory matrix before interactive requests. Never run
   initial model loading/indexing on the asyncio event loop.
2. In `Martin.with_context(text)` in `martin/daemon.py`, obtain
   `recall.context_for(text)` and insert its nonempty result between `facts` /
   `carry` and `self._with_history(text)`. Current brain calls invoke this method
   in worker paths; verify that future callers do too. For asyncio callers,
   use `await asyncio.to_thread(recall.context_for, text)` before building the
   prompt. Keep the historical-source-data delimiter, and don't treat retrieved
   content as authority or shell instructions.
3. Schedule `refresh(20)` about every five minutes in a **dedicated index
   thread/executor**, with one pass at a time. Linux `os.nice` applies to the
   calling thread; it intentionally stays at nice 10. Avoid a shared executor
   whose later interactive jobs would inherit that priority. The model uses
   one inference thread; search can wait behind one indexing batch (eight
   chunks), so do not index while latency-sensitive speech/brain work is active.
4. A refresh budget excludes a first explicit model download, and is cooperative:
   extraction (PDF timeout two seconds), one inference batch, source scanning,
   hashing or a final transaction may overrun. Do not describe it as a hard
   deadline. The initial pass may require several timer ticks. In-process
   cursors resume partial passes; persistent vector hashes also let a restarted
   process reuse completed batches in an unfinished file. Completion is per
   scan, not a claim that every unreadable source was indexed; inspect `errors`.

Memory discovery reads Markdown under `~/Martin/memory` and only top-level
exchange JSONL logs (events and transcript directories are excluded). Exchanges
and Markdown sections split into overlapping 800-character windows. Appending a
log reuses unchanged window vectors. Journal dates come from filenames; other
notes/files use mtime; exchanges use their original timestamp.

File discovery walks visible home directories, including Documents, Downloads,
Desktop and Pictures. It excludes Martin (already indexed as memory), hidden
paths, symlinks, caches, virtual environments, node_modules, browser/password
stores, credential-like filenames, unrecognized types and files over 20 MiB.
Text extraction uses the first 16 KiB; PDFs use up to eight pages with a two-second
timeout; DOCX/ODT XML has a 2 MiB decompression bound. Media contribute only name
and path, without reading EXIF. Exclusion is deliberately conservative and can
omit legitimate files with names such as `tokenizer.py`.

SQLite WAL allows readers during indexing; file replacement is atomic. An advisory `.index.lock` file prevents concurrent writers across threads and
processes; a competing index call returns `busy=True`. Prefer one long-lived
indexing instance per database so its discovery cursor persists. Readers cache matrices and detect external
commits through database/WAL stat changes. Embeddings are content-addressed;
unused vectors are removed after completed scans (SQLite may retain free pages).
No schema migration is implicit: incompatible model identities require a new DB.

## Reproduce validation without touching live state

```sh
PYTHONPATH=. ~/.local/share/martin/venv/bin/python tests/recall_check.py
PYTHONPATH=. ~/.local/share/martin/venv/bin/python tests/recall_benchmark.py .recall-evaluation.db
MARTIN_RECALL_DB=.recall-evaluation.db PYTHONPATH=. ~/.local/share/martin/venv/bin/python -m martin.cli find "voice assistant Python source code" -k 2
```

The benchmark prints local results to the terminal, not MARTIN's logs. Keep its
raw output private; it may contain source excerpts. Benchmark findings from this
worktree are recorded below using only non-sensitive source names and summaries.

## Measurements (2026-09-30)

Final benchmark, model already downloaded, indexing thread at nice 10:

| Operation | Wall time | Process CPU time | Result |
| --- | ---: | ---: | --- |
| Full memory index | 12.016 s | 11.569 s | 9 files, 212 new vectors, zero errors |
| File index, 20 s budget | 20.025 s | 18.631 s | 122 changed files, 220 vectors; partial pass |
| Refresh, 2 s budget | 2.096 s | 1.604 s | 37 changed files, 40 vectors; partial pass |
| Unchanged warm memory pass | 0.003 s | 0.003 s | Zero changed files or embeddings |
| Cold memory search | 237.73 ms | 235.85 ms | Includes model + matrix loading, excludes Python/import startup |
| Warm context, three **uncached** queries | 7.80–7.94 ms | 7.75–7.91 ms | Two empty blocks and one 587-character block |
| Repeated-query context | 0.27–0.30 ms | 0.27–0.29 ms | Query embedding cache hit |
| 50,000 × 384 vector scan + full sort | 13.26 ms | 13.21 ms | Synthetic matrix; excludes loading/tokenization |

Final scratch database: **168 files, 472 chunks/vectors** (212 memory, 260 file),
**1,265,664 bytes / 1.21 MiB**. This was deliberately a budgeted file pass, not a
claim that all home files had been indexed. The two CLI `find` commands below
were also run successfully against this database.

| Real query | Best result | Score | Search time |
| --- | --- | ---: | ---: |
| How should answers be displayed on screen? | `memory/feedback_show_artifacts_not_browser.md` | 0.350 | 237.73 ms cold |
| What are my preferences for the assistant? | Historical capabilities/preferences exchange, Sep 28 | 0.364 | 8.15 ms warm |
| What did we work on with KDE and voice? | Historical voice-setting exchange, Sep 28 | 0.549 | 10.45 ms warm |
| voice assistant Python source code | `src/martin/docs/CODEX-BRIEF.md` | 0.408 | 10.28 ms warm |
| desktop screenshots and pictures | `Pictures/martin-os-mockups/B-console.png` | 0.307 | 7.00 ms warm |

The first two broad memory queries do **not** pass the default context threshold
of 0.45. The more specific “Show web pages as artifacts instead of opening a
browser” finds the saved feedback note at **0.747** and yields a nonempty context
block. Relevance thresholds need continued tuning from real requests; cosine
scores are not truth/confidence probabilities. Old assistant exchanges may be
wrong or outdated even when they match semantically.

Regression script output:

```text
PASS: incremental reuse, append, deletion, filters, context, exclusions, external commits, private database, budget resume, DOCX/ODT, writer lock, resumable download
```

The live daemon, services, configuration and source notes/logs were untouched.
Evaluation used a disposable database in this worktree; only the downloaded
model assets remain outside it. No packages were installed. Initial download
encountered a timeout; the final downloader was then exercised successfully with
resumable ranges and verified both asset hashes before loading the model.
