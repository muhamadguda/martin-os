"""Fixed retrieval evaluation and read-only real-source benchmark; outputs summaries only.
Run with the MARTIN venv: python tests/recall_multilingual.py MODEL.
All databases are temporary. Download models explicitly before running.
"""
import json
from pathlib import Path
import sys
import tempfile
import time
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import numpy as np
from martin.recall import Recall, MODELS


def elapsed(fn):
    start = time.perf_counter()
    value = fn()
    return value, round(1000 * (time.perf_counter() - start), 2)


def run(model):
    cases = json.loads(Path(__file__).with_name('recall_cases.json').read_text())
    with tempfile.TemporaryDirectory(prefix='recall2-') as tmp:
        home = Path(tmp)
        memory = home / 'Martin/memory'
        memory.mkdir(parents=True)
        for case in cases:
            (memory / (case['id'] + '.md')).write_text(case['document'])
        r = Recall(db=home / 'fixed.db', home=home, model=model)
        _, cold_encode = elapsed(lambda: r.encoder.query(cases[0]['query']))
        fixture_index = r.index('memory')
        docs = r.encoder.encode([c['document'] for c in cases])
        results = {}
        for group, selected, key in [('English', cases[:12], 'query'), ('Arabic', cases[12:], 'query'),
                                      ('Arabic->English', cases[:12], 'cross'), ('English->Arabic', cases[12:], 'cross')]:
            vector_hits = hybrid_hits = 0
            latencies = []
            for case in selected:
                query = case[key]
                scores = docs @ r.encoder.query(query)
                vector_hits += cases.index(case) in np.argsort(-scores)[:3]
                hits = r.search(query, k=3)
                hybrid_hits += any(Path(h['path']).stem == case['id'] for h in hits)
                r.encoder.cache.clear()
                _, ms = elapsed(lambda: r.context_for(query))
                latencies.append(ms)
            results[group] = {'n': len(selected), 'vector_recall@3': int(vector_hits), 'hybrid_recall@3': hybrid_hits,
                              'warm_uncached_context_ms': {'median': round(float(np.median(latencies)), 2), 'max': max(latencies)}}
        # Index actual memory read-only into a fresh scratch database. Never print contents.
        real = Recall(db=home / 'real.db', model=model)
        index = real.index('memory')
        stats = real.stats()
        real = Recall(db=home / 'real.db', model=model)
        _, cold = elapsed(lambda: real.search('How should answers be displayed on screen?'))
        timings = []
        queries = [c[key] for c in cases for key in ['query', 'cross']]
        for q in queries:
            _, ms = elapsed(lambda: real.context_for(q))
            timings.append(ms)
        _, cached = elapsed(lambda: real.context_for(queries[-1]))
        print(json.dumps({'model': model, 'asset_bytes': sum(v[0] for v in MODELS[model]['assets'].values()),
                          'cold_encoder_ms': cold_encode, 'fixed_index': fixture_index, 'quality': results,
                          'real_index': index, 'real_stats': stats, 'real_cold_search_ms': cold,
                          'real_warm_uncached_context_ms': {'median': round(float(np.median(timings)), 2),
                              'p95': round(float(np.percentile(timings,95)),2), 'max': max(timings)},
                          'real_cached_context_ms': cached}, indent=2), flush=True)


if __name__ == '__main__':
    run(sys.argv[1])
