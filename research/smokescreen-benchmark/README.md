# Smokescreen Benchmark Suite (`synoptics-smokescreen-poc-v0.2`)

Reproducible 5-tier verification and calibration suite for `src/pipeline/block_quote_smokescreen.py` (`probabilistic_structural`).

## Contents
- `conformance_4corridor.json` — Frozen `32`-case multilingual conformance benchmark across 4 corridors (`US_Statutory`, `SV_ANIA_Spanish`, `CA_Bijural_EN_FR`, `AF_OHADA_Commonwealth`), balanced `16` positives vs `16` negatives.
- `sources/delaware_hb_aic_draft_2026.pdf` — Byte-pinned primary 36-page Delaware House Bill draft (`DLS : MJC : AF | 4801530178 | Draft: 06/02/2026 06:40 PM`, `SHA-256: 3fabaf1fb3c3ac4ee50592b87470b758b6a20af96eca7497dba09bc7b5c2361b`).
- `sources/delaware_hb_aic_draft_2026.txt` — Extracted UTF-8 text (`91,443` chars, `2,363` lines) with page markers.
- `run_benchmarks.py` — Deterministic runner executing Tiers 1–5 (`seed = 20261130`, `~43s` total walltime).
- `benchmark_results.json` — Latest SHA-256 signed benchmark output (`b508dbfe28020a0481d23352e3ce5573a4c395eb510567cd819a9f7a501dcb0a`).

## Reproduce Locally
```powershell
python -B -m pytest tests/test_block_quote_smokescreen.py -v
python -B research/smokescreen-benchmark/run_benchmarks.py
```
