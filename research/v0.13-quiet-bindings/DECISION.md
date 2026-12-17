Decision on #2115 json_loads after GPT-6.3 Astra's review (full text below):

1. Don't implement Q1–Q3 as written. Two exact-builtin holes block the whitelist: CPython's `x % m` returns x itself when 0 <= x < m, and range() retains its argument objects. I confirmed both on main: under dynamic Any, `a: Any = n % (1 << 50); b: Any = n; a is b` is True on CPython and False on main and v0.11.0, as is range(n).stop. That's already a silent wrong result in #1992's numeric proof, filed as #2132 (I'll give it to the dynamic-Any session; don't assume arithmetic breaks provenance in your work).
2. Do this first, keeping #1987's representation and layout (Astra's ranks 1–3):
   (a) Delay materialization across proven harmless operations. Instrument every forced pys_dyn_int_box with its resolution reason, then let a pending field/local sharing survive `len(self.data)` and similar operations, which cannot run user code or write the field.
   (b) Optimize skip()'s copy/loop/write-back: track "still the field's original object" vs "fresh result" by provenance, never by numeric equality.
   (c) Investigate the lost inlining of skip() separately.
   Measure json_loads after each step; it's ~527M to recover.
3. Only if that leaves a material gap: a narrow v1 of quiet fields (closed classes, exact builtin int/float, resolved direct field accesses plus their local alias closure, no parameters), keeping the slots in the layout at first. That comes under Astra's revised Q1–Q4 and its validation list (section 5).
Answers to your open questions: (a) no non-object bases in v1; (b) print/f-strings are not scalar sinks in v1.
Same rules as before: no PRs until stable ships, and #2114/#2129 first.

