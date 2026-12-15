# Dev-machine plan: make the M1 Mac mini a good place to keep building

Written 2026-12-15. Companion to `PerformancePlan.md` (the plan of record). Goal: the M1 Mac mini runs the test
areas smoothly enough to keep developing, **using only steps that are also part of the shipping plan**. No more
local-only hacks: every step below is a phase step from `PerformancePlan.md` (shown in brackets).

Why the M1 matters more than "just a dev box": its 8-core GPU sits roughly in the GTX 1050 Ti-1650 class, i.e. near
our **Low tier** GPU. If the hero beach holds Low-tier targets here, that is a good early sign for Brazil's real PCs
(it says nothing about DX11, drivers, 8 GB RAM or hard drives: those still need the Windows test PC).

## Where we start (measured 2026-12-15, hero beach, editor Play, 1080p)

* ~24 fps driving with a local-only render profile (`Config/UserEngine.ini`); 8-10 fps with the project defaults.
* GPU-bound (game thread ~7 ms). 5.2 M triangles, 3.6 M of them terrain, everything always loaded.
* Machine: 22 GB free disk, 10 GB swap in use with the editor open. Swap grows into free disk; at ~10 GB free the
  editor has failed before.

## Targets for the M1

| Metric | Now | Target | Stretch |
|---|---|---|---|
| Editor Play, hero beach, driving | ~24 fps | **>= 45 fps** | 60 fps |
| Standalone Game, same route | not measured | **>= 60 fps** | |
| Visible triangles (beach, from the road) | ~5 M | **<= 1.5 M** | <= 1 M |
| Editor RAM + swap | ~16 GB + 10 GB swap | swap <= 4 GB | |
| Free disk | 22 GB | **>= 60 GB** | |
| Import time, one test area | 10-30 min | <= 10 min | |

The project defaults themselves must reach these numbers. When this plan is done, `Config/UserEngine.ini` is deleted.

---

## Steps (one at a time, measure after each)

### D0. Free the machine (housekeeping, ~30 min)
* Find what fills the disk (GeoData build intermediates, `Saved/`, `Intermediate/`, old downloads, Xcode caches)
  and move bulky, regenerable data to an external drive. Target >= 60 GB free.
* Working rules: one Rio level open at a time; restart the editor after a big import (swap was 24 GB once today);
  close Chrome tabs while measuring.
* Exit: >= 60 GB free; swap <= 4 GB after a fresh editor start with the beach open.

### D1. Permanent measurement [P1]
* Move today's throwaway scripts (fps meter, CSV summary, cvar reader, A/B runner) from the session scratchpad into
  `Tools/Perf/` in the repo.
* A **fixed benchmark**: 6-8 fixed camera viewpoints along the beach and up to Vidigal, ~5 s each, plus a short
  drive. Same viewpoints every time, so results are comparable between builds and between the Mac and a PC.
* One command writes a report: fps (median and 1 % low), GPU/game/render ms, top GPU passes, triangle and draw
  counts, RAM/VRAM. Saved under `Docs/Performance/results/` with the date and git commit.
* Exit: today's state recorded as the baseline with one command.

### D2. Project renderer baseline: the Low tier becomes the default [P2]
Turn the project from Epic's high-end template into ours. This changes git-tracked config, so it applies to the
MacBook too (intended: the Low tier is the real game).
* Project level: hardware ray tracing off (the M1 can't use it anyway), mesh distance fields off (memory and
  import time), decide **Substrate off** (legacy materials: smaller GBuffer, cheaper shaders; costs one long
  shader recompile, ~30-60 min).
* Our own `Config/DefaultScalability.ini` (Low/Medium/High/Epic per §3 of the plan): Low = no Lumen, SSR, standard
  shadow maps with short distance, TAA + upscaling, height fog, no volumetric clouds.
* Test levels: replace volumetric clouds with a cheap sky (SkyAtmosphere + painted cloud dome).
* Exit: with `UserEngine.ini` deleted, Low >= today's 24 fps; check Medium/High still look right.
* Expected: about equal to today's numbers (the same features are off), but now real project settings, plus
  memory savings and faster shader builds from no ray tracing and no distance fields.

### D3. Adaptive terrain and separate collision [P3, the biggest single win]
* Pipeline (`rio_geo/terrain.py`): fine grid (~2 m) only inside road, stair and terrace corridors; ~5 m in
  built-up blocks; 10-20 m on open hillsides, beach sand and water edges. The DEM is 10 m, so coarse areas lose
  nothing real.
* **Separate, coarse collision mesh per terrain tile** (exported by the pipeline, set as the static mesh's complex
  collision). Then the render mesh no longer has to keep 100 % of its triangles in the Nanite fallback: the fallback
  can be a real low-detail mesh (what Low-tier PCs without Nanite will draw).
* Pipeline validation: fail the build if a terrain tile exceeds its triangle budget.
* Exit: beach terrain 3.6 M -> <= 0.6 M triangles; roads, stairs and terraces still sit cleanly (check spots such as
  Posto 9, the Vidigal stairs, Arpoador rocks, the Jardim de Alah canal and the Av. Niemeyer cliff road).
* Expected: the largest fps gain of the whole plan on the M1 (terrain is ~70 % of the triangles).

### D4. Streaming on [P4, the step that decides whether a whole city scales]
* Test areas: `always_loaded` -> false (all six are always loaded today); World Partition runtime grid ~256 m
  cells, loading range ~700 m.
* Generate HLODs (merged, simplified distant versions; the HLOD layer assets already exist).
* Skyline layer always loaded: Dois Irmaos, Pedra da Gavea, Morro do Cantagalo, the beachfront tower line,
  as low-poly versions (design rule: they stay visible from the whole beach).
* Height fog tuned to hide the transition.
* Exit: driving Leblon -> Arpoador at 200 km/h with no visible popping close up and no hitch > 100 ms;
  editor RAM down.

### D5. Buildings as a kit, instanced [P3, larger job]
* Today a whole tile's buildings are one mesh: the GPU can't skip hidden buildings and there are no distance
  versions. Move to per-building instances of a small facade/roof kit with LODs and box collision.
* This is a big pipeline change; worth doing before adding more districts, because every district inherits it.
* Exit: draw calls and triangles inside budget on the Copacabana level (the densest test area, 10,990 buildings).

### D6. Everyday working practices (no cost)
* Performance judgments from **Standalone Game** (or a packaged build), never from editor Play alone.
* Editor viewport: turn off Realtime when not looking at motion; Game View (G) when judging visuals.
* Keep `stat unit` / `stat fps` on while driving tests.

---

## Order and rough effort

| Step | Effort | Expected effect on the M1 |
|---|---|---|
| D0 housekeeping | 30 min | stability (no swap stalls), no fps change |
| D1 measurement | 1 session | none, but every later number becomes trustworthy |
| D2 renderer baseline | 1 session + shader recompile | ~same fps, real settings, less memory |
| D3 adaptive terrain + collision | 1-2 sessions + re-import | **largest gain** |
| D4 streaming | 1-2 sessions | big gain in large areas; decides whether the whole city scales |
| D5 building kit | several sessions | big gain in dense districts; a foundation for art |

Numbers in the "expected" column are estimates; each step's exit check replaces them with measurements.
