import logging
import os
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Dict, List, Optional

logger = logging.getLogger(__name__)


def _parse_dotenv_value(raw_value: str) -> str:
    value = raw_value.strip()
    if not value:
        return ""
    if value[0] in ("'", '"'):
        quote = value[0]
        end_idx = value.find(quote, 1)
        if end_idx != -1:
            return value[1:end_idx]
        return value[1:]
    # Strip unquoted inline comments preceded by whitespace (matches Docker Compose `.env` behavior)
    for idx, ch in enumerate(value):
        if ch == "#" and (idx == 0 or value[idx - 1].isspace()):
            return value[:idx].rstrip()
    return value


def load_dotenv(env_path: Optional[Path] = None) -> None:
    """Loads key=value pairs from backend/.env without overriding existing env vars."""
    path = env_path or (Path(__file__).resolve().parent.parent / ".env")
    if not path.is_file():
        return
    try:
        for raw_line in path.read_text(encoding="utf-8").splitlines():
            line = raw_line.strip()
            if not line or line.startswith("#") or "=" not in line:
                continue
            if line.startswith("export "):
                line = line[7:].strip()
            key, raw_value = line.split("=", 1)
            key = key.strip()
            value = _parse_dotenv_value(raw_value)
            if key:
                os.environ.setdefault(key, value)
    except OSError:
        pass


def normalize_llm_base_url(url: str) -> str:
    """Normalizes Azure AI Foundry project/resource URLs or base URLs to a chat/completions endpoint."""
    cleaned = url.strip().rstrip("/")
    if not cleaned:
        return cleaned
    if cleaned.endswith("/chat/completions") or "/chat/completions?" in cleaned:
        return cleaned
    if cleaned.endswith("/openai/v1") or cleaned.endswith("/v1"):
        return f"{cleaned}/chat/completions"
    if "services.ai.azure.com" in cleaned:
        return f"{cleaned}/openai/v1/chat/completions"
    return cleaned


def _parse_reasoning_effort(raw: Optional[str]) -> Optional[str]:
    if raw is None:
        return None
    cleaned = str(raw).strip().lower()
    if not cleaned or cleaned in ("none", "off", "false", "default"):
        return None
    return cleaned


@dataclass
class Settings:
    # Storage paths
    data_dir: Path = field(
        default_factory=lambda: Path(os.getenv("AQUATRACK_DATA_DIR", "./data"))
    )
    db_path: Path = field(init=False)
    images_dir: Path = field(init=False)
    quarantined_dir: Path = field(init=False)

    # Runtime, security & operational limits
    api_key: str = field(
        default_factory=lambda: os.getenv("AQUATRACK_API_KEY", "").strip()
    )
    log_level: str = field(
        default_factory=lambda: os.getenv("AQUATRACK_LOG_LEVEL", "INFO").upper()
    )
    max_upload_bytes: int = field(
        default_factory=lambda: int(os.getenv("AQUATRACK_MAX_UPLOAD_BYTES", str(15 * 1024 * 1024)))
    )
    quarantine_keep_count: int = field(
        default_factory=lambda: int(os.getenv("AQUATRACK_QUARANTINE_KEEP", "20"))
    )

    # Vision LLM settings (Azure AI Foundry, OpenAI, or DashScope Qwen-VL compatible endpoint)
    llm_api_key: str = field(
        default_factory=lambda: os.getenv("LLM_API_KEY") or os.getenv("OPENAI_API_KEY", "")
    )
    llm_base_url: str = field(
        default_factory=lambda: os.getenv(
            "LLM_BASE_URL",
            "https://api.openai.com/v1/chat/completions",
        )
    )
    llm_model: str = field(
        default_factory=lambda: os.getenv("LLM_MODEL", "gpt-6.1-terra")
    )
    llm_max_completion_tokens: int = field(
        default_factory=lambda: int(os.getenv("LLM_MAX_COMPLETION_TOKENS", "4096"))
    )
    llm_reasoning_effort: Optional[str] = field(
        default_factory=lambda: _parse_reasoning_effort(
            os.getenv("LLM_REASONING_EFFORT", "medium")
        )
    )
    llm_image_detail: str = field(
        default_factory=lambda: os.getenv("LLM_IMAGE_DETAIL", "high")
    )
    llm_timeout_seconds: float = field(
        default_factory=lambda: float(os.getenv("LLM_TIMEOUT_SECONDS", "18.0"))
    )
    llm_total_budget_seconds: float = field(
        default_factory=lambda: float(os.getenv("LLM_TOTAL_BUDGET_SECONDS", "45.0"))
    )
    llm_transient_retries: int = field(
        default_factory=lambda: max(0, int(os.getenv("LLM_TRANSIENT_RETRIES", "1")))
    )

    # Default daily usage alert threshold (used to seed initial DB calibration row)
    default_daily_threshold_m3: float = field(
        default_factory=lambda: float(os.getenv("DEFAULT_DAILY_THRESHOLD_M3", "4.5"))
    )

    # Default asymmetric NeoPixel indices (avoids direct specular ring reflection on Sensus 820 glass)
    default_active_leds: List[int] = field(
        default_factory=lambda: [1, 2, 3, 12, 13, 14]
    )
    default_led_brightness: float = 0.22

    def default_calibration_overrides(self) -> Dict[str, Any]:
        return {
            "daily_threshold_m3": self.default_daily_threshold_m3,
            "active_led_indices": list(self.default_active_leds),
            "led_brightness": self.default_led_brightness,
        }

    def __post_init__(self) -> None:
        self.llm_base_url = normalize_llm_base_url(self.llm_base_url)
        self.llm_reasoning_effort = _parse_reasoning_effort(self.llm_reasoning_effort)
        min_tokens = {None: 0, "minimal": 0, "low": 2048}.get(self.llm_reasoning_effort, 4096)
        if self.llm_max_completion_tokens < min_tokens:
            logger.warning(
                "LLM_MAX_COMPLETION_TOKENS=%d is too small for LLM_REASONING_EFFORT=%s: hidden "
                "reasoning can use the whole budget and return empty readings. Use at least %d.",
                self.llm_max_completion_tokens,
                self.llm_reasoning_effort,
                min_tokens,
            )
        self.data_dir.mkdir(parents=True, exist_ok=True)
        self.db_path = self.data_dir / "aquatrack.db"
        self.images_dir = self.data_dir / "images"
        self.images_dir.mkdir(parents=True, exist_ok=True)
        self.quarantined_dir = self.images_dir / "quarantined"
        self.quarantined_dir.mkdir(parents=True, exist_ok=True)
