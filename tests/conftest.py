import os
import sys
from pathlib import Path

# src 레이아웃 경로 + 결정론적 오프라인(LLM 키 제거)
ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))
os.chdir(ROOT)
os.environ.pop("ANTHROPIC_API_KEY", None)

TARGET_COMPANIES = [
    "삼성전자", "SK하이닉스", "드림텍",
    "KLA", "Lam Research", "Applied Materials", "Teradyne",
    "DISCO", "Advantest", "Tokyo Electron",
    "TSMC", "ASE", "SPIL",
]
