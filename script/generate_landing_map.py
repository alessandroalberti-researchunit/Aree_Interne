"""
Genera assets/img/italia-snai.svg per la landing: regioni e 128 aree SNAI per stato.
"""
import os
import geopandas as gpd

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
R = lambda *p: os.path.join(ROOT, *p)
W = 760  # larghezza del viewBox

aree = gpd.read_file(R('geo', 'aree-snai-perimetri.geojson')).to_crs(3035)
com = gpd.read_file(R('DATA', 'comuni_italia.geojson'))
com['geometry'] = com.geometry.make_valid()
reg = com.to_crs(3035).dissolve('reg_name').reset_index()

x0, y0, x1, y1 = reg.total_bounds
k = W / (x1 - x0)
H = round((y1 - y0) * k)

def path(g, tol, amin):
    d = ''
    for p in getattr(g.simplify(tol), 'geoms', [g.simplify(tol)]):
        if p.geom_type == 'Polygon' and p.area > amin:
            d += 'M' + 'L'.join(f'{(x-x0)*k:.1f} {(y1-y)*k:.1f}' for x, y in p.exterior.coords[:-1]) + 'Z'
    return d

out = [f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="-2 -2 {W+4} {H+4}">',
       '<g fill="#17626A" stroke="#0B4A50" stroke-width="1.6" stroke-linejoin="round">']
out += [f'<path d="{path(g, 1200, 4e6)}"/>' for g in reg.geometry]
out.append('</g>')
STILI = {'SI': 'fill="#3FD6AC"', 'CONF': 'fill="#8DB8F5"', 'NO': 'fill="#F28A48"',
         '1420': 'fill="#B9C6C7" fill-opacity=".45" stroke="#DCE5E5" stroke-dasharray="3 2"'}
for st, stile in STILI.items():
    sub = aree[aree.status == st]
    print(st, len(sub))
    out.append(f'<g {stile}>' + ''.join(f'<path d="{path(g, 700, 1e6)}"/>' for g in sub.geometry) + '</g>')
out.append('</svg>')
os.makedirs(R('assets', 'img'), exist_ok=True)
with open(R('assets', 'img', 'italia-snai.svg'), 'w', encoding='utf-8') as f:
    f.write('\n'.join(out))
print(f'viewBox {W}x{H}, {os.path.getsize(R("assets", "img", "italia-snai.svg"))/1024:.0f} KB')
