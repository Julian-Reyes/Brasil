# Performance Measurement Toolkit (`Tools/Perf/`)

Permanent, reproducible benchmarking tools for Project Brasil (Phase P1 / Step D1 in
`Docs/Performance/DevMachinePlan.md`).

All runs use the fixed camera viewpoints and beachfront drive defined in `viewpoints.json`, so
numbers stay directly comparable across commits, settings changes (D2-D5), and machines (M1 Mac
mini vs min-spec Windows PC).

## One-command benchmark

With Unreal Editor open on `L_Rio_Test_LeblonArpoador` (or `L_Rio_Test_Vidigal`):

```sh
Tools/GeoPipeline/.venv/bin/python Tools/Perf/benchmark.py --label baseline
```

Fast iteration check (2 s per viewpoint, skip drive):

```sh
Tools/GeoPipeline/.venv/bin/python Tools/Perf/benchmark.py --label test_change --quick
```

Temporary CVar override (automatically restored after the run):

```sh
Tools/GeoPipeline/.venv/bin/python Tools/Perf/benchmark.py --label vsm_check --cvar r.Shadow.Virtual.Enable=1
```

Outputs are saved under `Docs/Performance/results/<YYYY-MM-DD>_<HHMM>_<commit>_<label>.{json,md}`.

## Other tools

* **Dump active CVars:**
  ```sh
  Tools/GeoPipeline/.venv/bin/python Tools/Perf/cvars.py
  ```
* **Summarize any Unreal CSV profile:**
  ```sh
  python3 Tools/Perf/csv_summary.py --latest
  python3 Tools/Perf/csv_summary.py Saved/Profiling/CSV/Profile(...).csv
  ```
* **Compare two saved benchmark reports** (flags regressions > 5%):
  ```sh
  python3 Tools/Perf/compare.py Docs/Performance/results/A.json Docs/Performance/results/B.json
  ```
* **Live A/B CVar runner:**
  ```sh
  Tools/GeoPipeline/.venv/bin/python Tools/Perf/compare.py --ab \
    --a-label csm --a-cvar r.Shadow.Virtual.Enable=0 \
    --b-label vsm --b-cvar r.Shadow.Virtual.Enable=1 --quick
  ```

## Notes

* During PIE runs, `benchmark.py` temporarily sets `bThrottleCPUWhenNotForeground = False` so
  Unreal renders unthrottled while driven from the terminal, then restores the setting cleanly.
* For official before/after comparisons, close Chrome tabs and Ollama (they share the M1's 16 GB
  unified memory with Unreal's GPU). Each report records background RSS and swap automatically.
