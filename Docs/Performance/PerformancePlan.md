# Performance plan: a Rio open world that runs on Brazil's real PCs

Written 2026-12-15 (Mac mini session). This is the plan of record for performance. Every phase has a measurable
exit target; work through them in order, one at a time, and update the "Status" column as we go.

**Product context (user, 2026-12-15):** a commercial, paid, AAA-scope GTA-style game for the **Brazilian market**,
where many players have old, weak PCs. Visual target: **GTA San Andreas-level readability, modernised** (clean
shapes, good lighting, strong Rio identity), not photorealism. Development machine: M1 Mac mini (8-core GPU, 16 GB).

---

## 0. Principles (what makes this "not a band-aid")

1. **Budgets before content.** Every system and asset class gets a hard budget (ms, MB, triangles, draw calls).
   Content that breaks a budget does not go in, no matter how good it looks.
2. **Measure on the target, not on the dev machine.** The M1 is a dev box. Decisions are made from numbers on a
   **min-spec Windows PC**, in a **packaged build**, on a **fixed, repeatable route**. Editor numbers are hints only.
3. **Design for the low tier, scale up.** The Low preset is the real game; High/Epic are extras. Never the reverse
   (UE's defaults are the reverse: built for PS5/RTX).
4. **Automate it.** A perf capture runs on every significant change; budgets are checked by tools (pipeline
   validation + CI), not by memory.
5. **The pipeline is the biggest lever.** Most of today's cost came from data shape (oversampled terrain, merged
   meshes, no LODs, everything loaded). Fix it at the source (Tools/GeoPipeline), so every district inherits it.

### What we have today is a test setup, not a foundation

The 2026-12-15 changes (Nanite with a 100 % fallback, a local render profile in `Config/UserEngine.ini`) made the
beach drivable on the M1 (8-10 fps -> ~24 fps in the editor). They are **not** the shipping approach:

* On GPUs without Nanite support the *fallback mesh is what renders*. We set it to 100 % of the triangles (to keep
  collision exact), which is the worst case for old PCs. Shipping needs real LODs and separate, simple collision.
* The project config still carries template high-end defaults: hardware ray tracing, Lumen HWRT, Substrate at
  80 bytes/pixel, mesh distance fields for every mesh, DX12/SM6 default. Each costs memory or GPU time even when
  "turned down".

---

## 1. Target hardware (DECISION NEEDED FIRST)

### Market research (2026-12-15)

What we found (sources at the end of this section). **There is no public Brazil-only GPU breakdown**: Valve's
Steam Hardware Survey is global, so Brazil has to be inferred from retail and survey data.

* **PC is ~21 % of Brazilian players** (Pesquisa Game Brasil 2026: PC 21.1 %, consoles 24 %, mobile 44.1 %).
  Older PGB editions found **notebooks were the most-used computer type (54 %)**; no 2026 split was published.
* **Best-selling notebook in Brazil (Buscape, 2026): Lenovo IdeaPad 1i, Core i5-1235U, 8 GB RAM, integrated Intel
  Iris Xe.** Typical of the machines a large part of the audience actually owns.
* **Best-selling graphics cards on Mercado Livre: RX 580 8 GB** (cheap, often refurbished or cut-down "2048SP"
  variants that perform closer to an RX 570), RTX 3050 6 GB; newer lists show the RTX 5060 rising. Very old GT 730 /
  GT 610 cards still sell (office PCs getting a cheap upgrade).
* **Global Steam leaders** (RTX 3060 / RTX 5070, ~3.5-4 % each) describe the *wealthier* part of the market, not our floor.
* **Affordability:** minimum wage R$ 1,621/month (2026); the GECEX 852/2026 resolution raised import duties on PC
  parts in 2026 (reports disagree on how much it hits gaming GPUs). Upgrades are slow; old hardware stays in use.
* **Reference game:** GTA V / FiveM roleplay is hugely popular in Brazil. GTA V's minimum is a **GTX 660 2 GB /
  HD 7870, 8 GB RAM**. Matching "runs where GTA V runs" is the clearest commercial promise we can make.

