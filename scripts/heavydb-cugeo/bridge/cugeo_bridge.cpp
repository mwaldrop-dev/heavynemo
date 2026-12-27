#include "cugeo_bridge.h"

#include <cugeo/geometry/cuda/cuda_interop.h>

#include <algorithm>
#include <chrono>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <memory>
#include <mutex>
#include <stdexcept>
#include <string>
#include <utility>
#include <vector>

namespace {

using Clock = std::chrono::steady_clock;
double ms_since(Clock::time_point t) {
  return std::chrono::duration<double, std::milli>(Clock::now() - t).count();
}

struct CapacityError : std::runtime_error {
  using std::runtime_error::runtime_error;
};

void check(cugeo_geometry_cuda_status status,
           const cugeo_geometry_cuda_diagnostic& diagnostic,
           const char* step) {
  if (status == CUGEO_GEOMETRY_CUDA_SUCCESS) {
    return;
  }
  const std::string message = std::string("cuGeo ") + step + " failed (status " +
                              std::to_string(status) + "): " + diagnostic.message;
  if (status == CUGEO_GEOMETRY_CUDA_CAPACITY) {
    throw CapacityError(message);
  }
  throw std::runtime_error(message);
}

void check_cuda(CUresult result, const char* step) {
  if (result != CUDA_SUCCESS) {
    throw std::runtime_error(std::string("CUDA ") + step + " failed with code " +
                             std::to_string(static_cast<int>(result)));
  }
}

struct Geometry {
  cugeo_geometry_cuda_geometry* value{nullptr};
  ~Geometry() { cugeo_geometry_cuda_geometry_release(value); }
};

struct Index {
  cugeo_geometry_cuda_index* value{nullptr};
  ~Index() { cugeo_geometry_cuda_index_release(value); }
};

struct PairCursor {
  cugeo_geometry_cuda_region_pair_cursor* value{nullptr};
  ~PairCursor() { cugeo_geometry_cuda_region_pair_cursor_release(value); }
};

struct Result {
  cugeo_geometry_cuda_result* value{nullptr};
  ~Result() { cugeo_geometry_cuda_result_release(value); }
};

struct DeviceBytes {
  CUdeviceptr value{0};
  explicit DeviceBytes(uint64_t bytes) {
    check_cuda(cuMemAlloc(&value, std::max<uint64_t>(bytes, 1)), "cuMemAlloc");
  }
  ~DeviceBytes() { cuMemFree(value); }
};

struct Exported {
  ArrowSchema schema{};
  ArrowDeviceArray array{};
  ~Exported() {
    if (array.array.release) {
      array.array.release(&array.array);
    }
    if (schema.release) {
      schema.release(&schema);
    }
  }
};

struct Stream {
  CUstream value{nullptr};
  Stream() { check_cuda(cuStreamCreate(&value, CU_STREAM_NON_BLOCKING), "cuStreamCreate"); }
  ~Stream() { cuStreamDestroy(value); }
};

struct CurrentContext {
  explicit CurrentContext(CUcontext context) {
    check_cuda(cuCtxPushCurrent(context), "cuCtxPushCurrent");
  }
  ~CurrentContext() {
    CUcontext popped;
    cuCtxPopCurrent(&popped);
  }
};

template <typename T>
T* grow(T* old, uint64_t count) {
  void* bigger = std::realloc(old, std::max<uint64_t>(count, 1) * sizeof(T));
  if (!bigger) {
    throw std::bad_alloc();
  }
  return static_cast<T*>(bigger);
}

// One context for the life of the process: creating it costs time, and HeavyDB may call often.
std::mutex g_mutex;
cugeo_geometry_cuda_context* g_context{nullptr};
uint64_t g_context_bytes{0};

// Without an allocator cuGeo maps and unmaps GPU memory in every call, which costs more than
// the buffer itself on small batches. This pool keeps freed blocks for the next call, and it can
// never hold more than the cap.
struct Pool {
  CUmemoryPool pool{nullptr};
};

cugeo_geometry_cuda_status pool_allocate(
    void* data, uint64_t bytes, uint64_t, CUstream_st* stream, void** out) {
  CUdeviceptr pointer{0};
  const auto result = cuMemAllocFromPoolAsync(
      &pointer, std::max<uint64_t>(bytes, 1), static_cast<Pool*>(data)->pool, stream);
  *out = reinterpret_cast<void*>(pointer);
  return result == CUDA_SUCCESS               ? CUGEO_GEOMETRY_CUDA_SUCCESS
         : result == CUDA_ERROR_OUT_OF_MEMORY ? CUGEO_GEOMETRY_CUDA_CAPACITY
                                              : CUGEO_GEOMETRY_CUDA_DEVICE_ERROR;
}

void pool_deallocate(void*, void* pointer, uint64_t, uint64_t, CUstream_st* stream) {
  cuMemFreeAsync(reinterpret_cast<CUdeviceptr>(pointer), stream);
}

void pool_release(void* data) {
  auto* pool = static_cast<Pool*>(data);
  cuMemPoolDestroy(pool->pool);
  delete pool;
}

Pool* make_pool(uint64_t device_bytes) {
  check_cuda(cuInit(0), "cuInit");
  CUdevice device;
  check_cuda(cuDeviceGet(&device, 0), "cuDeviceGet");
  CUmemPoolProps props{};
  props.allocType = CU_MEM_ALLOCATION_TYPE_PINNED;
  props.location.type = CU_MEM_LOCATION_TYPE_DEVICE;
  props.location.id = 0;
  props.maxSize = device_bytes;
  auto pool = std::make_unique<Pool>();
  check_cuda(cuMemPoolCreate(&pool->pool, &props), "cuMemPoolCreate");
  cuuint64_t keep = device_bytes;
  check_cuda(cuMemPoolSetAttribute(pool->pool, CU_MEMPOOL_ATTR_RELEASE_THRESHOLD, &keep),
             "cuMemPoolSetAttribute");
  return pool.release();
}

cugeo_geometry_cuda_context* get_context(uint64_t device_bytes) {
  if (g_context && g_context_bytes == device_bytes) {
    return g_context;
  }
  if (g_context) {
    cugeo_geometry_cuda_context_release(g_context);
    g_context = nullptr;
  }
  auto options = CUGEO_GEOMETRY_CUDA_STRUCT_INIT(cugeo_geometry_cuda_context_options);
  options.provider = CUGEO_GEOMETRY_CUDA_PROVIDER_CUDA_CPP;
  options.profile = CUGEO_GEOMETRY_CUDA_PROFILE_POSTGIS;
  options.device_ordinal = 0;
  options.owned_device_bytes = device_bytes;
  options.host_output_bytes = UINT64_C(1) << 30;
  options.output_rows = UINT64_C(1) << 30;
  options.point_tile = UINT64_C(1) << 16;
  options.work_per_launch = UINT64_C(1) << 26;
  auto allocator = CUGEO_GEOMETRY_CUDA_STRUCT_INIT(cugeo_geometry_cuda_device_allocator);
  if (!std::getenv("CUGEO_BRIDGE_NO_POOL")) {
    allocator.user_data = make_pool(device_bytes);
    allocator.allocate = pool_allocate;
    allocator.deallocate = pool_deallocate;
    allocator.release = pool_release;
    options.device_allocator = &allocator;
    options.device_memory_pool = static_cast<Pool*>(allocator.user_data)->pool;
  }
  auto diagnostic = CUGEO_GEOMETRY_CUDA_STRUCT_INIT(cugeo_geometry_cuda_diagnostic);
  check(cugeo_geometry_cuda_context_create(
            CUGEO_GEOMETRY_CUDA_CONTRACT_DIGEST, &options, &g_context, &diagnostic),
        diagnostic,
        "context_create");
  g_context_bytes = device_bytes;
  return g_context;
}

cugeo_geometry_cuda_geometry_identity make_identity(uint64_t version) {
  cugeo_geometry_cuda_geometry_identity identity{};
  identity.hi = 1;
  identity.lo = version;
  identity.assurance = CUGEO_GEOMETRY_CUDA_ASSURANCE_MISSING;
  return identity;
}

std::vector<uint64_t> rebased(const uint64_t* offsets, uint64_t first, uint64_t last) {
  std::vector<uint64_t> result(offsets + first, offsets + last + 1);
  const uint64_t base = result.front();
  for (auto& value : result) {
    value -= base;
  }
  return result;
}

// Appends the offsets of one exported list level, continuing from the rows already held.
void append_offsets(int64_t*& held, uint64_t held_count, uint64_t held_children,
                    const ArrowArray& list) {
  if (list.offset != 0) {
    throw std::runtime_error("cuGeo export returned a sliced array");
  }
  held = grow(held, held_count + list.length + 1);
  int64_t* to = held + held_count;
  check_cuda(cuMemcpyDtoH(to,
                          reinterpret_cast<CUdeviceptr>(list.buffers[1]),
                          (list.length + 1) * sizeof(int64_t)),
             "offset copy");
  for (int64_t i = 0; i <= list.length; ++i) {
    to[i] += held_children;
  }
}

// Rows [first, last) of a host layer as a geometry on the GPU.
void upload_rows(cugeo_geometry_cuda_context* context,
                 const cugeo_bridge_input& in,
                 uint64_t first,
                 uint64_t last,
                 uint64_t version,
                 Geometry& geometry) {
  auto diagnostic = CUGEO_GEOMETRY_CUDA_STRUCT_INIT(cugeo_geometry_cuda_diagnostic);
  const uint64_t rows = last - first;
  const auto row_parts = rebased(in.row_parts, first, last);
  const uint64_t part0 = in.row_parts[first], part1 = in.row_parts[last];
  const auto part_rings = rebased(in.part_rings, part0, part1);
  const uint64_t ring0 = in.part_rings[part0], ring1 = in.part_rings[part1];
  const auto ring_vertices = rebased(in.ring_vertices, ring0, ring1);
  const uint64_t vertex0 = in.ring_vertices[ring0], vertex1 = in.ring_vertices[ring1];
  std::vector<uint8_t> states(rows), dimensions(rows, CUGEO_GEOMETRY_CUDA_XY);
  for (uint64_t i = 0; i < rows; ++i) {
    states[i] = !in.valid[first + i]                  ? CUGEO_GEOMETRY_CUDA_NULL
                : row_parts[i] == row_parts[i + 1]    ? CUGEO_GEOMETRY_CUDA_EMPTY
                                                      : CUGEO_GEOMETRY_CUDA_NONEMPTY;
  }
  auto desc = CUGEO_GEOMETRY_CUDA_STRUCT_INIT(cugeo_geometry_cuda_geometry_desc);
  desc.kind = CUGEO_GEOMETRY_CUDA_REGION;
  desc.rows = rows;
  desc.parts = part1 - part0;
  desc.rings = ring1 - ring0;
  desc.vertices = vertex1 - vertex0;
  desc.coordinate_stride_bytes = 32;
  desc.coordinates_bytes = desc.vertices * 32;
  desc.states_bytes = desc.dimensions_bytes = desc.families_bytes = rows;
  desc.row_parts_bytes = row_parts.size() * 8;
  desc.part_rings_bytes = part_rings.size() * 8;
  desc.ring_coordinates_bytes = ring_vertices.size() * 8;
  desc.coordinates = in.coords + vertex0 * 4;
  desc.states = states.data();
  desc.dimensions = dimensions.data();
  desc.families = in.families + first;
  desc.row_parts = row_parts.data();
  desc.part_rings = part_rings.data();
  desc.ring_coordinates = ring_vertices.data();
  desc.identity = make_identity(version);
  check(cugeo_geometry_cuda_geometry_upload(context, &desc, &geometry.value, &diagnostic),
        diagnostic,
        "upload");
}

// Appends a result to the host output. Nothing after the export can run out of GPU memory, so a
// batch that is retried has never been appended.
void download_rows(cugeo_geometry_cuda_context* context,
                   cugeo_geometry_cuda_geometry* geometry,
                   uint64_t rows,
                   cugeo_bridge_output& out) {
  auto diagnostic = CUGEO_GEOMETRY_CUDA_STRUCT_INIT(cugeo_geometry_cuda_diagnostic);
  auto stats = CUGEO_GEOMETRY_CUDA_STRUCT_INIT(cugeo_geometry_cuda_stats);
  auto request = CUGEO_GEOMETRY_CUDA_STRUCT_INIT(cugeo_geometry_cuda_cuda_geometry_export_desc);
  request.encoding = CUGEO_GEOMETRY_CUDA_GEOMETRY_EXPORT_GEOARROW;
  request.row_count = rows;
  request.geometry_type = 6;  // multipolygon: a one-part row is written as one polygon
  Exported exported;
  check(cugeo_geometry_cuda_geometry_export_arrow_device(context,
                                                         geometry,
                                                         &request,
                                                         &exported.schema,
                                                         &exported.array,
                                                         nullptr,
                                                         &stats,
                                                         &diagnostic),
        diagnostic,
        "export");
  const ArrowArray& row_list = exported.array.array;
  const ArrowArray& part_list = *row_list.children[0];
  const ArrowArray& ring_list = *part_list.children[0];
  const ArrowArray& points = *ring_list.children[0];
  if (exported.array.sync_event) {
    check_cuda(cuEventSynchronize(*static_cast<CUevent*>(exported.array.sync_event)),
               "export wait");
  }
  if (static_cast<uint64_t>(row_list.length) != rows || points.offset != 0) {
    throw std::runtime_error("cuGeo export returned an unexpected layout");
  }
  append_offsets(out.row_parts, out.rows, out.parts, row_list);
  append_offsets(out.part_rings, out.parts, out.rings, part_list);
  append_offsets(out.ring_vertices, out.rings, out.vertices, ring_list);
  out.x = grow(out.x, out.vertices + points.length);
  out.y = grow(out.y, out.vertices + points.length);
  if (points.length > 0) {
    check_cuda(cuMemcpyDtoH(out.x + out.vertices,
                            reinterpret_cast<CUdeviceptr>(points.children[0]->buffers[1]),
                            points.length * sizeof(double)),
               "x copy");
    check_cuda(cuMemcpyDtoH(out.y + out.vertices,
                            reinterpret_cast<CUdeviceptr>(points.children[1]->buffers[1]),
                            points.length * sizeof(double)),
               "y copy");
  }
  out.rows += rows;
  out.parts += part_list.length;
  out.rings += ring_list.length;
  out.vertices += points.length;
}

void buffer_batch(cugeo_geometry_cuda_context* context,
                  CUcontext cuda_context,
                  CUstream stream,
                  const cugeo_bridge_input& in,
                  uint64_t first,
                  uint64_t last,
                  double distance,
                  uint32_t quadrant_segments,
                  cugeo_bridge_output& out) {
  auto diagnostic = CUGEO_GEOMETRY_CUDA_STRUCT_INIT(cugeo_geometry_cuda_diagnostic);
  auto start = Clock::now();
  Geometry input;
  upload_rows(context, in, first, last, 1, input);
  const double upload_ms = ms_since(start);

  start = Clock::now();
  auto derive = CUGEO_GEOMETRY_CUDA_STRUCT_INIT(cugeo_geometry_cuda_cuda_geometry_derive_desc);
  derive.operation = CUGEO_GEOMETRY_CUDA_GEOMETRY_DERIVE_BUFFER;
  derive.distance = distance;
  derive.quadrant_segments = quadrant_segments;
  derive.identity = make_identity(2);
  derive.cuda_context = cuda_context;
  derive.device_ordinal = 0;
  derive.producer_stream = stream;
  auto stats = CUGEO_GEOMETRY_CUDA_STRUCT_INIT(cugeo_geometry_cuda_stats);
  Geometry buffered;
  check(cugeo_geometry_cuda_geometry_derive_device(
            context, input.value, &derive, &buffered.value, &stats, &diagnostic),
        diagnostic,
        "buffer");
  const double compute_ms = ms_since(start);

  start = Clock::now();
  download_rows(context, buffered.value, last - first, out);
  out.batches++;
  out.upload_ms += upload_ms;
  out.compute_ms += compute_ms;
  out.download_ms += ms_since(start);
}

void prepare_index(cugeo_geometry_cuda_context* context,
                   const Geometry& geometry,
                   uint64_t rows,
                   Index& index) {
  auto diagnostic = CUGEO_GEOMETRY_CUDA_STRUCT_INIT(cugeo_geometry_cuda_diagnostic);
  auto stats = CUGEO_GEOMETRY_CUDA_STRUCT_INIT(cugeo_geometry_cuda_stats);
  // Pairs are found by shape alone, but an index always carries a key per row: the row number.
  auto keys = CUGEO_GEOMETRY_CUDA_STRUCT_INIT(cugeo_geometry_cuda_group_keys);
  keys.form = CUGEO_GEOMETRY_CUDA_GROUP_KEYS_ROW_ORDINALS;
  keys.rows = rows;
  check(cugeo_geometry_cuda_index_prepare(
            context, geometry.value, &keys, &index.value, &stats, &diagnostic),
        diagnostic,
        "index");
}

using Pair = std::pair<uint64_t, uint64_t>;

std::vector<Pair> intersecting_pairs(cugeo_geometry_cuda_context* context,
                                     const Index& left,
                                     const Index& right,
                                     uint64_t left_rows) {
  constexpr uint64_t page_capacity = UINT64_C(1) << 20;
  auto diagnostic = CUGEO_GEOMETRY_CUDA_STRUCT_INIT(cugeo_geometry_cuda_diagnostic);
  auto stats = CUGEO_GEOMETRY_CUDA_STRUCT_INIT(cugeo_geometry_cuda_stats);
  auto request = CUGEO_GEOMETRY_CUDA_STRUCT_INIT(cugeo_geometry_cuda_region_pair_request);
  request.operation = CUGEO_GEOMETRY_CUDA_INTERSECTS;
  request.key_relation = CUGEO_GEOMETRY_CUDA_REGION_PAIR_KEY_NONE;
  request.left_count = left_rows;
  request.expected_left_identity = make_identity(1);
  request.expected_right_identity = make_identity(3);
  PairCursor cursor;
  check(cugeo_geometry_cuda_region_pair_cursor_create(
            context, left.value, right.value, &request, &cursor.value, &stats, &diagnostic),
        diagnostic,
        "pair search");
  std::vector<Pair> pairs;
  std::vector<uint64_t> lefts, rights;
  while (true) {
    Result page;
    check(cugeo_geometry_cuda_region_pair_cursor_next(
              cursor.value, page_capacity, &page.value, &stats, &diagnostic),
          diagnostic,
          "pair page");
    auto info = CUGEO_GEOMETRY_CUDA_STRUCT_INIT(cugeo_geometry_cuda_result_info);
    check(cugeo_geometry_cuda_result_get_info(page.value, &info, &diagnostic),
          diagnostic,
          "pair page size");
    if (info.length > 0) {
      lefts.resize(info.length);
      rights.resize(info.length);
      check(cugeo_geometry_cuda_result_copy_pairs_host(
                page.value, lefts.data(), rights.data(), info.length, &diagnostic),
            diagnostic,
            "pair copy");
      for (uint64_t i = 0; i < info.length; ++i) {
        pairs.emplace_back(lefts[i], rights[i]);
      }
    }
    auto state = CUGEO_GEOMETRY_CUDA_STRUCT_INIT(cugeo_geometry_cuda_region_pair_cursor_info);
    check(cugeo_geometry_cuda_region_pair_cursor_get_info(cursor.value, &state, &diagnostic),
          diagnostic,
          "pair state");
    if (state.state == CUGEO_GEOMETRY_CUDA_CURSOR_DONE) {
      break;
    }
    if (state.state != CUGEO_GEOMETRY_CUDA_CURSOR_ACTIVE) {
      throw std::runtime_error("cuGeo pair search stopped early");
    }
  }
  std::sort(pairs.begin(), pairs.end());
  return pairs;
}

void intersection_batch(cugeo_geometry_cuda_context* context,
                        CUcontext cuda_context,
                        CUstream stream,
                        const cugeo_bridge_input& in,
                        uint64_t first,
                        uint64_t last,
                        const Geometry& right,
                        const Index& right_index,
                        cugeo_bridge_output& out) {
  auto diagnostic = CUGEO_GEOMETRY_CUDA_STRUCT_INIT(cugeo_geometry_cuda_diagnostic);
  auto start = Clock::now();
  Geometry left;
  upload_rows(context, in, first, last, 1, left);
  const double upload_ms = ms_since(start);

  start = Clock::now();
  std::vector<Pair> pairs;
  {
    Index left_index;
    prepare_index(context, left, last - first, left_index);
    pairs = intersecting_pairs(context, left_index, right_index, last - first);
  }
  const double pairs_ms = ms_since(start);

  const uint64_t count = pairs.size();
  double compute_ms = 0, download_ms = 0;
  if (count > 0) {
    start = Clock::now();
    std::vector<uint64_t> rows(2 * count);
    for (uint64_t i = 0; i < count; ++i) {
      rows[i] = pairs[i].first;
      rows[count + i] = pairs[i].second;
    }
    DeviceBytes device_rows(2 * count * sizeof(uint64_t)), contacts(count);
    check_cuda(cuMemcpyHtoD(device_rows.value, rows.data(), rows.size() * sizeof(uint64_t)),
               "pair upload");
    // The copy may return before the data has reached the GPU, and cuGeo reads it on its own
    // stream: without this wait it sometimes read unwritten pairs and clipped the wrong shapes.
    check_cuda(cuCtxSynchronize(), "pair upload");
    auto overlay =
        CUGEO_GEOMETRY_CUDA_STRUCT_INIT(cugeo_geometry_cuda_cuda_geometry_overlay_desc);
    overlay.operation = CUGEO_GEOMETRY_CUDA_GEOMETRY_OVERLAY_INTERSECTION;
    overlay.count = count;
    overlay.left_rows = reinterpret_cast<const uint64_t*>(device_rows.value);
    overlay.right_rows = overlay.left_rows + count;
    overlay.left_rows_bytes = overlay.right_rows_bytes = count * sizeof(uint64_t);
    // Asking for contacts keeps the output polygonal when shapes also touch along a line.
    overlay.contacts = reinterpret_cast<uint8_t*>(contacts.value);
    overlay.contacts_bytes = count;
    overlay.identity = make_identity(2);
    overlay.cuda_context = cuda_context;
    overlay.producer_stream = stream;
    overlay.device_ordinal = 0;
    auto stats = CUGEO_GEOMETRY_CUDA_STRUCT_INIT(cugeo_geometry_cuda_stats);
    Geometry clipped;
    check(cugeo_geometry_cuda_geometry_overlay_device(
              context, left.value, right.value, &overlay, &clipped.value, &stats, &diagnostic),
          diagnostic,
          "intersection");
    compute_ms = ms_since(start);

    start = Clock::now();
    out.left_rows = grow(out.left_rows, out.rows + count);
    out.right_rows = grow(out.right_rows, out.rows + count);
    for (uint64_t i = 0; i < count; ++i) {
      out.left_rows[out.rows + i] = first + pairs[i].first;
      out.right_rows[out.rows + i] = pairs[i].second;
    }
    download_rows(context, clipped.value, count, out);
    download_ms = ms_since(start);
  }
  out.batches++;
  out.upload_ms += upload_ms;
  out.pairs_ms += pairs_ms;
  out.compute_ms += compute_ms;
  out.download_ms += download_ms;
}

// Runs body(context, cuda_context, stream) under the lock, with empty output offsets, and turns
// exceptions into an error message.
template <typename Body>
int run(uint64_t device_bytes,
        cugeo_bridge_output* out,
        char* error,
        uint64_t error_size,
        const Body& body) {
  std::memset(out, 0, sizeof(*out));
  try {
    std::lock_guard<std::mutex> lock(g_mutex);
    auto* context = get_context(device_bytes);
    auto diagnostic = CUGEO_GEOMETRY_CUDA_STRUCT_INIT(cugeo_geometry_cuda_diagnostic);
    CUcontext cuda_context{nullptr};
    int32_t ordinal = 0;
    check(cugeo_geometry_cuda_context_cuda_identity(
              context, &cuda_context, &ordinal, &diagnostic),
          diagnostic,
          "context identity");
    CurrentContext current(cuda_context);
    Stream stream;
    out->row_parts = grow(out->row_parts, 1);
    out->part_rings = grow(out->part_rings, 1);
    out->ring_vertices = grow(out->ring_vertices, 1);
    out->row_parts[0] = out->part_rings[0] = out->ring_vertices[0] = 0;
    body(context, cuda_context, stream.value);
    auto memory = CUGEO_GEOMETRY_CUDA_STRUCT_INIT(cugeo_geometry_cuda_memory_info);
    check(cugeo_geometry_cuda_context_get_memory_info(context, &memory, &diagnostic),
          diagnostic,
          "memory info");
    out->device_peak_bytes = memory.owned_device_peak_bytes;
    return 0;
  } catch (const std::exception& e) {
    std::snprintf(error, error_size, "%s", e.what());
    cugeo_bridge_release(out);
    return 1;
  }
}

// Calls body(first, last) over all rows, halving the batch when it does not fit the GPU cap.
template <typename Body>
void in_batches(uint64_t rows, uint64_t batch_rows, const Body& body) {
  uint64_t batch = std::max<uint64_t>(batch_rows, 1);
  for (uint64_t first = 0; first < rows;) {
    const uint64_t last = std::min(rows, first + batch);
    try {
      body(first, last);
      first = last;
    } catch (const CapacityError&) {
      if (last - first == 1) {
        throw;
      }
      batch = (last - first) / 2;
    }
  }
}

}  // namespace

