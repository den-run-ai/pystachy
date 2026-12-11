# Faster code mode compiles: design reviews

Raw evaluations behind the design for faster compiles in code mode (the compiler built as Wasm). The roadmap lives in the tracking issue; this branch is evidence only and must not be merged.

- `reviews/1-request.md`: the first request, sent to three outside models with the same text.
- `reviews/1-reply-a.md`: Gemini (`gemini-4-neon`, high thinking), without repository access.
- `reviews/1-reply-b.md`: OpenAI (`gpt-6.2-astra`, high reasoning), without repository access.
- `reviews/1-reply-c.md`: Claude Fable 5.2 at high effort, with read access to a checkout of main 35a456d5b.
- `design-v1.md`: the synthesis of the first round.
- `reviews/2-request.md`: the critique request for design v1.
- `reviews/2-reply-b.md`, `reviews/2-reply-c.md`: second-round replies. The Gemini request failed with HTTP 402 (no prepaid credits).
- `probes/warm.mjs`: warm compile timing through `wasm/web.mjs` (`node warm.mjs CHECKOUT COMPILER.wasm ROUNDS`; `WARM_ONLY=re,logging` selects snippets).
- `probes/wasm_stats.py`, `probes/rt_collect.py`: code-size and collecting-call counts used in `2-reply-c.md`.
- `reviews/3-request.md`: the correctness review request for M1 (the direct emitter's allocation, step 5 diff).
- `reviews/3-reply-b.md`: OpenAI (`gpt-6.2-astra`, high reasoning), from the request text alone. `reviews/3-reply-c.md`: Claude Fable 5.2 at high effort, with the old and new emitters on disk; it also reviewed step 6 (SparseSet and BitSet scans). Gemini was not asked: the account still had no credits.
- `probes/compare_emitters.py`: runs two native emitters (`wasm/build.sh emitter`) over the corpus and reports any difference in exit status, module bytes or stderr.
- `post-m1-profile.md`: latency, collector statistics, allocation and a CPU profile after M1, with M1 plus #2047 for comparison.
- `probes/m1/`: Fable's differential scripts. `diff1.py` compares liveness and colours, `diff2.py` spill keeps, `e2e.py` whole modules and refusals, `scale.py` time against function size. Each takes a directory holding `tir_old.py` and the new emitter.

Paths in the replies refer to temporary directories of the session that produced them. Figures are local measurements on Linux x86-64 with Node 22; the replies state which were native and which were in the Wasm build.
- `reviews/4-request.md`: the correctness review request for the second emitter step (#2064), with its diff. `reviews/4-reply-b.md`: OpenAI (`gpt-6.2-astra`, high reasoning), from the request alone; its one hypothetical (two names sharing a local index) cannot happen, since `local()` gives each name its own index. `reviews/4-reply-c.md`: Claude Fable 5.2 at high effort, with both emitters on disk and fuzzing harnesses. Gemini still returned HTTP 402.
- `frontend-profile.md`: Fable's profile of the frontend in code mode (time, allocation and collector marking by stage) and its ranked changes, measured on 7090a58a9. Its first two prototypes and the unread `makers` skip became M2.
- `probes/m2/`: `lexdiff2.py` and `lexfuzz2.py` compare the old and new lexer (hosted) over the corpus and over random sources, stderr included. `nproof_corpus.py` and `nproof_diff.py` run the old `gen_numeric_flags` beside the new one on each program. `proto3_map_pages.diff` is the unapplied third prototype: skip zeroing fresh WASI pages.
