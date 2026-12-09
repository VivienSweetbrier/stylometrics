# SPDX-License-Identifier: AGPL-3.0-or-later
"""
BRIDGE 2 CAUSAL GLINT-VS-STEP MORSE FILTER HOOK (`src.pipeline.morse_gate_bridge`)
Bridge 2 (DarkSnail `triad-core` / `earthsnail` CC0-1.0 -> `stylometrics` AGPL-3.0-or-later)

Provides optional zero-dependency `ctypes` hooks into:
  1. `triad-core`'s 1D 3-point discrete Morse causal deferral gate (`morse_gate_step_1d_f32`
     over the exact 64-byte `TriadMorseState` struct when `TRIAD_CORE_LIB` is set),
  2. `earthsnail`'s phase/onset picker (`es_pick_arrivals` with `ES_PICK_MORSE = 4` /
     `ES_PICK_AIC = 3` when `EARTHSNAIL_LIB` is set),
  3. Seamless pure-Python 1-sample causal Morse fallback (`CausalMorseGate1D`) reproducing
     exact `triad-core` 3-point discrete Morse semantics (`NOMINAL`, `PENDING_IMPULSE`,
     `STEP_MANEUVER`, `GLINT_REJECTED`) with zero lookahead.
"""

from __future__ import annotations

import ctypes
import math
import os
import statistics
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional, Sequence

MORSE_NOMINAL = 0
MORSE_PENDING_IMPULSE = 1
MORSE_STEP_MANEUVER = 2
MORSE_GLINT_REJECTED = 3

MORSE_STATUS_LABELS: Dict[int, str] = {
    MORSE_NOMINAL: "NOMINAL",
    MORSE_PENDING_IMPULSE: "PENDING_IMPULSE",
    MORSE_STEP_MANEUVER: "STEP_MANEUVER",
    MORSE_GLINT_REJECTED: "GLINT_REJECTED",
}

ES_PICK_AIC = 3
ES_PICK_MORSE = 4


class TriadMorseState(ctypes.Structure):
    """Exact 64-byte C-ABI layout matching `triad_core.h` `TriadMorseState`."""

    _fields_ = [
        ("v_curr", ctypes.c_float),
        ("v_prev1", ctypes.c_float),
        ("v_prev2", ctypes.c_float),
        ("pending_v", ctypes.c_float),
        ("variance", ctypes.c_float),
        ("chi2_threshold", ctypes.c_float),
        ("tau_ref_ns", ctypes.c_uint64),
        ("pending_dt_ns", ctypes.c_uint64),
        ("pending_nis", ctypes.c_float),
        ("gate_status", ctypes.c_int32),
        ("total_glints", ctypes.c_uint32),
        ("total_steps", ctypes.c_uint32),
        ("initialized", ctypes.c_uint32),
        ("_pad", ctypes.c_uint8 * 4),
    ]


assert ctypes.sizeof(TriadMorseState) == 64

_NORMAL_DIST = statistics.NormalDist()
_TRIAD_OVERRIDE_FN: Optional[Callable[[Any, float, int], int]] = None
_EARTHSNAIL_OVERRIDE_FN: Optional[Callable[..., int]] = None


def set_morse_native_overrides(
    *,
    triad_step_fn: Optional[Callable[[Any, float, int], int]] = None,
    earthsnail_pick_fn: Optional[Callable[..., int]] = None,
) -> None:
    """Install/clear optional test overrides for `triad-core` and `earthsnail` C-ABI hooks."""
    global _TRIAD_OVERRIDE_FN, _EARTHSNAIL_OVERRIDE_FN
    _TRIAD_OVERRIDE_FN = triad_step_fn
    _EARTHSNAIL_OVERRIDE_FN = earthsnail_pick_fn


def _load_triad_morse_step_fn() -> Optional[Callable[[Any, float, int], int]]:
    if _TRIAD_OVERRIDE_FN is not None:
        return _TRIAD_OVERRIDE_FN
    lib_path = os.environ.get("TRIAD_CORE_LIB", "").strip()
    if not lib_path or not Path(lib_path).exists():
        return None
    try:
        lib = ctypes.CDLL(lib_path)
        fn = getattr(lib, "morse_gate_step_1d_f32", None)
        if fn is None:
            return None
        fn.argtypes = [ctypes.POINTER(TriadMorseState), ctypes.c_float, ctypes.c_uint64]
        fn.restype = ctypes.c_int32
        return fn
    except OSError:
        return None


