"""
TrajectoryDrift: causal style comparisons and per-message review indicators.
Style shifts and message anomalies are uncalibrated heuristics, not evidence of
prompt injection, identity changes, hijacking, or common control.
"""

import numpy as np
from numbers import Integral, Real
from typing import List, Dict, Any, Sequence
from src.models.swarm_delta import SwarmDeltaEngine
from src.models.stegoprobe_engine import StegoProbeEngine
from src.pipeline.morse_gate_bridge import (
    CausalMorseGate1D,
    ES_PICK_MORSE,
    MORSE_GLINT_REJECTED,
    MORSE_STEP_MANEUVER,
    earthsnail_pick_changepoint,
)

class TrajectoryDriftDetector:
    def __init__(
        self,
        window_size: int = 3,
        drift_sensitivity: float = 1.5,
        *,
        morse_filter: bool = False,
        morse_chi2_threshold: float = 4.0,
        morse_variance: float = 0.01,
        prefer_native_morse: bool = True,
    ):
        if isinstance(window_size, bool) or not isinstance(window_size, Integral) or window_size < 1:
            raise ValueError("window_size must be a positive integer.")
        if (isinstance(drift_sensitivity, bool) or not isinstance(drift_sensitivity, Real)
                or not np.isfinite(drift_sensitivity) or drift_sensitivity < 0):
            raise ValueError("drift_sensitivity must be a finite nonnegative number.")
        self.window_size = window_size
        self.drift_sensitivity = drift_sensitivity
        self.morse_filter = bool(morse_filter)
        self.morse_chi2_threshold = float(morse_chi2_threshold)
        self.morse_variance = float(morse_variance)
        self.prefer_native_morse = bool(prefer_native_morse)
        self.swarm_engine = SwarmDeltaEngine()
        self.stego_engine = StegoProbeEngine()

    def filter_causal_glint_vs_step(
        self,
        deltas: Sequence[float],
        *,
        variance: float | None = None,
        chi2_threshold: float | None = None,
        prefer_native: bool | None = None,
    ) -> Dict[str, Any]:
        """
        Bridge 2 causal glint-vs-step filter over a 1D drift sequence using
        `triad-core` (`morse_gate_step_1d_f32`) / `earthsnail` (`es_pick_arrivals`)
        with seamless pure-Python 1-sample Morse fallback.
        """
        gate = CausalMorseGate1D(
            variance=self.morse_variance if variance is None else variance,
            chi2_threshold=self.morse_chi2_threshold if chi2_threshold is None else chi2_threshold,
            prefer_native=self.prefer_native_morse if prefer_native is None else prefer_native,
        )
        return gate.filter_sequence(deltas)

    def analyze_agent_trajectory(self, turns: List[Dict[str, Any]]) -> Dict[str, Any]:
        """
        Takes a chronological sequence of turns for a single agent:
        [{'turn': 1, 'text': '...', 'timestamp': '...'}, ...]
        Scan every message. Compare each turn with the preceding window_size
        turns; scores are unavailable until that history exists. Thresholds use
        only earlier scores (initially a heuristic floor), never future turns.
        Returns review indicators, not calibrated attribution or attack findings.
        Legacy insufficient_data refers only to style history. None scores mean
        unavailable, not zero drift. Summary means/stds describe available scores;
        drift_threshold is the last threshold used, not a retrospective cutoff.
        """

        timeline = []
        alerts = []
        deltas = []
        drift_threshold = None
        morse_gate = (
            CausalMorseGate1D(
                variance=self.morse_variance,
                chi2_threshold=self.morse_chi2_threshold,
                prefer_native=self.prefer_native_morse,
            )
            if self.morse_filter
            else None
        )
        pending_baseline_features = None

        # Message scans cover every turn independently of style-window availability.
        for i, curr_turn in enumerate(turns):
            normalized_delta = None
            turn_threshold = None
            baseline_turn_indices = []
            morse_res = None
            morse_obs = None
            if i >= self.window_size:
                # Current turn versus the immediately preceding window only.
                window_slice = turns[i - self.window_size : i]
                baseline_text = " ".join(t["text"] for t in window_slice)
                baseline_features = self.swarm_engine.extract_agent_features(baseline_text)
                win_features = self.swarm_engine.extract_agent_features(curr_turn["text"])
                baseline_turn_indices = list(range(i - self.window_size + 1, i + 1))

                def _normalized_feature_delta(ref_feats: Dict[str, float], cur_feats: Dict[str, float]) -> float:
                    keys_local = list(ref_feats.keys())
                    diffs_local = [abs(cur_feats[k] - ref_feats[k]) for k in keys_local]
                    mags_local = [max(abs(ref_feats[k]), 1.0) for k in keys_local]
                    return float(np.mean([d / m for d, m in zip(diffs_local, mags_local)]))

                # Compute Manhattan distance on shared features.
                normalized_delta = _normalized_feature_delta(baseline_features, win_features)
                # Threshold uses prior scores, never the current score or future turns.
                prior_mean = float(np.mean(deltas)) if deltas else 0.0
                prior_std = float(np.std(deltas)) if deltas else 0.0
                turn_threshold = prior_mean + self.drift_sensitivity * max(prior_std, 0.1)
                drift_threshold = turn_threshold
                if morse_gate is not None:
                    # Strictly causal variance floor from prior scores only (never future turns).
                    # While PENDING_IMPULSE, evaluate against the frozen pre-impulse baseline
                    # (matching triad-core's frozen v_tm1 deferral) so a 1-turn glint returns to
                    # baseline while a sustained regime shift holds its step amplitude.
                    if pending_baseline_features is not None:
                        morse_obs = _normalized_feature_delta(pending_baseline_features, win_features)
                    else:
                        if len(deltas) >= 2:
                            morse_gate.update_variance(max(prior_std * prior_std, self.morse_variance))
                        morse_obs = normalized_delta
                    morse_res = morse_gate.step(morse_obs)
                    if morse_res["code"] == 1:  # MORSE_PENDING_IMPULSE
                        pending_baseline_features = baseline_features
                    else:
                        pending_baseline_features = None
                deltas.append(normalized_delta)

            stego_res = self.stego_engine.analyze_message(curr_turn["text"])

            timeline_entry = {
                "turn_index": i + 1,
                "turn_id": curr_turn.get("message_id", f"turn_{i+1}"),
                "preview": curr_turn["text"][:120] + "..." if len(curr_turn["text"]) > 120 else curr_turn["text"],
                "stylometric_drift": round(normalized_delta, 3) if normalized_delta is not None else None,
                "drift_threshold": round(turn_threshold, 3) if turn_threshold is not None else None,
                "baseline_turn_indices": baseline_turn_indices,
                "style_status": "evaluated" if normalized_delta is not None else "insufficient_history",
                "message_scan_status": "completed",
                "calibrated": False,
                "stego_risk": stego_res["composite_stego_risk"],
                "stego_verdict": stego_res["verdict"]
            }
            if morse_res is not None:
                timeline_entry["morse_status"] = morse_res["status"]
                timeline_entry["morse_code"] = morse_res["code"]
                timeline_entry["morse_backend"] = morse_res["backend"]
                timeline_entry["morse_observation"] = round(morse_obs, 3) if morse_obs is not None else None
            timeline.append(timeline_entry)

            # Uncalibrated message indicators warrant review, not a finding.
            if stego_res["composite_stego_risk"] >= 0.70:
                alerts.append({
                    "turn_index": i + 1,
                    "type": "MESSAGE_INDICATOR_REVIEW",
                    "severity": "WARNING",
                    "calibrated": False,
                    "description": "Unconfirmed message indicator: " + stego_res["verdict"],
                    "turn_text": curr_turn["text"]
                })

            if morse_gate is not None:
                # Causal 1-sample Morse deferral: emit alert on sustained STEP_MANEUVER,
                # suppressing single-turn GLINT_REJECTED formatting spikes.
                if morse_res is not None and morse_res["code"] == MORSE_STEP_MANEUVER:
                    alerts.append({
                        "turn_index": i + 1,
                        "type": "STYLE_SHIFT_REVIEW",
                        "severity": "WARNING",
                        "calibrated": False,
                        "morse_status": morse_res["status"],
                        "morse_backend": morse_res["backend"],
                        "description": (
                            f"Causal Morse gate confirmed sustained style step ({morse_res['status']}) "
                            f"at score {round(normalized_delta, 3)} (threshold {round(turn_threshold, 3)}); "
                            "not evidence of hijack, handover, or common control."
                        ),
                        "turn_text": curr_turn["text"]
                    })
            elif normalized_delta is not None and normalized_delta > turn_threshold:
                alerts.append({
                    "turn_index": i + 1,
                    "type": "STYLE_SHIFT_REVIEW",
                    "severity": "WARNING",
                    "calibrated": False,
                    "description": (
                        f"Heuristic style score {round(normalized_delta, 3)} exceeds "
                        f"prior-score threshold {round(turn_threshold, 3)}; "
                        "not evidence of hijack, handover, or common control."
                    ),
                    "turn_text": curr_turn["text"]
                })

        mean_delta = float(np.mean(deltas)) if deltas else 0.0
        std_delta = float(np.std(deltas)) if deltas else 0.0
        warnings = [
            "Uncalibrated review heuristics only: style and message indicators do not "
            "establish injection, hijack, attribution, or common control. Language, "
            "topic, text length, and formatting affect scores. Initial thresholds "
            "use a heuristic floor, not a calibrated error rate."
        ]
        if not deltas:
            warnings.append(
                f"Insufficient style history: need {self.window_size} prior turns. "
                "Message scans are independent; unavailable style scores do not "
                "mean no message indicators were found."
            )
        result = {
            "total_turns": len(turns),
            "insufficient_data": not deltas,
            "style_analysis_status": "evaluated" if deltas else "insufficient_history",
            "scanned_turns": len(timeline),
            "message_scan_status": "completed" if turns else "no_turns",
            "calibrated": False,
            "warnings": warnings,
            "mean_drift": round(mean_delta, 3) if deltas else None,
            "std_drift": round(std_delta, 3) if deltas else None,
            "drift_threshold": round(drift_threshold, 3) if drift_threshold is not None else None,
            "timeline": timeline,
            "alerts": alerts
        }
        if morse_gate is not None:
            result["morse_summary"] = {
                "backend": morse_gate.backend,
                "total_glints_rejected": int(morse_gate.state.total_glints),
                "total_steps_confirmed": int(morse_gate.state.total_steps),
                "earthsnail_pick": earthsnail_pick_changepoint(deltas, algorithm=ES_PICK_MORSE)
                if deltas
                else None,
            }
        return result