### Tiers (proposal, updated with the research)

| Tier | Example hardware | Resolution / render scale | Target | Notes |
|---|---|---|---|---|
| **Very Low (integrated)** | Core i5-1235U-class notebook, **Iris Xe** / Radeon Vega 7-8, **8 GB shared RAM**, SSD | 540-720p internal + FSR to 1080p | 30 fps | The best-selling notebook in Brazil. **Recommended: in scope**, decided for real at the P3 gate |
| **Min spec (Low)** | 4-core CPU ~2014-2017 (i5 4th-7th gen / Ryzen 3 1200 / FX-8350), **8 GB RAM**, **GTX 1050 Ti / GTX 970 / RX 570-580 (incl. 2048SP)**, HDD or cheap SATA SSD, Windows 10 | 720p internal + FSR to 1080p | **30 fps locked**, 1 % lows >= 25 fps | Roughly GTA V-era hardware: "if GTA V runs, this runs" |
| **Recommended (Medium)** | GTX 1660 / RTX 3050 6 GB / RX 6600, 16 GB, SSD | 1080p, 67-100 % | 60 fps | Today's budget gaming PC in Brazil |
| **High** | RTX 3060 / RTX 5060 and up | 1080p-1440p | 60 fps+ | Optional extras (better shadows, TSR, more draw distance) |
| Dev reference | M1 Mac mini (8-core GPU, ~2.6 TFLOPS, 16 GB) | 1080p | proxy only | GPU roughly in the GTX 1050 Ti-1650 class: **a decent GPU proxy for Low**, not for DX11, drivers, 8 GB RAM or HDDs |

