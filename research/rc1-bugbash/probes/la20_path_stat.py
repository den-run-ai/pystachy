from pathlib import Path
import tempfile
with tempfile.TemporaryDirectory() as d:
    p = Path(d) / "f.bin"
    p.write_bytes(b"12345678")
    print(p.stat().st_size, p.lstat().st_size, p.exists(), p.suffix)
