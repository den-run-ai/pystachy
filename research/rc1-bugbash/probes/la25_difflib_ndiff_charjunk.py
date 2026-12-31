import difflib
print("".join(difflib.ndiff(["a b c\n"], ["a  b c\n"], charjunk=difflib.IS_CHARACTER_JUNK)), end="")
