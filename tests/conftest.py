import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

os.environ.setdefault("FIELD_VOICE_DEV", "1")
os.environ.setdefault("FIELD_VOICE_MODEL", "desk")
os.environ.setdefault("PUBLIC_BASE_URL", "https://field-desk.example")
os.environ.setdefault("XAI_API_KEY", "")
