"""The demo's queries, those of the use cases, and two for "How it works". Only integers ever go into the SQL."""
import numpy as np

METRES, SEGMENTS = 500.0, 8
CANDIDATES = 1000                                       # enough for 50 tiles that do not overlap


def ints(values):
    return ",".join(str(int(v)) for v in values)


TILES, CASES = ("demo_tiles", "tile_id"), ("demo_use_cases", "use_case")   # where the asked fingerprint is stored


def search_sql(tile, limit, where=TILES):
    """Every tile against the chosen tile's (or use case's) stored fingerprint. A literal array would send this to the CPU."""
    return f"""SELECT /*+ loop_join_inner_table_max_num_rows(1000000), allow_loop_join */
  t.tile_id, DOT_PRODUCT(t.fingerprint, p.fingerprint) AS similarity
FROM demo_tiles t, {where[0]} p
WHERE p.{where[1]} = {int(tile)}
ORDER BY similarity DESC LIMIT {int(limit)}"""


def pick(ids, row, col, size, chosen, count):
    """Best first, dropping tiles that overlap the chosen tile (or any of several) or a better match. Returns the kept ids."""
    kept, at = [], [(int(row[i]), int(col[i])) for i in np.atleast_1d(chosen)]
    for i in ids:
        r, c = int(row[i]), int(col[i])
        if all(abs(r - y) >= size or abs(c - x) >= size for y, x in at):
            kept.append(int(i))
            at.append((r, c))
            if len(kept) == count:
                break
    return kept


def inside_sql(tiles):
    """Buildings whose centroid is in a matched tile. The tiles do not overlap, so each building counts once."""
    return f"""SELECT c.tile_id, COUNT(*) AS buildings, SUM(b.area) AS footprint_m2
FROM demo_tile_cells c JOIN demo_buildings b ON b.cell = c.cell
WHERE c.tile_id IN ({ints(tiles)})
GROUP BY c.tile_id"""


def reach_for(metres):
    """Cells to look around a tile: the distance and at least 1.28 km more, because a building is filed by its centre."""
    return int(np.ceil(metres / 640)) + 2


def near_cells(tiles, row, col, size, reach=3):
    """Cells within `reach` cells (1.9 km) of a matched tile: every building that could touch the 500 m zone."""
    w, out = size // 64, set()
    for i in tiles:
        r, c = int(row[i]) // 64 + 10, int(col[i]) // 64 + 10
        out.update(1000 * y + x for y in range(max(r - reach, 0), r + w + reach) for x in range(max(c - reach, 0), c + w + reach))
    return sorted(out)


def nearby_sql(tiles, cells, metres=METRES):
    """cuGeo buffers the matched tiles (by 500 m unless told otherwise) and finds every building touching a buffer. GROUP BY gives each once.

    Joining this result back to demo_buildings for the areas stops the server (RelAlgOptimizer.cpp:1004, "Check
    failed"), so the page adds up the areas itself from the ids."""
    return f"""SELECT right_id FROM TABLE(tf_cugeo_st_intersection_join(
  CURSOR(SELECT id, geom FROM TABLE(tf_cugeo_st_buffer_by_id(
    CURSOR(SELECT tile_id, footprint FROM demo_tiles WHERE tile_id IN ({ints(tiles)})), {float(metres)}, {SEGMENTS}))),
  CURSOR(SELECT id, g FROM demo_buildings WHERE cell IN ({ints(cells)}))))
GROUP BY right_id"""


def pairs_sql(tiles, cells, metres=METRES):
    """As nearby_sql, but every pair of a matched tile and a building near it, so each tile gets its own count."""
    return nearby_sql(tiles, cells, metres).replace("SELECT right_id", "SELECT left_id, right_id", 1).removesuffix("\nGROUP BY right_id")


def known_sql(case, tiles):
    """Which of the tiles have a known site of the use case."""
    return f"""SELECT tile_id, known, covered, name, main_use, main_covered FROM demo_known
WHERE use_case = {int(case)} AND tile_id IN ({ints(tiles)})"""


def nearby_exact(tiles, row, col, size, ulx, uly, geoms, metres=METRES):
    """The same count worked out by GEOS, from the same buffer shape (8 segments per quarter circle)."""
    import shapely

    r, c = row[tiles].astype(float), col[tiles].astype(float)
    b = shapely.box(ulx + 10 * c, uly - 10 * (r + size), ulx + 10 * (c + size), uly - 10 * r)
    zones = shapely.buffer(b, metres, quad_segs=SEGMENTS)
    hit = shapely.STRtree(geoms).query(zones, predicate="intersects")[1]
    return np.unique(hit)


def scores_sql(tile, where=TILES):
    """The same comparison as search_sql, but every score comes back instead of the best ones."""
    return f"""SELECT /*+ loop_join_inner_table_max_num_rows(1000000), allow_loop_join */
  t.tile_id, DOT_PRODUCT(t.fingerprint, p.fingerprint) AS similarity
FROM demo_tiles t, {where[0]} p
WHERE p.{where[1]} = {int(tile)}"""


def zones_sql(tiles, metres=METRES):
    """The areas around the matches, as nearby_sql makes them, returned instead of passed on."""
    return f"""SELECT id, geom FROM TABLE(tf_cugeo_st_buffer_by_id(
  CURSOR(SELECT tile_id, footprint FROM demo_tiles WHERE tile_id IN ({ints(tiles)})), {float(metres)}, {SEGMENTS}))"""
