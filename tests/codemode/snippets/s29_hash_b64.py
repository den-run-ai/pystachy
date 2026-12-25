import base64
import hashlib
from codemode import call

text = call("search_logs", "ERROR")
digest = hashlib.sha256(text.encode()).hexdigest()[:12]
print(digest, base64.b64encode(b"pystachy").decode())
