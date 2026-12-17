"""RAG Chatbot."""
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "data"
EXPORT = DATA / "raw" / "finmate_export.json"
