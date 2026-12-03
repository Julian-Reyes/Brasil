# Compressed map plan (Phase 3 proposal)

Written 2026-12-03 on the MacBook (Session 18). A proposal: nothing here is built yet. The open decisions at the
end need answers before the layout prototype. It builds on `DesignPriorities.md` (GTA-style model, hero beach rules,
Vidigal rules, playable airport, Centro clusters) and the README target of **8-12 min to drive across most of the map**.

## 1. What goes in (first edition)

| Group | Districts | Source AOI | Treatment |
|---|---|---|---|
| South coast | Vidigal + Av. Niemeyer, Leblon-Ipanema-Arpoador (hero 1), Copacabana-Leme, Urca / Pao de Acucar | `test_vidigal`, `test_leblon_arpoador`, `test_copacabana` | 1:1, compressed only by strip cuts (section 3) |
| Behind the beach | Lagoa | `test_lagoa` | 1:1 ring road and buildings; the lagoon itself is a decision (D2) |
| Bay connector | Botafogo bay front, Flamengo / Aterro, Gloria | **new** `test_botafogo_flamengo` | landmark clusters 1:1, residential blocks generated and squeezed |
| Airport | Santos Dumont (playable) | `test_centro` | 1:1, runway kept whole |
| Centro | Port / Praca Maua, Pedra do Sal, SAARA, Praca XV, Cinelandia, Lapa | `test_centro` | each cluster 1:1, clusters moved closer |
| Mountains (backdrop + walls) | Dois Irmaos / Pedra da Gavea, Cantagalo-Babilonia ridge, Corcovado (Cristo), Pao de Acucar, Morro do Leme | DEM + `landmark_peaks` | summits at true height, footprints narrowed between districts |

Out for the first edition: Santa Teresa beyond the Lapa edge, Sao Cristovao / Maracana, Sambodromo (D5), Barra.

## 2. Distance budget (measured)

Real distances: shortest path on the OSM car-road graph (`RiodeJaneiro.osm.pbf`, motorway to residential, one-way
ignored), between snapped anchor points. Treat them as +/-10%. Script: Session 18 notes.

**Signature drive** (Vidigal -> beaches -> Tunel Novo -> Botafogo -> Aterro -> airport -> Centro):

| Leg | Class | Real road | Target | Factor | How |
|---|---|---|---|---|---|
| Vidigal entrance -> Leblon west (Av. Niemeyer) | Vidigal rule 1 | 2.1 km* | 1.2-1.5 km | ~0.65 | keep the cliff section real, trim the approach |
| Leblon -> Arpoador (Delfim Moreira / Vieira Souto) | hero 1 | 4.25 km | 3.6-3.8 km | 0.85-0.9 | 3-4 strip cuts of repetitive blocks, none at Jardim de Alah or the postos |
| Arpoador -> Posto 6 | district | 0.5 km | 0.5 km | 1.0 | untouched |
| Posto 6 -> Leme (Av. Atlantica) | district | 3.46 km | 2.8-3.1 km | 0.8-0.9 | strip cuts between postos (D3) |
| Leme -> Botafogo beach (Tunel Novo) | connector | 2.65 km | 0.9-1.1 km | ~0.4 | tunnel kept (250 m bores), Botafogo approach squeezed |
| Botafogo beach -> Largo do Machado | bay front + connector | 2.77 km | 1.0-1.2 km | ~0.4 | 500-700 m of bay front with the Pao view kept, residential blocks cut |
| Largo do Machado -> Marina da Gloria (Aterro) | connector | 2.29 km | 0.6-0.8 km | ~0.3 | Aterro park and beach squeezed, Monumento / Outeiro kept |
| Marina da Gloria -> Santos Dumont | airport | 1.81 km | 1.3-1.5 km | ~0.75 | can't go below the runway (1.26 / 1.32 km, almost due N-S) |
| Santos Dumont -> Cinelandia -> Praca XV -> Praca Maua | Centro clusters | 3.74 km | 2.2-2.6 km | ~0.65 | office blocks between clusters cut |
| **Total** | | **~23.6 km** | **~14-16 km** | **~0.63** | **~9-11 min at a 90 km/h average** |

\* The anchor sits at the bottom of the favela; most of the 2.1 km is Niemeyer's cliff road.

So the README's 8-12 min target holds without touching the hero beach or the Copacabana front. Almost all of the
compression is on Leme -> Centro: **11.9 km real -> ~4.8-5.5 km** (Leme to Praca XV).

**Inner route** (gives a loop for chases around the Cantagalo ridge):

| Leg | Real road | Target | How |
|---|---|---|---|
| Arpoador -> Lagoa south (Corte do Cantagalo) | 1.47 km | 0.7-0.9 km | Ipanema depth squeezed (hero rule 3) |
| Lagoa south -> Lagoa north, one side of the ring | 3.52 km | 2.6-3.5 km | depends on D2 |
| Lagoa north (Humaita) -> Botafogo beach | 2.79 km | 0.9-1.1 km | Sao Clemente / Voluntarios squeezed |
| (optional) Lagoa -> Centro by Reboucas | ~2.8 km of tunnel alone | ~1 km | D4 |

**Resulting footprint.** East-west is set by the protected coast: Vidigal to Leme is 6.9 km crow-flies in reality,
~6 km after the beach cuts. North-south shrinks from 7.4 km (Leme to Praca Maua) to ~3.5-4 km. Land area is
roughly 6 x 4.5 km, plus sea and mountain margins. For comparison, `test_copacabana` alone (5 x 5 km) is 9.2 M
triangles. Plan for 30-50 M triangles in total, streamed per island (World Partition) with HLODs.

## 3. How the pipeline compresses: rigid islands, strip cuts, generated connectors

