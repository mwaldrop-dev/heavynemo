"""Decide whether a ranked search result is right, against exact float64 scores."""
import numpy as np

TOL = 2e-6


def judge(ids, sim, exact, k):
    """(right?, same order as NumPy?, largest score error).

    HeavyDB adds up float32 values, so tiles whose exact scores differ by less than TOL may swap places. Position by
    position, HeavyDB's tile must score the same as NumPy's within TOL, and the reported score must be right too.
    """
    ids, sim = np.asarray(ids), np.asarray(sim, dtype=np.float64)
    n = min(k, len(exact))
    if len(ids) != n or len(set(ids.tolist())) != n:
        return False, False, float("inf")
    order = np.argsort(-exact, kind="stable")[:n]
    err = float(np.abs(sim - exact[ids]).max())
    ok = err <= TOL and float(np.abs(exact[ids] - exact[order]).max()) <= TOL
    return bool(ok), bool(np.array_equal(ids, order)), err
