import secrets
print(len(secrets.token_hex()), len(secrets.token_bytes()), secrets.randbelow(1))
