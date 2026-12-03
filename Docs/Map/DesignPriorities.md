# Design priorities

## Hero area 1: the beach from Leblon to Arpoador

The continuous beachfront from Leblon to Arpoador is one of the most iconic and important parts of the game.
It gets the highest fidelity, is built and verified first, and is protected from compression.

**Real geography (to verify against the full-area reference map):**

* About 4 km of continuous beach facing south onto the Atlantic: Praia do Leblon (west of the Jardim de Alah
  canal), then Praia de Ipanema, ending at Praia do Arpoador and the Pedra do Arpoador headland.
* Beachfront boulevard: Av. Delfim Moreira (Leblon), then Av. Vieira Souto (Ipanema), with the beach promenade
  and cycle path alongside.
* Parallel inland spines: Av. Ataulfo de Paiva / R. Visconde de Piraja (commercial), R. Prudente de Morais,
  Av. Epitacio Pessoa around Lagoa Rodrigo de Freitas behind.
* Anchors: Morro Dois Irmaos and Pedra da Gavea closing the western view; the Jardim de Alah canal break;
  Pedra do Arpoador at the east end, with the link to Copacabana (R. Francisco Otaviano). Lifeguard posts
  (Postos 7-12) structure the beach.

**Rules for the compressed map (Phase 3):**

1. Keep the beachfront boulevard close to real length (compress at most ~10-15%) and real shape: the long,
   gentle south-facing arc, unbroken except at Jardim de Alah.
2. Preserve the sightlines: Dois Irmaos from anywhere along the beach, Pedra do Arpoador from Ipanema.
3. Compress *behind* the beach instead: fewer repetitive blocks between the beach and Lagoa. Keep the
   beachfront, the main commercial spine and the Lagoa edge; drop or merge intermediate residential streets.
4. Keep real-scale building heights and street widths along the front; this skyline is the signature image.
5. Keep the direct connections: Av. Niemeyer at the west end (to Vidigal), Arpoador to Copacabana at the east
   end, and the Lagoa-side routes north to the tunnels.

**Next build step:** a 1:1 source test area covering Leblon, Ipanema and Arpoador (beach to Lagoa), using the
same pipeline as the Vidigal test.

## Starting area: Vidigal (first edition of the compressed map)

Decided 2026-11-18. The player starts in Vidigal as a low-level criminal: his house, neighbourhood and crew are
here. Progression goes from the favela to owning high-rises in the rich parts of town (Leblon / Ipanema / Lagoa),
which are in plain view from Vidigal: the aspiration is visible from home. We do not build all of Vidigal, just
enough for the game to feel good. Reference for the structure (not the content): how GTA V's Los Angeles map
pairs a compact starting neighbourhood with visible, aspirational districts.

**Central hub (idealised, designed for gameplay):**

* the player's house;
* the classic favela soccer field (campinho), on a terraced platform with retaining walls and a high fence;
* a small praca with places to buy things (padaria, boteco / bar, mercadinho, barber, car workshop);
* mototaxi stand at the hub entrance; crew hangout;
* reachable by car on Av. Pres. Joao Goulart; compact and readable, everything a short walk apart.

**Where (first blockout, 2026-11-18):** lower Vidigal, inside the last hairpin of Av. Pres. Joao Goulart before
Av. Niemeyer (~40 m up): the flattest field-sized ground next to the avenue, at a real commercial core (Teatro do
Vidigal / Nos do Morro, schools, Pizzaria 3 Irmaos, Pastel do Ceu, Bar Lacubaco), 80 m from the real mototaxi
stand at the Niemeyer entrance, so home is a quick drive from the city. Shops line the avenue's upper leg, the
campinho sits in the hairpin a few metres below street level, a small praca in the bend, the player's house
beside the field, the crew hangout on the bend's tip looking at the sea. First site tried and rejected: the real
civic core higher up (~100 m, Associacao dos Moradores / clinic), 47% cross-slope. Layout is config
(`places.hubs`), to be moved after the walk-around test.

**Real places marked in the realistic zone:** Vila Olimpica Adilio (big soccer field, top), Quadra do Alto,
Bar da Laje (rooftop bar with the view), Anfitriao theatre, Teatro do Vidigal, Igreja Metodista, UPP police
base, Associacao dos Moradores, clinic, Mototaxi Cooper Zona Sul, the Av. Niemeyer motels, the Sheraton, the
Dois Irmaos trail to the summits.

**Hub placement rule (user, 2026-11-18):** the hub is where the regular, non-rich residents live, in the lower /
middle favela. **Not at the top:** Bar da Laje / the top of Vidigal is a famous tourist and wealthier spot, so it
belongs to the realistic zone as a destination, never the starting hub. "Idealised" here means stylised: a
designed, curated version of the real place.

**Praca in the hub (user, 2026-11-18):** the hub should be built around a proper praca (public square: paved,
trees, benches, maybe a kiosk), the social heart, next to the campinho, with the shops and boteco around it.
The current blockout's praca (18 x 12 m tucked in a road bend) is too small and off to the side.
**Done 2026-11-24 (layout 2, MacBook):** the praca (34 x 22 m, 40.5 m) is now the centre, on the saddle between
the avenue's east leg and Caminho da Boa Vista, level with both streets at its east corners. The campinho sits
2 m below it to the west, joined by a 5 m wide stair. The five shops (padaria, mercado, farmacia, barbearia,
lanchonete) face it across the avenue, with the boteco, a kiosk and the mototaxi stand on its east side. Stairs
link the junction to the praca, the avenue and Caminho da Boa Vista to the campinho, and there's a gate toward the
player's house. Still a stylised blockout, to be judged on the walk-around test.

