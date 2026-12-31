print(bool.from_bytes(b"\x01", "big"), bool.from_bytes(b"\x00", "big"), True.to_bytes(1, "big"), (False).to_bytes(2, "little"))
