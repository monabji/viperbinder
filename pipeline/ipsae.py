"""ipSAE (Dunbrack 2025) on a Boltz PAE matrix.

For a chain pair A (rows) and B (columns), ipSAE(A->B) is the maximum over
residues i in A of the mean, over B residues with PAE(i,j) below the cutoff, of
1 / (1 + (PAE(i,j)/d0)^2). d0 follows the published length rule:

    d0 = 1.24 * (L - 15)^(1/3) - 1.8   for L >= 27
    d0 = 1.0                            for L < 27

where L is the number of residues in the scored partner with any sub-cutoff
PAE. The reported score is max(ipSAE(A->B), ipSAE(B->A)).
"""

from __future__ import annotations

import numpy as np


def _d0(n_res: int) -> float:
    if n_res < 27:
        return 1.0
    return 1.24 * (n_res - 15) ** (1 / 3) - 1.8


def _directional(block: np.ndarray, cutoff: float) -> float:
    mask = block < cutoff
    if not mask.any():
        return 0.0
    n_partner = int(mask.any(axis=0).sum())
    d0 = _d0(n_partner)
    weights = 1.0 / (1.0 + (block / d0) ** 2)
    best = 0.0
    for i in range(block.shape[0]):
        row = mask[i]
        if row.any():
            best = max(best, float(weights[i][row].mean()))
    return best


def ipsae(pae: np.ndarray, la: int, lb: int, cutoff: float = 10.0) -> float:
    if pae.ndim == 3:
        pae = pae[0]
    block = pae[:la, la : la + lb]
    return max(_directional(block, cutoff), _directional(block.T, cutoff))
