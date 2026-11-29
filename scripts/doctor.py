"""Thin wrapper: python scripts/doctor.py -> solidcraft_text_to_cad.doctor.main"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from solidcraft_text_to_cad.doctor import main

if __name__ == "__main__":
    raise SystemExit(main())
