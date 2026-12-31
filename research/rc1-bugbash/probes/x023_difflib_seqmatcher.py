import difflib
sm = difflib.SequenceMatcher(None, "abcdefg", "abxdefz")
print(round(sm.ratio(), 4), sm.get_matching_blocks()[:2], sm.get_opcodes())
print(difflib.get_close_matches("appel", ["ape", "apple", "peach", "puppy"]))
