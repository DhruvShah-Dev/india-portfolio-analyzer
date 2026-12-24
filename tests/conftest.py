import os, sys
from pathlib import Path
os.environ.setdefault("IPA_SKIP_TERMS", "1")
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
