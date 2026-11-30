import os
import sys
import urllib.request

port = os.environ.get("PORT", "8501")
try:
    urllib.request.urlopen(f"http://127.0.0.1:{port}/_stcore/health", timeout=4)
except Exception:
    sys.exit(1)
