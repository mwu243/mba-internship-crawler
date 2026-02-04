import hashlib
import re


def compute_hash(url: str, title: str) -> str:
    normalized = re.sub(r"[^a-z0-9 ]", "", title.lower().strip())
    raw = f"{url.strip()}|{normalized}"
    return hashlib.sha256(raw.encode()).hexdigest()
