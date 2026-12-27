# Running cuGeo inside HeavyDB: summary of changes

> **Status, 2026-12-27:** Superseded: this describes our first prototype (`cugeo_buffer`, `cugeo_intersection`). The work moved onto HeavyDB pull request 1115; see report 3 and heavydb-patches/.

2026-12-25

A prototype branch of HeavyDB runs NVIDIA’s cuGeo geometry library on the GPU, inside the server. On 9.6 million real buildings it buffers shapes 6.5 times faster than `ST_Buffer` and clips them 10.3 times faster than `ST_Intersection`, with matching results. The branch is six commits on top of `e8a053102` (10.1.0dev).

## What was added

Two table functions process a whole column on the GPU in one call:

- `cugeo_buffer` takes an id and shape column and a distance, and returns the buffered shapes.
- `cugeo_intersection` takes two layers, finds every pair that intersects, and returns both ids and the clipped shape.

```sql
SELECT SUM(ST_Area(geom))
FROM TABLE(cugeo_intersection(
  CURSOR(SELECT id, g FROM buildings),
  CURSOR(SELECT id, g FROM neighbourhoods)));
```

HeavyDB does not link to cuGeo. The functions load a small separate library (`libcugeo_bridge.so`) on first use. If it is missing, the server still runs and only these functions return an error.

## Results

Whole-query times on a laptop RTX 5000 Ada (16 GB), with cuGeo held to 4 GB of GPU memory. The data is New York area buildings from Overture Maps. The CPU functions ran on tables split so they could use every core.

| Buildings | ST_Buffer | cugeo_buffer | Faster by | ST_Intersection | cugeo_intersection | Faster by |
|---|---|---|---|---|---|---|
| 100,000 | 0.66 s | 0.16 s | 4.2x | 0.59 s | 0.13 s | 4.5x |
| 1,000,000 | 9.2 s | 1.4 s | 6.4x | 2.4 s | 0.32 s | 7.4x |
| 4,000,000 | 47.7 s | 6.1 s | 7.9x | 2.6 s | 0.71 s | 3.7x |
| 9,634,452 | 118.9 s | 18.3 s | 6.5x | 22.6 s | 2.2 s | 10.3x |

At 10,000 buildings, clipping was 2.3 times faster and buffering was slower than `ST_Buffer`.

Every area was compared with HeavyDB’s own result, and samples of the shapes were compared with GEOS. Two buffered buildings out of 9.6 million differ from `ST_Buffer`, and for both cuGeo agrees with GEOS run directly. In one, `ST_Buffer` fills a 6 m² courtyard gap that should remain.

## Changes to HeavyDB’s code

About 1,100 lines were added across 11 files. Roughly 760 of them are the two new functions and the bridge header. The last column shows which changes could be useful without cuGeo.

| Area | Change | Why | Useful without cuGeo? |
|---|---|---|---|
| `ColumnarResults.cpp` | Lines and polygons go to table functions as raw coordinates, not as text that is written and parsed again. Points still use text. | The text step ran twice for every shape. | Yes |
| `ColumnarResults.cpp` | Threads write shapes in blocks of 4,096, not one lock per shape. | Threads queued for one mutex. This cut the handover of 9.6 million shapes from about 11 s to 1 s. | Yes |
| `ArrayOps.cpp`, `AreaPerimeter.h`, `NativeCodegen.cpp`, `Execute.cpp` | `ST_Area`, `ST_Perimeter` and GPU projection accept polygons returned by a table function. | These queries aborted the server before. | Yes |
| `CudaMgr.cpp` | HeavyDB uses the GPU’s primary CUDA context, not one of its own. | cuGeo and HeavyDB share one context in the same process. | Only for other CUDA libraries |
| `CuGeoTableFunctions.cpp` and `.h`, `TableFunctionsFactory.cpp`, `CMakeLists.txt` | The two functions, their registration and the build entries. | New feature. | No |

Two parts of the new functions matter most for speed and safety:

- **Batches:** rows go through the GPU in batches, and a batch that does not fit in the memory limit is halved and retried.
- **Skipping:** clipping leaves out shapes that are clearly outside the other layer before copying to the GPU. That halved the 9.6 million time, from 4.3 s to 2.2 s.

## Limits of the prototype

- HeavyDB’s own test suite has not been built or run on this branch. The checks so far are the comparisons above and a set of edge cases (NULLs, holes, multipolygons, empty inputs).
- `ST_Buffer` and `ST_Intersection` are unchanged. A query has to call the new functions by name.
- Shapes must be uncompressed (`ENCODING NONE`) polygons or multipolygons, and ids must be `INTEGER`.
- It uses one GPU and runs one cuGeo call at a time.
- Shapes pass through CPU memory on the way to cuGeo and back.
- cuGeo has its own memory limit, separate from HeavyDB’s buffer pool. On this laptop, a separate cuGeo benchmark allowed 12.5 GB hung the GPU, so the code caps it at 8.8 GB.
- cuGeo is a developer preview (0.1.0) built with CUDA 13. HeavyDB was built with CUDA 12.9.

## Questions for the HeavyDB developers

1. Would you take the `ColumnarResults` and table function polygon changes on their own?
2. Is moving to the primary CUDA context acceptable, and what else could it affect?
3. Should the planner send large `ST_Buffer` and `ST_Intersection` queries to the GPU automatically, or should these stay separate functions?
4. Could cuGeo draw its memory from HeavyDB’s GPU buffer pool, and read columns already on the GPU?

Fuller benchmarks are in [What cuGeo could add to HeavyDB](https://claude.ai/artifact/DpAy47WoRqtUrKr54kc7Gy).
