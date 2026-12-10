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

Paths in the replies refer to temporary directories of the session that produced them. Figures are local measurements on Linux x86-64 with Node 22; the replies state which were native and which were in the Wasm build.
