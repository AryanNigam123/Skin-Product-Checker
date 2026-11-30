"""Central configuration, read from environment variables (see .env.example)."""
import os
from dataclasses import dataclass, field
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent

DISCLAIMER = (
    "This tool is for general information only and is not medical advice. "
    "It cannot diagnose or predict reactions. If you have allergies, a skin condition, "
    "or are pregnant or breastfeeding, check with a dermatologist or doctor, and patch test new products."
)


def _load_dotenv() -> None:
    """Tiny .env loader so no extra dependency is needed."""
    env = ROOT / ".env"
    if not env.exists():
        return
    for line in env.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if line and not line.startswith("#") and "=" in line:
            k, v = line.split("=", 1)
            os.environ.setdefault(k.strip(), v.strip().strip('"').strip("'"))


_load_dotenv()


@dataclass
class Settings:
    anthropic_api_key: str = field(default_factory=lambda: os.getenv("ANTHROPIC_API_KEY", ""))
    model: str = field(default_factory=lambda: os.getenv("ANTHROPIC_MODEL", "claude-sonnet-5-5"))
    data_dir: Path = field(default_factory=lambda: Path(os.getenv("DATA_DIR", ROOT / "data")))
    fuzzy_threshold: int = field(default_factory=lambda: int(os.getenv("FUZZY_THRESHOLD", "87")))
    embedder: str = field(default_factory=lambda: os.getenv("EMBEDDER", "hashing"))  # hashing | sbert
    top_k: int = field(default_factory=lambda: int(os.getenv("RAG_TOP_K", "4")))
    max_llm_calls_per_session: int = field(default_factory=lambda: int(os.getenv("MAX_LLM_CALLS_PER_SESSION", "20")))
    obf_user_agent: str = field(default_factory=lambda: os.getenv(
        "OBF_USER_AGENT", "SkincareIngredientChecker/1.0 (https://github.com/your-username/skincare-checker)"))


settings = Settings()
