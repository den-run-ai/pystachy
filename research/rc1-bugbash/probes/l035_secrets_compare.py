import secrets
print(secrets.compare_digest("abc", "abc"), secrets.compare_digest(b"a", b"b"))
print(len(secrets.token_urlsafe(16)) > 0)
