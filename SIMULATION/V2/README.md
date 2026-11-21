# Zane vs Charo — version 2 simulation

Independent output directory for the current `CD01_The Unrivaled_2` and `CD02_The Unbound_2` lists. The version-1 simulator and reports are preserved.

Read [the Thai report](REPORT_TH.md), [HTML report](REPORT_TH.html), [selected turn-by-turn replays](REPLAYS_TH.md), [rule review](rules_review.md) and [exact policy notes](ENGINE_NOTES.md). Per-game outputs and frozen sources are in `results/`.

```powershell
python -m unittest discover -s SIMULATION/V2 -p "test_*.py" -v
python SIMULATION/V2/run_experiment.py
python SIMULATION/V2/build_report.py
python SIMULATION/V2/validate_results.py
```

The engine manually implements a frozen interpretation of the printed cards. Changing the Markdown sources requires synchronizing the engine and tests; source hashes alone do not guarantee faithful implementation. Results describe heuristic agents, not human enjoyment, learning difficulty or optimal play.

Baseline assumptions: Zane Ultimate cost25, 18 Normal +12 Critical for each player, Energy Tribute pays Energy3, permanent Payback after Grit3, first player's mandatory skipped attack counts toward Grit on the following own Start, no Grit at the first own Start. Reflect baseline is fixed Normal damage (half received rounded up, then opposing DEF); alternate damage interpretations are measured separately. See `rules_review.md` and the generated report.

Simulation uses the Python standard library. Report figures optionally use matplotlib. Selected replays, per-game raw data, source snapshots and checksums are in `results/`.