def _load_earthsnail_pick_fn() -> Optional[Callable[..., int]]:
    if _EARTHSNAIL_OVERRIDE_FN is not None:
        return _EARTHSNAIL_OVERRIDE_FN
    lib_path = os.environ.get("EARTHSNAIL_LIB", "").strip()
    if not lib_path or not Path(lib_path).exists():
        return None
    try:
        lib = ctypes.CDLL(lib_path)
        fn = getattr(lib, "es_pick_arrivals", None)
        if fn is None:
            return None
        fn.argtypes = [
            ctypes.POINTER(ctypes.c_double),
            ctypes.c_size_t,
            ctypes.c_double,
            ctypes.c_uint32,
            ctypes.c_double,
            ctypes.c_double,
            ctypes.c_double,
            ctypes.POINTER(ctypes.c_int64),
            ctypes.POINTER(ctypes.c_double),
            ctypes.POINTER(ctypes.c_double),
        ]
        fn.restype = ctypes.c_int32
        return fn
    except OSError:
        return None


def earthsnail_pick_changepoint(
    series: Sequence[float],
    *,
    algorithm: int = ES_PICK_MORSE,
    sampling_rate_hz: float = 1.0,
    param1: float = 1.0,
    param2: float = 3.0,
    param3: float = 3.5,
) -> Optional[Dict[str, Any]]:
    """
    Optional Bridge 2 hook into `earthsnail` `es_pick_arrivals` (`ES_PICK_MORSE` / `ES_PICK_AIC`).
    Returns `None` when `EARTHSNAIL_LIB` is unavailable.
    """
    fn = _load_earthsnail_pick_fn()
    if fn is None or not series:
        return None
    n = len(series)
    arr = (ctypes.c_double * n)(*(float(x) for x in series))
    pick_idx = ctypes.c_int64(-1)
    peak_metric = ctypes.c_double(0.0)
    rc = int(
        fn(
            arr,
            ctypes.c_size_t(n),
            ctypes.c_double(float(sampling_rate_hz)),
            ctypes.c_uint32(int(algorithm)),
            ctypes.c_double(float(param1)),
            ctypes.c_double(float(param2)),
            ctypes.c_double(float(param3)),
            ctypes.byref(pick_idx),
            ctypes.byref(peak_metric),
            None,
        )
    )
    if rc != 0:
        return None
    return {
        "backend": "earthsnail_es_pick_arrivals",
        "algorithm": int(algorithm),
        "pick_index": int(pick_idx.value),
        "peak_metric": float(peak_metric.value),
    }


def _py_morse_gate_step_1d(
    state: TriadMorseState,
    observation: float,
    delta_t_ns: int,
) -> int:
    """
    Exact pure-Python 1-sample causal discrete Morse deferral gate mirroring
    `triad-core` `morse_gate_step_1d_f32`.
    """
    if not math.isfinite(observation):
        return -1
    v = float(observation)

    if state.initialized == 0:
        state.v_curr = v
        state.v_prev1 = v
        state.v_prev2 = v
        state.initialized = 1
        state.gate_status = MORSE_NOMINAL
        return MORSE_NOMINAL

    if state.gate_status == MORSE_PENDING_IMPULSE:
        v_tm1 = float(state.v_curr)
        v_t = float(state.pending_v)
        v_tp1 = v

        delta_minus = v_t - v_tm1
        delta_plus = v_t - v_tp1
        i_morse = delta_minus * delta_plus

        return_diff = abs(v_tp1 - v_tm1)
        step_diff = abs(v_tp1 - v_t)
        sigma = math.sqrt(max(float(state.variance), 1e-12))
        eps = 0.01 * sigma
        same_dir = (v_tp1 - v_tm1) * delta_minus > 0.0

        if i_morse > 0.0 and (return_diff <= eps or (not same_dir) or return_diff < step_diff):
            state.gate_status = MORSE_GLINT_REJECTED
            state.total_glints += 1
            state.v_curr = v_tp1
            return MORSE_GLINT_REJECTED
        if same_dir and (step_diff <= eps or (return_diff > eps and step_diff <= return_diff)):
            state.gate_status = MORSE_STEP_MANEUVER
            state.total_steps += 1
            state.v_prev2 = v_tm1
            state.v_prev1 = v_t
            state.v_curr = v_tp1
            return MORSE_STEP_MANEUVER

        state.gate_status = MORSE_NOMINAL
        state.v_prev2 = state.v_prev1
        state.v_prev1 = state.pending_v
        state.v_curr = v
        return MORSE_NOMINAL

    diff = abs(v - float(state.v_curr))
    var_clamped = max(float(state.variance), 1e-12)
    nis = (diff * diff) / var_clamped

    tau_ref = int(state.tau_ref_ns) if int(state.tau_ref_ns) > 0 else 1_000_000_000
    dt_ratio = min(0.999, max(0.001, float(delta_t_ns) / float(tau_ref)))
    p_val = min(0.9999, max(0.0001, 1.0 - 0.5 * dt_ratio))
    phi_inv = _NORMAL_DIST.inv_cdf(p_val)
    phi_max = max(0.5, phi_inv)
    dynamic_thresh = float(state.chi2_threshold) * phi_max

    if nis > dynamic_thresh:
        state.gate_status = MORSE_PENDING_IMPULSE
        state.pending_v = v
        state.pending_dt_ns = int(delta_t_ns)
        state.pending_nis = nis
        return MORSE_PENDING_IMPULSE

    state.gate_status = MORSE_NOMINAL
    state.v_prev2 = state.v_prev1
    state.v_prev1 = state.v_curr
    state.v_curr = v
    return MORSE_NOMINAL


