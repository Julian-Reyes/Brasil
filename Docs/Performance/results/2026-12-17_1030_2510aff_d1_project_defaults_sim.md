# Performance Benchmark: `d1_project_defaults_sim`

* **Date:** 2026-12-17T10:30:52-03:00
* **Level:** `L_Rio_Test_LeblonArpoador` (`editor_pie`, viewport `1014x545` @ `ScreenPercentage=100%` → `1014x545` internal)
* **Git:** `2510aff` on `macbook/compressed-map` (dirty)
* **Engine:** `5.8.4-58902052+++UE5+Release-5.8` | `Config/UserEngine.ini`: **present**
* **Machine:** Apple M1 (16.0 GB RAM) | Free disk: **105.5 GB** | UE RSS: **907 MB** | Swap: **14236 MB**
* **Background load note:** Google Chrome (3877 MB RSS) running during capture
* **Temporary CVar overrides:** `r.DynamicGlobalIlluminationMethod=1`, `r.ReflectionMethod=1`, `r.Shadow.Virtual.Enable=1`, `r.VolumetricCloud=1`, `r.ScreenPercentage=100`

## Headline Results (All Steady-State Frames)

| Metric | Value | DevMachinePlan M1 Target |
|---|---:|---:|
| **Median FPS** | **39.7 fps** | ≥ 45 fps (PIE) / ≥ 60 fps (Standalone) |
| **1% Low FPS** (99th pct frame) | **32.1 fps** | — |
| Average FPS | 40.4 fps | — |
| Frame time (median / p99 / max) | 25.19 / 31.13 / 39.2 ms | no hitch > 100 ms |
| Hitches (> 50 ms / > 100 ms) | 0 / 0 | 0 (> 100 ms) |
| **GPU time (median / avg)** | **23.85 / 23.13 ms** | ≤ 28 ms (min-spec 30 fps) |
| GameThread (median / avg) | 5.87 / 6.07 ms | ≤ 12 ms |
| RenderThread active (median / avg) | 2.65 / 2.77 ms | ≤ 12 ms |
| Scene total triangles (loaded) | 5.21 M (178 SM actors, 830 sections) | — |
| Rendered triangles (avg / max across VPs) | **1.64 M / 2.87 M** | ≤ 1.5 M |
| Rendered mesh sections (avg / max across VPs) | 275 / 479 | — |
| RenderTarget Pool / Non-Stream Tex | 1120 MB / 211 MB | — |

## Per-Viewpoint Breakdown

| Viewpoint | Frames | Med FPS | 1% Low | GPU ms | Game ms | Render ms | Max ms | Rendered Tris | Rendered Secs |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| `VP01_Niemeyer_Cliff` | 51 | **36.4** | 28.9 | 25.67 | 6.13 | 2.61 | 38.4 | 2.87 M | 479 |
| `VP02_Leblon_Drive_East` | 55 | **38.5** | 34.4 | 24.37 | 6.00 | 2.68 | 29.3 | 2.04 M | 350 |
| `VP03_JardimDeAlah_Canal` | 63 | **43.7** | 39.8 | 21.26 | 5.73 | 2.61 | 25.5 | 0.98 M | 151 |
| `VP04_Posto9_BeachLife` | 53 | **36.9** | 33.7 | 25.55 | 5.87 | 2.65 | 29.8 | 1.21 M | 180 |
| `VP05_Posto9_Skyline_West` | 55 | **39.2** | 28.4 | 24.01 | 5.92 | 2.67 | 39.1 | 1.43 M | 261 |
| `VP06_Ipanema_Inland_Urban` | 62 | **43.2** | 32.9 | 21.54 | 5.82 | 2.62 | 32.9 | 1.30 M | 190 |
| `VP07_Arpoador_LookWest` | 50 | **34.9** | 28.7 | 27.19 | 6.06 | 2.67 | 39.2 | 2.47 M | 426 |
| `VP08_Cantagalo_Overlook` | 75 | **51.3** | 48.3 | 17.67 | 5.61 | 2.68 | 21.0 | 0.80 M | 162 |

## Top GPU Passes (Overall Average)

| GPU Pass | Avg ms | Median ms |
|---|---:|---:|
| `VolumetricCloud` | 11.03 | 11.35 |
| `Basepass` | 1.86 | 1.64 |
| `LumenIrradianceFieldGather` | 1.85 | 1.83 |
| `SlateUI` | 1.74 | 1.73 |
| `PostProcessing` | 0.85 | 0.85 |
| `SkyAtmosphereEditor` | 0.73 | 0.72 |
| `LumenSceneLighting` | 0.71 | 0.67 |
| `RenderDeferredLighting` | 0.65 | 0.64 |
| `ShadowDepths` | 0.63 | 0.63 |
| `Prepass` | 0.48 | 0.29 |
| `TAA` | 0.34 | 0.33 |
| `Lights` | 0.33 | 0.32 |

## Loaded Scene Geometry Breakdown

| Category | Actors | Sections | Triangles | Share |
|---|---:|---:|---:|---:|
| `Terrain` | 45 | 45 | 3,600,000 | 69.1% |
| `Buildings` | 35 | 336 | 654,206 | 12.6% |
| `Roads` | 37 | 120 | 528,406 | 10.1% |
| `Beach` | 9 | 70 | 202,908 | 3.9% |
| `BeachLife` | 8 | 80 | 97,350 | 1.9% |
| `Places` | 14 | 60 | 48,388 | 0.9% |
| `Shore` | 9 | 75 | 39,556 | 0.8% |
| `Wires` | 3 | 3 | 19,968 | 0.4% |
| `Details` | 4 | 27 | 16,530 | 0.3% |
| `Lighting` | 1 | 1 | 3,968 | 0.1% |
| `Water` | 13 | 13 | 491 | 0.0% |

## Active CVars

```json
{
  "r.DynamicGlobalIlluminationMethod": 1,
  "r.ReflectionMethod": 1,
  "r.Shadow.Virtual.Enable": 1,
  "r.Shadow.CSM.MaxCascades": 1,
  "r.Shadow.DistanceScale": 0.7,
  "r.VolumetricCloud": 1,
  "r.VolumetricFog": 0,
  "r.AntiAliasingMethod": 2,
  "r.ScreenPercentage": 100.0,
  "r.Nanite": 1,
  "r.Nanite.ProjectEnabled": 1,
  "r.Substrate": 1,
  "r.RayTracing": 1,
  "r.Lumen.HardwareRayTracing": 1,
  "r.GenerateMeshDistanceFields": 1,
  "r.AmbientOcclusionLevels": -1,
  "r.SSR.Quality": 2,
  "r.Streaming.PoolSize": 600.0,
  "r.VSync": 0,
  "t.MaxFPS": 0.0,
  "sg.ResolutionQuality": 71.0,
  "sg.ViewDistanceQuality": 1,
  "sg.AntiAliasingQuality": 1,
  "sg.ShadowQuality": 1,
  "sg.GlobalIlluminationQuality": 1,
  "sg.ReflectionQuality": 1,
  "sg.PostProcessQuality": 1,
  "sg.TextureQuality": 1,
  "sg.EffectsQuality": 1,
  "sg.FoliageQuality": 1,
  "sg.ShadingQuality": 1,
  "sg.LandscapeQuality": 1
}
```
