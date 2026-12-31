from pathlib import Path
import json, shapefile, shapely as sh
from shapely.geometry import shape, mapping, box
from shapely.ops import unary_union
base=Path(__file__).resolve().parents[1]
out=base/'public/map.json'
cache=base/'cache'
states=[shape(s.__geo_interface__).buffer(0).simplify(.014) for s in shapefile.Reader(str(cache/'Admin2')).shapes()]
bounds=box(42,-10,122,57)
neighbors=[]
for f in json.loads((cache/'countries.geojson').read_bytes())['features']:
    if f['properties']['ADMIN']=='India':continue
    g=shape(f['geometry'])
    if g.intersects(bounds):
        neighbors.append(g.buffer(0).intersection(bounds).simplify(.03))
def polygons(geom):
    if geom.geom_type=='Polygon':
        if geom.area>.0002: yield [[round(x,3),round(y,3)] for x,y,*rest in geom.exterior.coords]
    elif hasattr(geom,'geoms'):
        for g in geom.geoms: yield from polygons(g)
data={k:[p for g in geoms for p in polygons(g)] for k,geoms in [('states',states),('world',neighbors)]}
out.write_text(json.dumps(data,separators=(',',':')))
print(out.stat().st_size,len(states))
