"""Adds up the objects of each place of each position, and finds the largest of them (`docs/BOT.md`, 23).

Torch does this one operation after the other, each time through all objects of a batch: 90,000 rows, of which 13,000
are different. Here each position is finished while it is still near the processor. The results are the same.
"""

from __future__ import annotations

from typing import Any

import numba
import numpy as np
import torch

#: Each has its own copy of the gradient, so that more aren't always faster.
PIECES = 4


@numba.njit(cache=True, fastmath=True)
def _add(to, x, n):  # type: ignore[no-untyped-def]
    for k in range(len(to)):
        to[k] += x[k] * n


@numba.njit(cache=True, fastmath=True)
def _larger(most, x):  # type: ignore[no-untyped-def]
    for k in range(len(most)):
        most[k] = max(most[k], x[k])


@numba.njit(cache=True, fastmath=True)
def _give(to, left, x, most):  # type: ignore[no-untyped-def]
    """The gradient of a largest number goes to the first that is as large, and then there is none left."""
    for k in range(len(to)):
        gets = left[k] if x[k] == most[k] else np.float32(0)
        to[k] += gets
        left[k] -= gets


@numba.njit(parallel=True, cache=True, fastmath=True)
def _forward(x, row, group, count, first, before, out):  # type: ignore[no-untyped-def]
    steps, w = len(first) - 1, x.shape[1]
    for p in numba.prange(PIECES):
        for s in range(steps * p // PIECES, steps * (p + 1) // PIECES):
            to = out[s, before:]
            to[:] = 0
            for i in range(first[s], first[s + 1]):
                at = group[i] * 2 * w
                _add(to[at : at + w], x[row[i]], count[i])
                _larger(to[at + w : at + 2 * w], x[row[i]])


@numba.njit(parallel=True, cache=True, fastmath=True)
def _backward(g, x, row, group, count, first, before, out, back):  # type: ignore[no-untyped-def]
    steps, w = len(first) - 1, x.shape[1]
    for p in numba.prange(PIECES):
        mine = back[p]
        for s in range(steps * p // PIECES, steps * (p + 1) // PIECES):
            left = g[s, before:].copy()
            for i in range(first[s], first[s + 1]):
                at, r = group[i] * 2 * w, row[i]
                _add(mine[r], left[at : at + w], count[i])
                largest = slice(at + w, at + 2 * w)
                _give(mine[r], left[largest], x[r], out[s, before:][largest])


class Pool(torch.autograd.Function):
    """`about`, and behind it for each group the sum of its objects, then the largest of each number.

    `x` are the distinct objects, none of them below 0, and `row` says which one each object is."""

    @staticmethod
    def forward(
        ctx: Any, x: torch.Tensor, about: torch.Tensor, row: torch.Tensor, group: torch.Tensor,
        count: torch.Tensor, first: torch.Tensor, groups: int,
    ) -> torch.Tensor:  # fmt: skip
        before = about.shape[1]
        out = torch.empty(len(about), before + groups * 2 * x.shape[1])
        out[:, :before] = about
        ctx.lists = [t.numpy() for t in (row, group, count, first)]
        _forward(x.detach().numpy(), *ctx.lists, before, out.numpy())
        ctx.save_for_backward(x, out)
        ctx.before = before
        return out

    @staticmethod
    def backward(ctx: Any, gradient: torch.Tensor) -> tuple[torch.Tensor | None, ...]:
        x, out = ctx.saved_tensors
        back = np.zeros((PIECES, *x.shape), np.float32)
        g = gradient.contiguous().numpy()
        x, out = x.detach().numpy(), out.detach().numpy()
        _backward(g, x, *ctx.lists, ctx.before, out, back)
        return torch.from_numpy(back).sum(0), None, None, None, None, None, None


@numba.njit(cache=True)
def backwards(value, result, trajectory, trace):  # type: ignore[no-untyped-def]
    """For each step, how much better it went than expected: `train.expected`."""
    better, last = np.zeros(len(value)), 0.0
    for i in range(len(value) - 1, -1, -1):
        if i + 1 == len(value) or trajectory[i + 1] != trajectory[i]:
            last = result[i] - value[i]
        else:
            last = value[i + 1] - value[i] + trace * last
        better[i] = last
    return better
