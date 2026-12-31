import textwrap, string
print(textwrap.wrap("the quick brown fox jumps over", 10))
print(textwrap.dedent("   a\n   b"), string.ascii_lowercase[:5], string.digits)
