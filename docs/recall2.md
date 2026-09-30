# Hybrid recall and Arabic

`martin/recall.py` keeps the existing synchronous API and adds
`Recall(..., model=...)`. The module singleton reads `[martin].recall_model` from
`~/.config/martin/config.toml` once at construction. **Default: `paraphrase-multilingual-MiniLM-L12-v2`.** Supported values:

- `all-MiniLM-L6-v2`: 256 tokens, English, 90,387,606-byte ONNX + 711,661-byte tokenizer.
- `paraphrase-multilingual-MiniLM-L12-v2`: 128 tokens, multilingual,
  470,268,510-byte ONNX + 17,082,913-byte tokenizer.

Both produce normalized 384-dimensional masked-mean embeddings and run with one
CPU inference thread. Revisions, sizes and SHA-256 hashes are pinned in `MODELS`.
Only explicit indexing downloads assets, into the existing model cache; no
source data leaves the machine. No new package is required.

Model references: [original multilingual model and pooling/token limit](https://huggingface.co/sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2),
[pinned ONNX conversion](https://huggingface.co/Xenova/paraphrase-multilingual-MiniLM-L12-v2/tree/2c4055b12046f11709e9df2c122e59ffbdc2f900).

## Search and context contract

`search(query, kind='memory', k=8, since=None)` retains source/path/when/preview;
**score is now RRF, not cosine**. It sums `1/(60 + rank)` using one-based ranks
from vector and BM25 lists, each up to `max(50, k)` candidates. Ties use chunk
row IDs. Date/kind filtering occurs before fusion; file paths are deduplicated
after fusion. The added `match` field is `meaning`, `words`, or `both`: these
identify candidate-list membership, not confidence. CLI `recall` and `find`
print this label and four-decimal scores; arguments are unchanged.

FTS5 indexes complete chunk text plus path (Markdown headings are part of the
text), using `unicode61 remove_diacritics 2`. Query input becomes up to 64 quoted
literal tokens joined by OR. A small English/Arabic stopword list prevents
question boilerplate from dominating BM25; all-stopword queries retain their
literal terms. FTS operators and punctuation are never interpreted as syntax.
Arabic normalization removes combining marks/tatweel and strips initial `ال`
when at least three letters remain. It is deliberately light, not a full stemmer;
it can conflate words that naturally begin with these letters. The fixed check
shows native unicode61 misses `مكتبة` against `المكتبة`, while normalization hits.

`context_for(text, k=4, min_score=0.45)` follows the same hybrid ranking.
`min_score` remains a **cosine** cutoff for meaning-only hits; lexical hits are
also admitted so identifiers/names do not disappear at the semantic threshold.
Do not compare the new public RRF score with 0.45. The historical-source delimiter
and JSON escaping remain unchanged. Warm latency excludes concurrent indexing,
which can hold the shared encoder lock for a batch.

## Migration and model changes

The first connection builds FTS transactionally from existing stored previews;
old databases never retained the rest of each chunk. It adds full text storage
for new/changed files and leaves all legacy embeddings byte-for-byte unchanged.
Triggers insert/update/delete FTS rows in the same transaction as chunk rows.
A schema marker makes subsequent connections skip migration. Transactional
generation counters invalidate cached vectors across processes; FTS results and
vector rows are read from the same database snapshot. Existing unchanged
legacy files remain searchable by their stored previews until modified or
re-embedded after a model change.

Changing models does **not** let search mix incompatible embeddings. Until the
next index pass, search provides lexical results only. Under the existing writer
lock, indexing clears the old vector cache and file fingerprints, records the
new identity and re-embeds sources incrementally. Existing chunks remain
available to FTS while the pass is incomplete. Index both kinds (`all`) to finish
a whole-database transition; a `memory` pass alone leaves files lexical-only.
The bounded refresh path resumes the transition once model assets are installed.
Model installation and cold loading are outside the warm-latency budget.

## Exact integration points for Claude

1. Add `recall_model` to daemon `DEFAULTS` / any settings exposure if desired;
   this module reads the TOML key independently. For explicit daemon-owned config,
   construct `Recall(model=config['recall_model'])` and retain that instance.
   Changing the key requires a new instance; don't mutate an active encoder.
2. Run `index('all', budget_s=...)` on a dedicated background/index worker for
   migration/model transition; repeat bounded passes until complete. The first
   explicit index installs the model. Never invoke this from the event loop.
3. Warm `search('warmup', k=1)` on a worker after indexing. Existing
   `with_context()` integration calls to `context_for(text)` keep working; retain
   the returned historical-data boundaries. Async callers use `to_thread`.
4. UI consumers of `search()` must stop treating `score` as cosine and may display
   `match`. No daemon, QML, service or live database changes are part of this branch.

## Reproduction

```
~/.local/share/martin/venv/bin/python tests/recall_check.py
~/.local/share/martin/venv/bin/python tests/recall_multilingual.py all-MiniLM-L6-v2
~/.local/share/martin/venv/bin/python tests/recall_multilingual.py paraphrase-multilingual-MiniLM-L12-v2
```

The evaluation has 24 fixed documents, 12 English and 12 Arabic, with one
same-language and one cross-language query each (48 queries). Both languages
share the candidate corpus; translated duplicates are avoided. Report vector
and hybrid recall@3 separately. This small authored set is a regression fixture,
not a representative multilingual benchmark. Real-source timings read only
`~/Martin/memory` and top-level exchange logs into temporary databases. Output
contains counts/timings only, never private excerpts or real user queries.

## Measurements and choice (2026-09-30)

Choose multilingual MiniLM-L12 by default: Arabic and cross-language retrieval
improve substantially with no English loss on this fixed set, while warm context
is well under 150 ms. Keep English MiniLM-L6 configurable for its smaller assets,
faster cold load and faster indexing. These are single machine runs at nice 10,
with downloaded assets, one CPU inference thread, and no concurrent index job.
Cold timings exclude Python/import startup and network download. The source
corpus was 10 real memory/log files, 223 chunks in both runs; scratch databases
were 790,528 bytes each. Both indexing passes completed with zero errors.

| Recall@3 (hits / 12 queries) | English vector | English hybrid | Multilingual vector | Multilingual hybrid |
| --- | ---: | ---: | ---: | ---: |
| English → English | 12/12 | 12/12 | 12/12 | 12/12 |
| Arabic → Arabic | 2/12 | 4/12 | 12/12 | 12/12 |
| Arabic → English | 0/12 | 0/12 | 12/12 | 12/12 |
| English → Arabic | 0/12 | 0/12 | 12/12 | 12/12 |

| Measurement | English MiniLM-L6 | Multilingual MiniLM-L12 |
| --- | ---: | ---: |
| ONNX bytes | 90,387,606 | 470,268,510 |
| ONNX + tokenizer bytes | 91,099,267 | 487,351,423 |
| Cold encoder + first query | 242.63 ms | 1,155.54 ms |
| Cold search on real index | 130.45 ms | 879.87 ms |
| Warm uncached context, median / p95 | 9.15 / 16.52 ms | 14.03 / 16.94 ms |
| Warm uncached context, maximum (48 queries) | 19.61 ms | 18.20 ms |
| Repeated-query context | 1.13 ms | 1.13 ms |
| Real memory indexing wall / CPU | 9.221 / 8.979 s | 15.047 / 14.947 s |
| Fixed 24-document indexing (encoder already loaded) | 0.396 s | 0.449 s |

Warm real-index timings use the fixed bilingual queries and return context length
only; they are latency measurements, not judgments of relevance to private notes.
The 100% fixture scores do not establish broad language quality. Long chunks can
exceed the multilingual model's 128-token limit; FTS still covers their complete
text. Single-word lexical hits can be ambiguous, and RRF is not a confidence
estimate. Keep the dedicated index-worker and idle-time scheduling guidance.

Regression output:

```
PASS: incremental reuse, append, deletion, filters, context, exclusions, external commits, private database, budget resume, DOCX/ODT, writer lock, resumable download
PASS: FTS add/update/delete/rollback, full text/path, Arabic article (0 -> 1 match), hostile queries, legacy migration without embedding, RRF order/scores/labels, model switching
```

The checks also cover configuration validation, empty-file deletion and a reader
seeing committed FTS data during an uncommitted write. No live database, source
notes, daemon, QML, service or configuration files were changed. Only pinned model
assets were downloaded outside the worktree; temporary experiments used `/tmp`.

CLI smoke checks against a temporary synthetic note returned `0.0328 [both]`
for both `BUG-1234` and Arabic `مكتبة`, with the multilingual default.