extern "C" int cugeo_bridge_buffer(const cugeo_bridge_input* in,
                                   double distance,
                                   uint32_t quadrant_segments,
                                   uint64_t device_bytes,
                                   uint64_t batch_rows,
                                   cugeo_bridge_output* out,
                                   char* error,
                                   uint64_t error_size) {
  return run(device_bytes, out, error, error_size, [&](auto* context, auto cuda_context, auto stream) {
    in_batches(in->rows, batch_rows, [&](uint64_t first, uint64_t last) {
      buffer_batch(
          context, cuda_context, stream, *in, first, last, distance, quadrant_segments, *out);
    });
  });
}

extern "C" int cugeo_bridge_intersection(const cugeo_bridge_input* left,
                                         const cugeo_bridge_input* right,
                                         uint64_t device_bytes,
                                         uint64_t batch_rows,
                                         cugeo_bridge_output* out,
                                         char* error,
                                         uint64_t error_size) {
  return run(device_bytes, out, error, error_size, [&](auto* context, auto cuda_context, auto stream) {
    if (left->rows == 0 || right->rows == 0) {
      return;
    }
    const auto start = Clock::now();
    Geometry right_geometry;
    upload_rows(context, *right, 0, right->rows, 3, right_geometry);
    Index right_index;
    prepare_index(context, right_geometry, right->rows, right_index);
    out->upload_ms += ms_since(start);
    in_batches(left->rows, batch_rows, [&](uint64_t first, uint64_t last) {
      intersection_batch(context,
                         cuda_context,
                         stream,
                         *left,
                         first,
                         last,
                         right_geometry,
                         right_index,
                         *out);
    });
  });
}

extern "C" void cugeo_bridge_release(cugeo_bridge_output* out) {
  std::free(out->row_parts);
  std::free(out->part_rings);
  std::free(out->ring_vertices);
  std::free(out->x);
  std::free(out->y);
  std::free(out->left_rows);
  std::free(out->right_rows);
  std::memset(out, 0, sizeof(*out));
}