No continuous warp: a warp field squashes buildings and streets, and real scale is the one thing that must survive.
Instead, three operations, all driven by config:

1. **Islands.** A district (or a Centro cluster, or a mountain) is clipped from its 1:1 source build and placed by a
   rigid transform: translation, plus rotation only when needed (<= 10 deg, so sun direction and sightlines barely
   change). Everything inside stays exactly as `build_area` / `build_places` / `build_details` made it.
2. **Strip cuts.** Compression *inside* a district removes whole strips of repetitive blocks, cut along street lines
   perpendicular to the main axis, and slides the rest together (Leblon / Ipanema / Copacabana between landmarks,
   Botafogo, Centro office blocks). Buildings and streets keep real size; there are just fewer of them. This is how
   the hero beach loses its 10-15% without bending its arc.
3. **Connectors.** Between islands, roads come from a simplified compressed graph: the real route (OSM names),
   its real cross-section and curvature character, shortened to a target length. Frontage is filled with procedural
   infill (the formal-building generator, the favela generator on hills). Tunnels are the cheapest connectors:
   Tunel Novo is kept at real length, Reboucas (if used) shortened.

**Seams.** Island clip lines run through low-value blocks, never along a street. Each island exposes **ports**
(road stubs with position, heading, height and cross-section), and connectors start and end exactly on them. A
100-200 m terrain blend band at island edges; buildings in the band are dropped and refilled by infill. Mountains
hide most seams: Rio's districts are already separated by ridges and joined by tunnels, which is what makes this
city a good fit for the GTA model.

**Frame.** The compressed frame (`L_Rio_Blockout`) stays un-georeferenced (`CoordinateSystem.md`). The pipeline
writes a per-island transform table so any source UTM position converts to blockout coordinates;
`UnrealDebugGuide.md` keeps giving spots in both frames.

### Config sketch (`config/project.json -> compressed_map`)

```json
"compressed_map": {
  "islands": [
    {"id": "south_coast", "src_aoi": ["test_vidigal", "test_leblon_arpoador", "test_copacabana"],
     "clip_utm": [[679500, 7455000], "..."], "anchor_src": [685275, 7456800], "anchor_dst": [0, 0], "rotate_deg": 0,
     "cuts": [{"line_utm": [[682400, 7456700], [682450, 7457400]], "width_m": 130, "slide": "east_to_west"}]},
    {"id": "lagoa", "src_aoi": "test_lagoa", "anchor_src": [684929, 7457890], "anchor_dst": ["..."]},
    {"id": "centro_praca_xv", "src_aoi": "test_centro", "clip_utm": ["..."], "anchor_dst": ["..."]}
  ],
  "connectors": [
    {"id": "tunel_novo", "from": "south_coast:leme_n", "to": "botafogo:praia_s", "osm_route": ["Tunel Novo"],
     "target_length_m": 1000, "keep": [{"feature": "Tunel Novo", "length_m": 250}], "infill": "formal"}
  ],
  "mountains": [{"peak": "Corcovado", "anchor_dst": ["..."], "footprint_scale": 0.6}]
}
```

## 4. Rules turned into checks

The prototype tool should report these, so a layout can't drift from the design rules:

* Hero beach front: 3.6 km or more, one continuous arc, a break only at Jardim de Alah (hero rules 1-2).
* Sightlines (ray tests on the composed terrain): Dois Irmaos from along the beach; Pedra do Arpoador from Ipanema;
  beach towers from the Vidigal hub; Pao de Acucar from the Botafogo bay front; Cristo from the beaches and Centro.
* Runway: 1.3 km or more, clear approach over water at both ends.
* Signature drive: 14-16 km and an estimated 9-11 min; nothing in an island scaled (a scale check on every
  transform).
* Islands don't overlap; every port is connected.

## 5. Open decisions

* **D1. Copacabana to Centro distance.** `DesignPriorities.md` says ~2-3 km. Keeping a 500-700 m Botafogo bay
  front, the Aterro landmarks and the full 1.3 km runway gives **~5 km by road (~3 min)**, about 3 km crow-flies.
  Proposal: accept ~5 km by road. Getting to 2-3 km means a runway under ~800 m or dropping the bay front.
* **D2. The lagoon.** 1:1 makes the area behind the beach almost as wide as the beach. Proposal: scale the water
  outline to ~0.8, with the ring road, Corte do Cantagalo and buildings at real size. This is the one place a
  landmark itself (a landscape one) is scaled.
* **D3. Copacabana front.** Proposal: protect it like the hero beach (at most 10-20% by strip cuts, the postos and
  the Forte kept). The alternative is ~0.7, which saves another ~0.7 km.
* **D4. Second route to Centro.** Proposal: the Lagoa -> Botafogo inner route is in the first edition, and Lagoa ->
  Reboucas -> Centro comes later (a long tunnel, little to see).
* **D5. Out-of-map places.** Sambodromo, Maracana, more of Santa Teresa: out for now, or reserve space on the
  north-west edge.

## 6. Next steps

1. Answer D1-D5 (they go into `DesignPriorities.md`).
2. MacBook: new AOI `test_botafogo_flamengo` (about E685500-688500, N7460500-7464000), built like `test_centro`,
   to measure the bay front, Santa Marta, the Aterro and Largo do Machado.
3. MacBook: `scripts/layout_compressed.py` and the `compressed_map` config. It draws a top-down PNG of the islands
   in their compressed places, the cuts and the connectors, and prints the section 4 checks. Iterate the layout
   on these renders.
4. MacBook: `scripts/build_compressed.py`, which composes the island exports in the compressed frame with seams,
   the terrain blend and connector roads plus infill, and writes the transform table.
5. Mac mini / cloud VM: import into `L_Rio_Blockout`; drive the signature route and time it.
