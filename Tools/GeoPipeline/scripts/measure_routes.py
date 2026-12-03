"""Measure real road distances between district anchors (budget in Docs/Map/CompressedMap.md).

Shortest path on the OSM car-road graph (motorway..residential, one-way ignored), anchors snapped to the
nearest road node. Usage, from Tools/GeoPipeline:
  .venv/bin/python scripts/measure_routes.py ../../GeoData/raw/osm/extract/RiodeJaneiro.osm.pbf
"""
import osmium, networkx as nx, math, sys
from pyproj import Transformer
from scipy.spatial import cKDTree
T = Transformer.from_crs(4326, 31983, always_xy=True)
CAR = {'motorway','motorway_link','trunk','trunk_link','primary','primary_link','secondary','secondary_link',
       'tertiary','tertiary_link','unclassified','residential','living_street'}
W,S,E,N = -43.30,-23.02,-43.14,-22.88
class H(osmium.SimpleHandler):
    def __init__(s): super().__init__(); s.G=nx.Graph(); s.pos={}
    def way(s, w):
        if w.tags.get('highway') not in CAR: return
        pts=[]
        for n in w.nodes:
            if not n.location.valid(): return
            if not (W<n.location.lon<E and S<n.location.lat<N): return
            pts.append((n.ref, T.transform(n.location.lon, n.location.lat)))
        for (a,pa),(b,pb) in zip(pts,pts[1:]):
            s.pos[a]=pa; s.pos[b]=pb
            s.G.add_edge(a,b,w=math.dist(pa,pb))
h=H(); h.apply_file(sys.argv[1], locations=True)
G=max((h.G.subgraph(c) for c in nx.connected_components(h.G)), key=len)
ids=list(G.nodes); tree=cKDTree([h.pos[i] for i in ids])
A = [  # name, lon, lat
 ('Vidigal entrance (Niemeyer)',-43.2355,-22.9930),
 ('Leblon west (Mirante)',-43.2297,-22.9886),
 ('Jardim de Alah (beach)',-43.2135,-22.9861),
 ('Arpoador (Francisco Otaviano)',-43.1925,-22.9868),
 ('Lagoa south (Corte do Cantagalo)',-43.1960,-22.9770),
 ('Lagoa north (Humaita)',-43.2000,-22.9580),
 ('Copacabana Posto 6',-43.1880,-22.9850),
 ('Leme (Av. Atlantica end)',-43.1690,-22.9630),
 ('Botafogo beach',-43.1800,-22.9465),
 ('Largo do Machado / Flamengo',-43.1780,-22.9310),
 ('Marina da Gloria',-43.1700,-22.9200),
 ('Santos Dumont terminal',-43.1655,-22.9105),
 ('Cinelandia',-43.1760,-22.9105),
 ('Lapa (Arcos)',-43.1800,-22.9130),
 ('Praca XV',-43.1740,-22.9030),
 ('Praca Maua',-43.1810,-22.8960),
]
P={}
for n,lo,la in A:
    xy=T.transform(lo,la); d,i=tree.query(xy); P[n]=(ids[i],xy)
    print(f'{n:34s} E{xy[0]:.0f} N{xy[1]:.0f}  snap {d:.0f} m')
legs=[(0,1),(1,2),(2,3),(3,6),(6,7),(7,8),(8,9),(9,10),(10,11),(11,12),(12,14),(14,15),(12,13),(2,4),(4,5),(5,8),(3,4),(0,15),(0,7),(1,5)]
print()
for a,b in legs:
    na,nb=A[a][0],A[b][0]
    r=nx.shortest_path_length(G,P[na][0],P[nb][0],weight='w')
    c=math.dist(P[na][1],P[nb][1])
    print(f'{na:34s} -> {nb:34s} road {r/1000:5.2f} km  crow {c/1000:5.2f} km')
