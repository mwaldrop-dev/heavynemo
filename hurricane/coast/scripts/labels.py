"""The labels made by eye (labels/labels.csv): E empty ground, D wreckage or bare slab, gone = E or D not told apart, S standing, U cannot tell."""
import pandas as pd
from coast import HERE
def table(): return pd.read_csv(HERE + "labels/labels.csv", keep_default_na=False)
_t = table(); _k = lambda s, l: _t.id[(_t.set == s) & (_t.label == l)].str[:8].tolist()
K_GONE, K_STAND, H_GONE, H_STAND = _k("keaton", "gone"), _k("keaton", "S"), _k("horseshoe", "gone"), _k("horseshoe", "S")   # Horseshoe Beach: test only, never train
