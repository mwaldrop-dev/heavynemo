// Loads the bridge the way HeavyDB will, buffers a 10 x 10 square, a square with a hole and a
// null row, then clips them, and checks the areas. usage: bridge_test <path to libcugeo_bridge.so>
#include "cugeo_bridge.h"

#include <dlfcn.h>
#include <cmath>
#include <cstdio>
#include <vector>

int main(int argc, char** argv) {
  void* lib = dlopen(argv[argc - 1], RTLD_NOW | RTLD_LOCAL | RTLD_DEEPBIND);
  if (!lib) {
    std::printf("dlopen: %s\n", dlerror());
    return 1;
  }
  auto buffer = reinterpret_cast<decltype(&cugeo_bridge_buffer)>(dlsym(lib, "cugeo_bridge_buffer"));
  auto release = reinterpret_cast<decltype(&cugeo_bridge_release)>(dlsym(lib, "cugeo_bridge_release"));
  std::vector<double> coords;
  auto square = [&](double lo, double hi, bool cw) {
    const double ccw_x[] = {lo, hi, hi, lo, lo}, ccw_y[] = {lo, lo, hi, hi, lo};
    for (int i = 0; i < 5; ++i) {
      const int k = cw ? 4 - i : i;
      coords.insert(coords.end(), {ccw_x[k], ccw_y[k], 0, 0});
    }
  };
  square(0, 10, false);                       // row 0
  square(0, 100, false), square(40, 60, true);  // row 1, 20 x 20 hole; row 2 is null
  const uint8_t valid[] = {1, 1, 0}, families[] = {3, 3, 3};
  const uint64_t row_parts[] = {0, 1, 2, 2}, part_rings[] = {0, 1, 3},
                 ring_vertices[] = {0, 5, 10, 15};
  cugeo_bridge_input in{3, 2, 3, 15, valid, families, row_parts, part_rings, ring_vertices, coords.data()};
  // 8 segments per quarter circle: the area of a 32-sided polygon of radius 1.
  const double disc = 16 * std::sin(2 * M_PI / 32);
  const double want[] = {100 + 40 + disc, 10000 + 400 + disc - 18 * 18, 0};
  int bad = 0;
  for (uint64_t batch : {100u, 1u}) {
    cugeo_bridge_output out;
    char error[512] = "";
    if (buffer(&in, 1.0, 8, UINT64_C(1) << 30, batch, &out, error, sizeof(error))) {
      std::printf("FAILED %s\n", error);
      return 1;
    }
    for (uint64_t r = 0; r < out.rows; ++r) {
      double area = 0;
      for (int64_t p = out.row_parts[r]; p < out.row_parts[r + 1]; ++p) {
        for (int64_t g = out.part_rings[p]; g < out.part_rings[p + 1]; ++g) {
          for (int64_t v = out.ring_vertices[g]; v + 1 < out.ring_vertices[g + 1]; ++v) {
            area += (out.x[v + 1] * out.y[v] - out.x[v] * out.y[v + 1]) / 2;  // clockwise shells
          }
        }
      }
      const bool ok = std::fabs(area - want[r]) < 1e-9 * (1 + want[r]);
      bad += !ok;
      std::printf("batch %llu row %llu area %.12f want %.12f %s\n",
                  (unsigned long long)batch, (unsigned long long)r, area, want[r], ok ? "ok" : "BAD");
    }
    std::printf("batches %llu upload %.2f buffer %.2f download %.2f ms peak %.1f MiB\n",
                (unsigned long long)out.batches, out.upload_ms, out.compute_ms, out.download_ms,
                out.device_peak_bytes / 1048576.0);
    release(&out);
  }
  // Clip the same rows with: 0 a square over the hole's corner and row 0's corner, 1 a square
  // that only touches row 0's side, 2 a square far away, 3 null.
  auto intersection = reinterpret_cast<decltype(&cugeo_bridge_intersection)>(
      dlsym(lib, "cugeo_bridge_intersection"));
  coords.clear();
  square(0, 10, false), square(0, 100, false), square(40, 60, true);
  const auto left_coords = coords;
  coords.clear();
  square(5, 50, false);
  for (double v : {-5., 0., 0., 0., 0., 0., 0., 0., 0., 5., 0., 0., -5., 5., 0., 0., -5., 0., 0., 0.}) {
    coords.push_back(v);
  }
  square(500, 510, false);
  const uint8_t valid4[] = {1, 1, 1, 0}, families4[] = {3, 3, 3, 3};
  const uint64_t row_parts4[] = {0, 1, 2, 3, 3}, part_rings4[] = {0, 1, 2, 3},
                 ring_vertices4[] = {0, 5, 10, 15};
  in.coords = left_coords.data();
  cugeo_bridge_input zones{4, 3, 3, 15, valid4, families4, row_parts4, part_rings4, ring_vertices4, coords.data()};
  // {left, right, area}
  const double pairs[][3] = {{0, 0, 25}, {0, 1, 0}, {1, 0, 45 * 45 - 10 * 10}, {1, 1, 0}};
  for (uint64_t batch : {100u, 1u}) {
    cugeo_bridge_output out;
    char error[512] = "";
    if (intersection(&in, &zones, UINT64_C(1) << 30, batch, &out, error, sizeof(error))) {
      std::printf("FAILED %s\n", error);
      return 1;
    }
    bad += out.rows != 4;
    for (uint64_t r = 0; r < out.rows; ++r) {
      double area = 0;
      for (int64_t g = out.part_rings[out.row_parts[r]]; g < out.part_rings[out.row_parts[r + 1]]; ++g) {
        for (int64_t v = out.ring_vertices[g]; v + 1 < out.ring_vertices[g + 1]; ++v) {
          area += (out.x[v + 1] * out.y[v] - out.x[v] * out.y[v + 1]) / 2;
        }
      }
      const bool ok = r < 4 && out.left_rows[r] == pairs[r][0] && out.right_rows[r] == pairs[r][1] &&
                      std::fabs(area - pairs[r][2]) < 1e-9;
      bad += !ok;
      std::printf("clip batch %llu pair (%llu, %llu) area %.12f %s\n", (unsigned long long)batch,
                  (unsigned long long)out.left_rows[r], (unsigned long long)out.right_rows[r], area, ok ? "ok" : "BAD");
    }
    release(&out);
  }
  std::puts(bad ? "FAILED" : "PASSED");
  return bad != 0;
}
