# Arabic and Egyptian-dialect speech, with Arabic-English mixing (design + status)

Goal (2026-10-06): MARTIN understands Egyptian Arabic and Egyptian-Arabic/English code-switching ("ايه ال daily routine بتاعك؟")
by voice, without slowing English. Parakeet v2 (English, ~0.4 s) stays the default.

## Chosen model
`IbrahimAmin/code-switched-egyptian-arabic-whisper-small` (Whisper-small fine-tuned on Egyptian Arabic + the
MohamedRashad/arabic-english-code-switching set). Needs conversion to CTranslate2 int8 for CPU speed:
- A throwaway env (scratchpad `conv/`, torch CPU + transformers + ctranslate2) converts it; `~/.local/share/martin/asr/finish-conversion.sh`
  copies the result to `~/.local/share/martin/asr/whisper-egy-cs-small-int8/` (marker file INSTALLED) and deletes the env.
  The repo has no tokenizer.json, so tokenizer.json is taken from openai/whisper-small (same vocabulary).
- If the folder is missing, rerun: `ct2-transformers-converter --model IbrahimAmin/code-switched-egyptian-arabic-whisper-small
  --output_dir whisper-egy-cs-small-int8 --quantization int8 --copy_files preprocessor_config.json`, then fetch tokenizer.json.
- Ready-made alternative (Egyptian only, no code-switching): `moeshawky/faster-whisper-small-egyptian-arabic` (CT2). Medium: `nabbra/whisper-medium-egyptian-arabic-ct2` (too slow here).
- faster-whisper 1.2.1 is installed in the main MARTIN venv.

## Test clips (real Egyptian speech, with references)
`~/.local/share/martin/asr/test-clips/`: 24 code-switching clips (`cs_meta.json`, `cs*.wav`, from MohamedRashad/arabic-english-code-switching)
and 8 FLEURS ar_eg clips (`fleurs_meta.json`). Benchmark: latency per clip on this CPU (4 cores, 2 threads) and word error rate vs the
reference, for (a) the converted model, (b) moeshawky's CT2 small, (c) Systran/faster-whisper-small as baseline. Pick by WER, then latency.

## Integration plan (not built yet)
1. `asr.py`: lazily load the Arabic engine in a background thread (config `ar_asr = true`), never while English is being transcribed.
2. Language gate, cheap, so English never pays: faster-whisper `tiny` `detect_language` on the first 3-4 s (~0.15 s) in parallel with
   Parakeet; if p(ar) > 0.3 use the Arabic/code-switch model for the whole utterance, else Parakeet. Fallback signal: a speculative Parakeet
   transcript with far fewer words than the voiced seconds.
3. Phrase-by-phrase transcription (segment_asr) already runs while you talk, so the extra second is mostly hidden.
4. Reply language already follows the message language (persona rule). Arabic TTS voice: ar_JO-kareem-medium (Jordanian; no Egyptian Piper voice exists).
5. Tests: the clips above (WER), a latency budget, and English regression (the English path must stay at 0.4 s).
Needs the user's real voice to validate: Egyptian dialect in a noisy room is the real test.