class CausalMorseGate1D:
    """
    Strictly causal 1-sample glint-vs-step filter backed by `triad-core` (`morse_gate_step_1d_f32`)
    when `TRIAD_CORE_LIB` is available, seamlessly falling back to the exact pure-Python
    3-point discrete Morse gate.
    """

    def __init__(
        self,
        *,
        variance: float = 0.01,
        chi2_threshold: float = 4.0,
        tau_ref_ns: int = 1_000_000_000,
        prefer_native: bool = True,
    ) -> None:
        self.state = TriadMorseState()
        self.state.variance = float(max(variance, 1e-6))
        self.state.chi2_threshold = float(max(chi2_threshold, 1e-3))
        self.state.tau_ref_ns = int(max(tau_ref_ns, 1))
        self._native_fn = _load_triad_morse_step_fn() if prefer_native else None
        self.backend = "triad_core_morse_1d" if self._native_fn is not None else "python_morse_fallback"

    def update_variance(self, variance: float) -> None:
        self.state.variance = float(max(variance, 1e-6))

    def step(self, observation: float, delta_t_ns: int = 1_000_000_000) -> Dict[str, Any]:
        if self._native_fn is not None:
            code = int(
                self._native_fn(
                    ctypes.byref(self.state),
                    ctypes.c_float(float(observation)),
                    ctypes.c_uint64(int(delta_t_ns)),
                )
            )
            if code < 0:
                code = _py_morse_gate_step_1d(self.state, observation, delta_t_ns)
        else:
            code = _py_morse_gate_step_1d(self.state, observation, delta_t_ns)

        return {
            "code": code,
            "status": MORSE_STATUS_LABELS.get(code, "ERROR"),
            "backend": self.backend,
            "total_glints": int(self.state.total_glints),
            "total_steps": int(self.state.total_steps),
        }

    def filter_sequence(
        self,
        observations: Sequence[float],
        delta_t_ns: int = 1_000_000_000,
    ) -> Dict[str, Any]:
        statuses: List[str] = []
        codes: List[int] = []
        glint_indices: List[int] = []
        step_indices: List[int] = []
        for idx, val in enumerate(observations):
            res = self.step(val, delta_t_ns=delta_t_ns)
            codes.append(res["code"])
            statuses.append(res["status"])
            if res["code"] == MORSE_GLINT_REJECTED:
                glint_indices.append(idx)
            elif res["code"] == MORSE_STEP_MANEUVER:
                step_indices.append(idx)

        es_pick = earthsnail_pick_changepoint(observations, algorithm=ES_PICK_MORSE)
        return {
            "backend": self.backend,
            "codes": codes,
            "statuses": statuses,
            "glint_indices": glint_indices,
            "step_indices": step_indices,
            "total_glints": int(self.state.total_glints),
            "total_steps": int(self.state.total_steps),
            "earthsnail_pick": es_pick,
        }
