/* Plain C interface between HeavyDB and cuGeo's low-level CUDA library.
 *
 * HeavyDB (CUDA 12.9, GCC 11, static libstdc++) loads libcugeo_bridge.so with dlopen, so
 * neither program links against the other's CUDA runtime or C++ library.
 * All spans here are host memory. */
#ifndef CUGEO_BRIDGE_H
#define CUGEO_BRIDGE_H
#include <stdint.h>
#ifdef __cplusplus
extern "C" {
#endif

/* Polygon or multipolygon rows. Coordinates are 4 doubles per vertex (x, y, unused, unused),
 * rings are closed (first vertex repeated last). A null row has no part. */
typedef struct {
  uint64_t rows, parts, rings, vertices;
  const uint8_t* valid;        /* rows: 0 = null */
  const uint8_t* families;     /* rows: 3 polygon, 6 multipolygon */
  const uint64_t* row_parts;   /* rows + 1 */
  const uint64_t* part_rings;  /* parts + 1 */
  const uint64_t* ring_vertices; /* rings + 1 */
  const double* coords;        /* 4 * vertices */
} cugeo_bridge_input;

/* Multipolygon rows, released with cugeo_bridge_release. Rings are closed, shells clockwise. */
typedef struct {
  uint64_t rows, parts, rings, vertices;
  int64_t* row_parts;
  int64_t* part_rings;
  int64_t* ring_vertices;
  double* x;
  double* y;
  /* intersection only: the input rows each output row came from, else null */
  uint64_t* left_rows;
  uint64_t* right_rows;
  double upload_ms, pairs_ms, compute_ms, download_ms;
  uint64_t batches, device_peak_bytes;
} cugeo_bridge_output;

/* Buffers every row. device_bytes caps cuGeo's own GPU memory. When a batch does not fit the
 * cap it is halved and retried. Returns 0, or nonzero with a message in error. */
int cugeo_bridge_buffer(const cugeo_bridge_input* in,
                        double distance,
                        uint32_t quadrant_segments,
                        uint64_t device_bytes,
                        uint64_t batch_rows,
                        cugeo_bridge_output* out,
                        char* error,
                        uint64_t error_size);
/* Finds every pair of rows that intersect, and gives the polygonal part of their intersection.
 * A pair that only touches has no part. Null and empty rows pair with nothing. The right side
 * stays on the GPU throughout, the left side goes through in batches, so put the larger side
 * left. Output rows are ordered by left row, then right row. */
int cugeo_bridge_intersection(const cugeo_bridge_input* left,
                              const cugeo_bridge_input* right,
                              uint64_t device_bytes,
                              uint64_t batch_rows,
                              cugeo_bridge_output* out,
                              char* error,
                              uint64_t error_size);
void cugeo_bridge_release(cugeo_bridge_output* out);

#ifdef __cplusplus
}
#endif
#endif
