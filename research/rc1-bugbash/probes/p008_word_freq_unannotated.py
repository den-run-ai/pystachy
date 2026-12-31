def freq(text):
    counts = {}
    for w in text.lower().split():
        w = w.strip(".,!?")
        if not w:
            continue
        counts[w] = counts.get(w, 0) + 1
    return sorted(counts.items(), key=lambda kv: (-kv[1], kv[0]))

print(freq("The cat and the hat. The END, and fin!")[:4])
