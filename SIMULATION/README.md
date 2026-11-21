# Destined Duel — reproducible week-1 simulation

This directory contains an explicitly bounded, heuristic simulation of the current CD01–CD03 starter lists. It is not human playtest evidence or an optimal-play solver. No proposed redesign or Raise/Fold system is included.

Start with [the Thai report](REPORT_TH.md) or [the HTML report](REPORT_TH.html). [Selected replays](REPLAYS_TH.md), [methodology](methodology.md), [rule audit](rules_audit.md) and [independent calculations](analysis_notes.md) accompany it. Raw outputs are in `results/`.

Run from the repository root with Python 3.13 (standard library only):

```powershell
python -m unittest discover -s SIMULATION -p "test_*.py" -v
python SIMULATION/run_experiment.py
python SIMULATION/build_report.py
```

Results, rule assumptions, policy limitations, source hashes, seeds and full selected replays are supplied alongside the Thai report. Game length is measured in alternating player turns, never inferred minutes. Generated CSV/JSON records contain simulated games only.

The engine is a manual transcription, not a parser for Thai card text. Future card/rule edits require corresponding engine and test updates before rerunning. Source hashes record provenance; they do not prove translation fidelity.

The simulation and tests use the Python standard library. Chart generation optionally uses matplotlib; without it the report tables remain available. The full suite contains 34,200 games. `quick_results/` is an ignored development smoke run, not the report dataset.
