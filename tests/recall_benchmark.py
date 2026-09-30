"""Read real sources; write only to the explicitly supplied scratch database.
Usage: python tests/recall_benchmark.py .recall-benchmark.db
"""
import json
import sys
import time
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import numpy as np
from martin.recall import Recall

r = Recall(db=sys.argv[1])

def timed(label, fn):
    start, cpu = time.perf_counter(), time.process_time()
    value = fn()
    print(json.dumps({'label': label, 'ms': round((time.perf_counter()-start)*1000, 2),
                      'cpu_ms': round((time.process_time()-cpu)*1000, 2), 'result': value}, ensure_ascii=False), flush=True)

timed('memory index', lambda: r.index('memory'))
# Fresh encoder and matrix for cold retrieval after indexing.
r = Recall(db=sys.argv[1])
for query in ['How should answers be displayed on screen?', 'What are my preferences for the assistant?', 'What did we work on with KDE and voice?']:
    timed('search: ' + query, lambda: r.search(query, k=2))
    timed('context warm: ' + query, lambda: {'chars': len(r.context_for(query))})
for query in ['How do I prefer visual answers?', 'Recall our recent work on speech recognition', 'What desktop environment do I use?']:
    timed('context warm model, uncached query: ' + query, lambda: {'chars': len(r.context_for(query))})
timed('files index budget 20s', lambda: r.index('files', budget_s=20))
for query in ['voice assistant Python source code', 'desktop screenshots and pictures']:
    timed('find: ' + query, lambda: r.search(query, kind='files', k=2))
timed('refresh budget 2s', lambda: r.refresh(2))
print(json.dumps(r.stats()), flush=True)
matrix = np.random.default_rng(42).normal(size=(50000,384)).astype(np.float32)
vector = matrix[0].copy()
timed('50000-vector cosine scan + full sort', lambda: int(np.argsort(-np.einsum('ij,j->i',matrix,vector))[0]))
