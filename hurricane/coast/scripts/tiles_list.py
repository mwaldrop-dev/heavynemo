"""List NOAA's Florida photo tiles for Hurricane Helene (names and sizes only) -> data/tiles.csv"""
from coast import D
import urllib.request, urllib.parse, re, csv, xml.etree.ElementTree as E
from concurrent.futures import ThreadPoolExecutor
B = "https://noaa-eri-pds.s3.amazonaws.com/"; NS = "{http://s3.amazonaws.com/doc/2006-03-01/}"
def ls(prefix, delim=""):
    tok, keys, pre = None, [], []
    while True:
        q = {"list-type": "2", "prefix": prefix}
        if delim: q["delimiter"] = delim
        if tok: q["continuation-token"] = tok
        r = E.fromstring(urllib.request.urlopen(B + "?" + urllib.parse.urlencode(q), timeout=60).read())
        keys += [(c.find(NS + "Key").text, int(c.find(NS + "Size").text)) for c in r.iter(NS + "Contents")]
        pre += [p.find(NS + "Prefix").text for p in r.iter(NS + "CommonPrefixes")]
        t = r.find(NS + "NextContinuationToken")
        if t is None: return keys, pre
        tok = t.text
_, pre = ls("2024_Hurricane_Helene/", "/")
want = [p for p in pre if (m := re.search(r"/(\d{8}[a-z])_RGB/", p)) and "20240927a" <= m[1] <= "20241002c"]
print("all prefixes", [p.split("/")[1] for p in pre]); rows = []; odd = {}
with ThreadPoolExecutor(8) as ex:
    for p, (ks, _) in zip(want, ex.map(ls, want)):
        n = 0
        for k, s in ks:
            m = re.search(r"/(\d{8}[a-z])_RGB/.*?C(\d{3})(\d\d)(\d\d)w(\d\d)(\d\d)(\d\d)n\.tif$", k)
            if not m: odd[k.rsplit(".", 1)[-1]] = odd.get(k.rsplit(".", 1)[-1], 0) + 1; continue
            g = [int(x) for x in m.groups()[1:]]; n += 1
            rows.append((m[1], k, s, -(g[0] + g[1] / 60 + g[2] / 3600), g[3] + g[4] / 60 + g[5] / 3600))
        print(p.split("/")[1], n, "tiles", round(sum(r[2] for r in rows if r[0] == p.split("/")[1][:9]) / 1e9, 1), "GB")
csv.writer(open(D + "data/tiles.csv", "w", newline="")).writerows([("flight", "key", "bytes", "west", "north")] + rows)
print("total", len(rows), round(sum(r[2] for r in rows) / 1e12, 3), "TB; other files", odd)