**Outside the hub: realistic Vidigal.** Dense informal housing on the real street / beco / stair network
(procedural infill where OSM is under-mapped), and Vidigal's real iconic places where they exist.
**Street life details, 2026-11-25 (MacBook, blockout):** every favela house has a door on its street / beco
side; poles, power lines and a tangle of cables over the lanes and becos; the lanes inside the favela are one car
wide (Av. Pres. Joao Goulart stays wider); four mirantes (small decks with a railing and bench) where a beco or
lane looks over the roofs to the sea.
**Signature escadarias, 2026-11-25 (MacBook, blockout):** two landmark stairs, 3 m wide. Escadaria do Niemeyer
(green / yellow steps) climbs from Av. Niemeyer to the street below the hub; Escadaria Padre Ítalo (rainbow
bands) forks off it and climbs Rua Padre Ítalo Coelho and the stairs above to 138 m. Landings every ~2.4 m of
climb, handrail, lamps, benches, murals, painted houses and three small bars on landings: routes the player
learns, natural stages for chases and meetings. Names idealised; routes are real OSM ways.

**Rules for the compressed map:**

1. Keep the Av. Niemeyer entrance at the bottom and the switchback climb of Av. Pres. Joao Goulart; the hub sits
   on it.
2. Keep the sightlines: Leblon / Ipanema towers and the beach from the hub and the top; Dois Irmaos above.
3. Keep Dois Irmaos at its real height (surveyed 539 m; landmark-summit correction) and the trail to the top.
4. Compress the realistic outer favela, not the hub.

## City map model: GTA-style compression (decided 2026-11-26)

The compressed map follows the GTA model: **landmarks and districts at real scale and real look, the space
between them squeezed hard.** Recognisable places are built true to size; repetitive blocks, long avenues and
connectors are what get cut. Drives between districts feel short (Copacabana to Centro ~2-3 km in game vs ~8 km
by road in reality), but each district, when you are in it, feels like the real place.

* Districts (keep): Vidigal, Leblon-Ipanema beach (hero area 1), Copacabana-Leme, Lagoa, Botafogo-Urca bay front,
  Flamengo-Gloria waterfront, Centro (port, Praca XV, SAARA, Cinelandia), Lapa / Santa Teresa edge, the airport.
* Connectors (compress): Botafogo and Flamengo residential blocks, the length of the Aterro, Centro's office
  blocks between the landmark clusters, the inland streets behind the beaches (rule 3 of hero area 1).
* Measured budget and pipeline method (proposal, open decisions D1-D5): `CompressedMap.md`.
* Signature drive kept: Copacabana -> Tunel Novo -> Botafogo bay (Pao de Acucar view) -> Aterro do Flamengo
  along the water (MAM, Monumento aos Pracinhas, Marina da Gloria) -> airport -> Centro.

## Santos Dumont airport (playable, decided 2026-11-26)

Playable: planes land and take off, terminal walkable. So the runway keeps a usable length (real ~1.3 km;
shorten only as far as the plane gameplay allows) on its strip in the bay. Bossa Nova Mall (OSM: 7,660 m2,
2 storeys, E688042 N7464785) stays beside the terminal; MAM (E687457 N7464865) next to it on the Aterro.

## Centro: every iconic place playable (decided 2026-11-26)

Clusters (real OSM positions; they are already compact, so they stay 1:1 inside and only move closer together):

1. **Port / Praca Maua**: Museu do Amanha (OSM 10,352 m2; the roof needs an authored mesh in
   /Game/Rio/Manual, the pipeline places it at true size), MAR, Praca Maua, Boulevard Olimpico, Mural das Etnias
   (E686001 N7467015), AquaRio, Mosteiro de Sao Bento on its hill, the VLT tram.
2. **Pedra do Sal / Morro da Conceicao** (E686117 N7466620): the carved rock steps, the square, the Saude houses;
   generated like the Vidigal escadarias.
3. **SAARA street market** (E686409 N7465978): dense pedestrian market streets, stalls and shopfronts spilling
   into the street (the "swap meet" area), next to
   **Confeitaria Colombo** (E686797 N7465822, the original, Rua Goncalves Dias) and the
   **Real Gabinete Portugues de Leitura** (the famous library, E686433 N7465816), Praca Tiradentes.
4. **Praca XV**: Paco Imperial, Arco do Teles, CCBB, Candelaria, the ferry station (Niteroi), Ilha Fiscal castle
   seen across the water (E688074 N7466724).
5. **Cinelandia**: Theatro Municipal, Biblioteca Nacional, Museu Nacional de Belas Artes.
6. **Lapa**: Arcos da Lapa (+ Santa Teresa tram), Escadaria Selaron (E686664 N7464666), Catedral Metropolitana,
   Lapa nightlife streets.
7. Nearby, decide later: Sambodromo (E684963 N7465158, west of Centro).

## Botafogo / Flamengo: what stays on the compressed connector

Botafogo bay front with the Pao de Acucar postcard view and the yacht marina; Botafogo Praia Shopping;
Mirante Dona Marta and Santa Marta favela (E684933 N7461428); Urca: Mureta da Urca, the Pao de Acucar cable car
station at Praia Vermelha; General Severiano (Botafogo FR). Flamengo / Gloria: Aterro do Flamengo park and beach,
Monumento aos Pracinhas, Marina da Gloria, Outeiro da Gloria church, Palacio do Catete (Museu da Republica),
Largo do Machado.
