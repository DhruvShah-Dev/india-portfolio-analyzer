import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from ipa.data import update_prices
from ipa.universe import refresh_universe

if __name__ == "__main__":
    refresh_universe()
    update_prices()
