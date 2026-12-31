import secrets
t = secrets.token_hex(8)
print(len(t), all(c in "0123456789abcdef" for c in t))
print(0 <= secrets.randbelow(10) < 10, secrets.choice([7]))
print(len(secrets.token_bytes(5)), secrets.randbits(8) < 256)