Sources: [PGB 2026 (Canaltech)](https://canaltech.com.br/hardware/pesquisa-game-brasil-2026-pc-gamer-vive-nova-era-de-ouro-no-pais/),
[best-selling notebooks (Buscape)](https://www.buscape.com.br/notebook/conteudo/notebooks-mais-vendidos),
[best-selling GPUs (Mercado Livre)](https://www.mercadolivre.com.br/mais-vendidos/MLB1658),
[Steam survey Nov 2026 (gaugedb)](https://gaugedb.com/insights/steam-hardware-survey),
[import duty increase (Adrenaline)](https://www.adrenaline.com.br/hardware/aumento-imposto-importacao-cpu-ram-gpu-moba/),
[minimum wage (Trading Economics)](https://tradingeconomics.com/brazil/minimum-wages),
[FiveM requirements](https://docs.fivem.net/docs/client-manual/system-requirements/),
[UE Windows RHI settings](https://dev.epicgames.com/documentation/en-us/unreal-engine/windows-settings-in-the-unreal-engine-project-settings).
Still to verify: UE 5.8's DX11/SM5 status in the official release notes (the editor still offers "DirectX 11 & 12 (SM5)";
Lumen dropped DX11 in 5.5, which doesn't matter because Low has no Lumen).

Consequences of this table (if accepted):

* **Windows is the shipping platform; DX11/SM5 must be a first-class path** for min spec. DX12/SM6 for Medium+.
  (Verify UE 5.8's current DX11 support status; Epic has been de-emphasising it. This is an engine risk, see §11.)
* **No feature in the Low tier may require Nanite, Lumen, virtual shadow maps, hardware ray tracing or mesh
  distance fields.** They can exist as High-tier extras only.
* **8 GB system RAM** means the game process must stay around **<= 4.5-5 GB** (Windows + background apps eat the rest).
* **HDD** means streaming must be designed for ~**50-80 MB/s with seek latency**, not SSD speeds.
* **Download size matters** (data caps, slower connections): target **<= 20 GB install**, small patches.

Action: buy or borrow **one min-spec Windows PC** (used GTX 1050-class + 8 GB + HDD is cheap) and, if the
integrated tier is in scope, one UHD 620 laptop. Without them, every number below is a guess.

---

## 2. Budgets (min spec, 30 fps = 33.3 ms frame)

### Frame time

| Thread / pass | Budget | How we measure |
|---|---|---|
| Game thread (gameplay, AI, physics sync, animation dispatch) | <= 12 ms | `stat unit`, Unreal Insights, CSV |
| Render thread (visibility, draw submission) | <= 12 ms | same |
| GPU total | <= 28 ms (leave 5 ms headroom) | `stat gpu` / CSV GPU stats on Windows |
| &nbsp;&nbsp;Base pass + prepass | <= 10 ms | |
| &nbsp;&nbsp;Shadows (sun) | <= 5 ms | |
| &nbsp;&nbsp;Lighting + AO + fog/sky | <= 6 ms | |
| &nbsp;&nbsp;Post (AA/upscale, tonemap, bloom) | <= 4 ms | |
| &nbsp;&nbsp;Translucency, water, particles, UI | <= 3 ms | |
| Hitches | no frame > 100 ms on the test route; streaming hitches = bugs | CSV hitch count |

### Scene

| Item | Min spec budget | Medium | Notes |
|---|---|---|---|
| Visible triangles (main view) | <= 1.0-1.5 M | <= 3 M | incl. characters and vehicles |
| Shadow-pass triangles | <= 0.5 M | <= 1.5 M | short shadow distance on Low |
| Draw calls (DX11) | <= 2,000 | <= 4,000 | instancing + merged HLOD cells |
| Unique materials on screen | <= 150 | <= 300 | master materials + instances |
| Dynamic lights affecting the view | sun + <= 8 local | <= 32 | night time: fake most lights with emissive + light functions |
| Pedestrians, full update | <= 20 | <= 50 | beyond that: cheap LOD crowds (§7) |
| Vehicles with full physics | <= 8 | <= 16 | AI cars beyond ~150 m: kinematic on splines |

### Memory and disk

| Item | Min spec budget |
|---|---|
| Process RAM | <= 4.5 GB |
| VRAM (4 GB cards: 1050 Ti / RX 570) | <= 3 GB total; texture pool <= 1.2 GB |
| Integrated (8 GB shared, Very Low) | process + GPU memory <= 4.5 GB together; texture pool <= 600 MB |
| Streaming bandwidth at top car speed | <= 30 MB/s sustained (HDD-safe) |
| Initial load to driving | <= 60 s on HDD |
| Install size | <= 20 GB |

---

## 3. Renderer baseline: our own scalability, low tier first

The current project config is UE's high-end template. Rework it once, early (cheap now, expensive later):

| Setting | Low (min spec) | Medium | High | Why |
|---|---|---|---|---|
| RHI | DX11 SM5 | DX12 SM6 | DX12 SM6 | widest compatibility at the bottom |
| Global illumination | none (skylight + baked vertex AO, §5) | Lumen off or cheapest; evaluate | Lumen software | Lumen is the single most expensive feature |
| Reflections | screen space (low) | SSR | Lumen reflections | |
| Shadows | cascaded shadow maps, 2 cascades, ~60-80 m | 3 cascades ~150 m + distance-field-free far shadows | VSM (only if it wins on Nanite content) | VSM lost to CSM on the M1 (12 vs 17.7 fps) |
| Geometry | LOD chains + HLOD (Nanite off) | LODs (Nanite optional) | Nanite | Nanite fallback = what Low renders |
| Anti-aliasing / upscaling | TAA or FXAA + **FSR** (works on any GPU) | TAA/TSR + FSR | TSR | upscaling is the cheapest big win for old GPUs |
| Sky / clouds | SkyAtmosphere or a painted sky dome; no volumetric clouds | same | volumetric clouds | clouds cost 6-7 ms on the M1 |
| Fog | height fog (cheap), used to hide the streaming edge | | | Rio humidity is a feature, not a hack |
| Post | tonemap + light bloom, no DOF, no motion blur | | | |
| Ray tracing / mesh distance fields | **off at project level** unless High needs them | | | they cost memory and build time everywhere |
| Material system | evaluate **Substrate off** (legacy) or its smallest GBuffer format | | | Substrate is set to 80 bytes/pixel today |

Deliverables: `Config/DefaultScalability.ini` with *our* Low/Medium/High/Epic, a settings menu that maps to them,
and an auto-detect that picks a tier on first launch.

---

## 4. World structure and streaming

1. **World Partition runtime streaming on** (test levels are "always loaded" today). Grid cells ~128-256 m;
   loading range per tier (Low ~400-500 m, Medium ~700 m, High ~1 km).
2. **HLODs** for everything beyond the loading range: merged, simplified, instanced per cell (HLOD0), plus a coarse
   far layer (HLOD1) for 1-4 km.
3. **"Skyline" layer, always loaded:** Dois Irmaos, Pedra da Gavea, Corcovado + Cristo, Pao de Acucar, Morro do
   Leme, and the beachfront tower line as very low-poly impostors. The design rules require these sightlines
   (`Docs/Map/DesignPriorities.md`); they are the game's identity and must survive every quality tier.
4. **Fog and atmosphere** scaled per tier to hide the HLOD transition.
5. **Speed-aware streaming:** the compressed map keeps a ~90 km/h average with peaks of 200+ km/h; measure the cell
   load rate at top speed on an HDD and keep it inside the 30 MB/s budget (smaller cells near highways,
   prefetch along the road graph).
6. **Data layers per district** for mission/state variants (no duplicate geometry).

---

## 5. Content pipeline (Tools/GeoPipeline): fix it at the source

This is where most of the frame time comes from today. Every rule below becomes a **validation check** in the
pipeline (a build fails if an asset breaks it).

### Terrain (today ~70 % of all triangles)

* Today: uniform 2-2.5 m grid over a 10 m DEM (3.6 M triangles on the beach, 8 M on Copacabana).
* Target: **adaptive** terrain: fine (~2 m) only inside road/terrace/stair corridors, 5 m in built-up blocks, 10-20 m on
  hillsides, beaches and water edges. Expect a **5-15x** reduction.
* Evaluate **UE Landscape** (heightmap import after our road carving) vs our own mesh tiles with LODs: Landscape
  gives LOD, streaming, cheap heightfield collision and HLOD support for free; our meshes give exact terrace/stair
  shapes. Likely answer: Landscape for natural ground + meshes for terraces/retaining walls/stairs.
* **Bake vertex colour AO / prelighting** into terrain and buildings in the pipeline (we already know every
  building and slope). Cheap, looks good, and is exactly how San Andreas-era games got depth without GI.

### Buildings

* Today: one big mesh per tile per kind (thousands of buildings in one mesh): no culling, no LOD, no instancing.
* Target: **modular kit + instancing**: per-building actors or HISM/ISM instances of a small set of facade/roof
  modules, chosen by the pipeline from OSM data (height, footprint, style). Trim-sheet textures shared by all.
* LODs: LOD0 facade modules, LOD1 textured box, LOD2 merged into the cell HLOD.
* Favela houses: same kit approach (a few dozen module variants + colour variation via per-instance data), not
  unique meshes.
* Collision: **simple boxes**, never per-triangle.

### Roads, sidewalks, details

* Road meshes per cell with LODs; markings as decals or vertex colour, not geometry.
* Small props (poles, kiosks, umbrellas, chairs, doors, wires): **instanced**, cull distance by size class
  (e.g. small 40-60 m, medium 100-150 m, large 300 m), no collision unless gameplay needs it.
* Wires: cheap camera-facing strips or a few long splines per street; culled early.

### Collision (separate from rendering)

* Never use the render mesh as complex collision. Terrain: heightfield or a coarse proxy; buildings: boxes;
  roads: simplified strips; stairs: ramps (walk on the ramp, render the steps).
* This also frees the render meshes to have aggressive LODs (today's "100 % fallback" problem goes away).

### Per-asset budgets (enforced by the pipeline)

| Asset class | LOD0 tris | LODs | Material slots | Texture |
|---|---|---|---|---|
| Building module | <= 500 | 3 | 1-2 | shared trim sheets |
| Hero landmark (Cristo, Forte, Theatro...) | <= 20 k | 4 + impostor | <= 4 | <= 2k |
| Prop (small) | <= 300 | 2 | 1 | atlas |
| Vehicle (player) | <= 25 k | 4 | <= 6 | <= 2k |
| Vehicle (traffic) | <= 8 k | 4 | <= 3 | atlas |
| Character (player / story) | <= 30 k | 4 | <= 4 | <= 2k |
| Character (pedestrian) | <= 8 k | 4 | <= 2 | atlas |
| Terrain per 256 m cell | <= 20 k avg | Landscape LOD or 3 | 1-3 | tiling + vertex colour |

---

## 6. Materials, textures and shaders

* A handful of **master materials** (opaque world, foliage, water, vehicle paint, character, glass/emissive) with
  instances; instruction-count budget per master; static switches kept to a minimum.
* Shader permutations and **PSO hitches**: ship a bundled PSO cache, use PSO precaching, keep permutations low
  (DX12 first-run stutter is a top complaint on low-end PCs).
* Textures: trim sheets and atlases; max 2k except hero assets; mip bias per tier; texture streaming pool per tier;
  BC compression everywhere; avoid runtime virtual texturing on Low.
* Water (sea, Lagoa): one cheap opaque/forward shader on Low; fancy water on High only.

---

## 7. People, traffic and animation (future AAA content, budget now)

* **Mass Entity** (UE's data-oriented crowd/traffic framework, used in the City Sample) for ambient pedestrians and
  traffic; full actors only near the player (significance manager).
* Pedestrian LODs: full skeletal + animation (near) -> reduced bones/update rate (mid) -> vertex-animation-texture
  instances (far) -> none.
* **Animation Budget Allocator** + update-rate optimisation; no per-frame anim graph for distant characters.
* Vehicles: full Chaos physics only near the player; AI cars on road-graph splines, kinematic, beyond ~150 m.
* Object pooling for cars, peds, projectiles; no spawning hitches.
* Density scales per tier (the city feels alive on Low through clever placement, not raw numbers).

---

## 8. CPU and game code

* Core systems in C++ (traffic, population, streaming helpers, vehicle AI); Blueprints for content glue only.
* Tick discipline: actors don't tick by default; tick intervals; event-driven logic.
* No per-frame allocations in hot paths; incremental GC tuned; async loading for everything.
* Physics: simple collision (see §5), limited sub-stepping, sleeping bodies.
* Audio: voice limits, streamed music (radio stations), compressed formats sized for 8 GB machines.

---

## 9. Memory, loading and install size

* Track process RAM, VRAM, texture pool and streaming in every perf capture.
* IoStore + Oodle compression; chunked installs; patch-friendly content layout (no giant shared packages).
* Load screens hide initial streaming; target <= 60 s to drive on an HDD.
* Bake only what is needed (the 1:1 SOURCE test levels and the pipeline exports are not shipped).

---

## 10. Measurement and tooling (makes everything above enforceable)

1. **Perf route**: a fixed spline route through the hero beach and Vidigal (later the whole signature drive);
   an automated test flies/drives it in a **packaged Development/Test build** and writes CSV + Insights traces.
2. **Reference machines**: min-spec Windows PC (and integrated laptop if in scope), Medium PC, the M1.
3. **Perf report per build**: median/1 % low fps, GPU/game/render ms, RAM/VRAM, hitch count, per pass.
   Compare with the previous build; flag regressions > 5 %.
4. **Pipeline validation**: triangle, LOD, collision, material and texture budgets checked at export; the
   import fails on violations.
5. **CI gate (later)**: perf route on a build machine; a budget break blocks the merge.
6. Today's tools to reuse: `fps_meter` / CSV summary scripts (session scratchpad), `ue_remote.py` for editor
   automation.

---

## 11. Risks and decision gates

| Risk | Why it matters | Mitigation / gate |
|---|---|---|
| **UE5's floor is high** | UE5 targets DX12/SM6 hardware; its low end is less polished than Unity URP's | **Gate after Phase 3:** if the vertical slice can't hold 30 fps at 720p on the min-spec PC, re-evaluate the engine (Unity URP is the main alternative; the GeoPipeline is engine-agnostic: OBJ + manifest) |
| DX11 deprecation | min spec needs DX11/SM5 | verify UE 5.8 DX11 status now; DX12 on old GPUs is a fallback with more stutter |
| Integrated GPUs | Iris Xe 8 GB notebooks are the best-selling notebooks in Brazil | proposed in scope (Very Low, 540-720p + FSR); confirmed or dropped at the P3 gate with a real Iris Xe laptop |
| Mac as dev machine | perf differs from Windows; Metal != DX11 | all decisions from Windows measurements |
| Scope creep in "AAA" | content outgrows budgets | budgets enforced by tools (§10) |
| Disk/RAM on the M1 | imports filled 24 GB of swap today | import per district, restart between big imports, move generated data to an external SSD |

---

## 12. Roadmap (do one at a time; each has an exit target)

| # | Phase | Work | Exit target | Status |
|---|---|---|---|---|
| P0 | **Targets** | Market research done 2026-12-15 (§1); sign off the tiers; buy/borrow a min-spec PC (used i5 + GTX 1050 Ti / RX 570-580, 8 GB, HDD) and an Iris Xe 8 GB notebook; verify UE 5.8 DX11 status | Signed-off spec table; min-spec PC running a packaged build of the beach | research done; hardware + sign-off open |
| P1 | **Measurement** | Perf route on the hero beach; automated capture in packaged builds (Win + Mac); report script | One command produces a perf report; baseline recorded for today's build | not started |
| P2 | **Renderer baseline** | Our `DefaultScalability.ini` (§3); RT/HWRT/mesh distance fields off at project level; Substrate decision; DX11 path; FSR plugin; tier auto-detect | Beach (current content) >= 30 fps Low on min spec *or* clear evidence that geometry is the limit | not started |
| P3 | **Geometry pipeline** | Adaptive terrain (or Landscape); building kit + instancing + LODs; simple collision; per-asset budgets in the pipeline; vertex AO bake | Beach: <= 1.5 M visible tris, <= 2,000 draws; 30 fps Low on min spec; **engine gate (§11)** | not started |
| P4 | **Streaming** | World Partition runtime streaming, HLOD0/1, skyline layer, fog per tier; HDD streaming test at 200 km/h | Vidigal -> beach drive with no hitch > 100 ms on HDD; RAM <= 4.5 GB | not started |
| P5 | **Look on a budget** | Time-of-day with cheap lighting (sun + sky + vertex AO + fog), master materials, trim sheets, water | Art sign-off on Low *and* budgets held | not started |
| P6 | **Population** | Mass crowds + traffic prototype on the beach; character/vehicle LOD chains; anim budget | 20 peds + 8 physics cars + ambient traffic within budget on min spec | not started |
| P7 | **Shipping hygiene** | PSO cache, hitch hunt, load times, install size, patching layout | <= 60 s load on HDD, <= 20 GB install, no shader-compile stutter on first drive | not started |
| P8 | **Continuous** | CI perf gate on the route; budget dashboards | Regressions caught per merge | not started |

Order rationale: P0-P1 first because without the target machine and a repeatable measurement, everything else is
guesswork. P2 before P3 because renderer settings are cheap and tell us how much geometry work is really needed.
P3 is the big one and carries the engine decision. Population (P6) comes after streaming because it depends on it.

---

## Baseline measured 2026-12-15 (M1 Mac mini, editor PIE, hero beach, 1080p)

| Configuration | fps driving | Notes |
|---|---|---|
| Import defaults (Nanite off, Epic, Lumen, VSM, clouds) | 8-10 | GPU-bound, ~120 ms GPU |
| Nanite on all meshes (100 % fallback), Medium | 12 | |
| + standard shadow maps instead of VSM | 17.7 | |
| + no Lumen GI, no volumetric clouds, TAA, 75 % resolution | **~24** | test profile in `Config/UserEngine.ini` (local only) |

Hero beach content: 5.2 M triangles (terrain 3.6 M), 829 mesh sections, 177 actors, all always loaded.
