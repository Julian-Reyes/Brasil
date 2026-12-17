# Performance Benchmark: `d3_adaptive_terrain`

* **Date:** 2026-12-17T11:34:36-03:00
* **Level:** `L_Rio_Test_LeblonArpoador` (`editor_pie`, viewport `1014x545` @ `ScreenPercentage=75%` → `760x409` internal)
* **Git:** `2510aff` on `macbook/compressed-map` (dirty)
* **Engine:** `5.8.4-58902052+++UE5+Release-5.8` | `Config/UserEngine.ini`: **absent**
* **Machine:** Apple M1 (16.0 GB RAM) | Free disk: **107.9 GB** | UE RSS: **810 MB** | Swap: **9831 MB**
* **Background load note:** Google Chrome (3934 MB RSS) running during capture

## Headline Results (All Steady-State Frames)

| Metric | Value | DevMachinePlan M1 Target |
|---|---:|---:|
| **Median FPS** | **75.1 fps** | ≥ 45 fps (PIE) / ≥ 60 fps (Standalone) |
| **1% Low FPS** (99th pct frame) | **67.6 fps** | — |
| Average FPS | 74.8 fps | — |
| Frame time (median / p99 / max) | 13.32 / 14.78 / 55.6 ms | no hitch > 100 ms |
| Hitches (> 50 ms / > 100 ms) | 1 / 0 | 0 (> 100 ms) |
| **GPU time (median / avg)** | **8.76 / 8.80 ms** | ≤ 28 ms (min-spec 30 fps) |
| GameThread (median / avg) | 5.71 / 5.80 ms | ≤ 12 ms |
| RenderThread active (median / avg) | 13.36 / 13.33 ms | ≤ 12 ms |
| Scene total triangles (loaded) | 1.75 M (178 SM actors, 830 sections) | — |
| Rendered triangles (avg / max across VPs) | **0.70 M / 1.20 M** | ≤ 1.5 M |
| Rendered mesh sections (avg / max across VPs) | 273 / 478 | — |
| RenderTarget Pool / Non-Stream Tex | 167 MB / 214 MB | — |

## Per-Viewpoint Breakdown

| Viewpoint | Frames | Med FPS | 1% Low | GPU ms | Game ms | Render ms | Max ms | Rendered Tris | Rendered Secs |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| `VP01_Niemeyer_Cliff` | 331 | **75.3** | 69.7 | 9.68 | 5.74 | 13.35 | 14.6 | 1.20 M | 478 |
| `VP02_Leblon_Drive_East` | 331 | **75.5** | 64.8 | 9.40 | 5.75 | 13.31 | 36.7 | 0.95 M | 338 |
| `VP03_JardimDeAlah_Canal` | 332 | **74.5** | 69.8 | 8.34 | 5.55 | 13.38 | 14.6 | 0.36 M | 152 |
| `VP04_Posto9_BeachLife` | 329 | **75.0** | 38.3 | 8.55 | 5.65 | 13.39 | 55.6 | 0.51 M | 180 |
| `VP05_Posto9_Skyline_West` | 331 | **75.1** | 68.8 | 8.85 | 5.72 | 13.38 | 15.0 | 0.73 M | 261 |
| `VP06_Ipanema_Inland_Urban` | 332 | **75.3** | 68.3 | 8.33 | 5.61 | 13.34 | 23.7 | 0.47 M | 190 |
| `VP07_Arpoador_LookWest` | 332 | **75.2** | 68.8 | 9.56 | 5.74 | 13.36 | 16.5 | 1.10 M | 426 |
| `VP08_Cantagalo_Overlook` | 332 | **74.5** | 68.6 | 8.46 | 5.56 | 13.46 | 25.2 | 0.28 M | 157 |
| `DRIVE_VieiraSouto` | 785 | **75.1** | 67.5 | 8.49 | 5.83 | 13.37 | 44.2 | — | — |

## Top GPU Passes (Overall Average)

| GPU Pass | Avg ms | Median ms |
|---|---:|---:|
| `Basepass` | 1.45 | 1.32 |
| `Unaccounted` | 1.43 | 1.37 |
| `SlateUI` | 1.19 | 1.09 |
| `PostProcessing` | 0.88 | 0.89 |
| `ShadowDepths` | 0.86 | 0.92 |
| `Prepass` | 0.75 | 0.66 |
| `SkyAtmosphereEditor` | 0.64 | 0.68 |
| `TAA` | 0.38 | 0.41 |
| `Lights` | 0.26 | 0.27 |
| `ReflectionEnvironment` | 0.23 | 0.24 |
| `ShadowProjection` | 0.16 | 0.16 |
| `LightGrid` | 0.15 | 0.15 |

## Loaded Scene Geometry Breakdown

| Category | Actors | Sections | Triangles | Share |
|---|---:|---:|---:|---:|
| `Buildings` | 35 | 336 | 654,206 | 37.4% |
| `Roads` | 37 | 120 | 528,406 | 30.2% |
| `Beach` | 9 | 70 | 202,908 | 11.6% |
| `Terrain` | 45 | 45 | 138,961 | 7.9% |
| `BeachLife` | 8 | 80 | 97,350 | 5.6% |
| `Places` | 14 | 60 | 48,388 | 2.8% |
| `Shore` | 9 | 75 | 39,556 | 2.3% |
| `Wires` | 3 | 3 | 19,968 | 1.1% |
| `Details` | 4 | 27 | 16,530 | 0.9% |
| `Lighting` | 1 | 1 | 3,968 | 0.2% |
| `Water` | 13 | 13 | 491 | 0.0% |

## Active CVars

```json
{
  "r.DynamicGlobalIlluminationMethod": 0,
  "r.ReflectionMethod": 2,
  "r.Shadow.Virtual.Enable": 0,
  "r.Shadow.CSM.MaxCascades": 2,
  "r.Shadow.DistanceScale": 0.5,
  "r.VolumetricCloud": 0,
  "r.VolumetricFog": 0,
  "r.AntiAliasingMethod": 2,
  "r.ScreenPercentage": 75.0,
  "r.Nanite": 1,
  "r.Nanite.ProjectEnabled": 1,
  "r.Substrate": 0,
  "r.RayTracing": 0,
  "r.Lumen.HardwareRayTracing": 0,
  "r.GenerateMeshDistanceFields": 0,
  "r.AmbientOcclusionLevels": 0,
  "r.SSR.Quality": 1,
  "r.Streaming.PoolSize": 600.0,
  "r.VSync": 0,
  "t.MaxFPS": 0.0,
  "sg.ResolutionQuality": 75.0,
  "sg.ViewDistanceQuality": 0,
  "sg.AntiAliasingQuality": 0,
  "sg.ShadowQuality": 0,
  "sg.GlobalIlluminationQuality": 0,
  "sg.ReflectionQuality": 0,
  "sg.PostProcessQuality": 0,
  "sg.TextureQuality": 0,
  "sg.EffectsQuality": 0,
  "sg.FoliageQuality": 0,
  "sg.ShadingQuality": 0,
  "sg.LandscapeQuality": 0
}
```
