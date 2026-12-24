"""Deep models: walk-forward (out-of-sample) and final training.
  python scripts/train_dl.py --wf [--seeds 3 --epochs 12 --steps 120]
  python scripts/train_dl.py --final
Each walk-forward year is cached in data/models/dl_wf/ so an interrupted run resumes."""
import argparse, json, sys, time
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
import pandas as pd
from ipa import config as C
from ipa.dl import dataset as DS, train as TR

if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--wf", action="store_true"); ap.add_argument("--final", action="store_true")
    ap.add_argument("--seeds", type=int, default=3); ap.add_argument("--epochs", type=int, default=12)
    ap.add_argument("--steps", type=int, default=120); ap.add_argument("--models", default="gru,tft")
    ap.add_argument("--first-year", type=int, default=2020)
    a = ap.parse_args()
    t0 = time.time()
    panel = pd.read_parquet(C.RAW / "panel.parquet"); feats = json.load(open(C.RAW / "features.json"))
    d = DS.build(panel, feats, TR.DEV)
    print("data", tuple(d.X.shape), TR.DEV, round(time.time() - t0), "s", flush=True)
    kw = dict(names=tuple(a.models.split(",")), seeds=tuple(range(a.seeds)), epochs=a.epochs, steps=a.steps)
    if a.wf:
        idx = pd.read_parquet(C.MODELS / "oos_preds.parquet").index
        oos = TR.walk_forward(d, index=idx, first_year=a.first_year, cache_dir=C.MODELS / "dl_wf", **kw)
        oos.to_parquet(C.MODELS / "oos_dl.parquet")
        print("walk-forward saved", oos.shape, round(time.time() - t0), "s")
    if a.final:
        lat = TR.train_final(d, out_dir=C.MODELS / "dl", **kw)
        lat.to_parquet(C.MODELS / "latest_dl.parquet")
        print("final saved", lat.shape, round(time.time() - t0), "s")
