# What bigger hardware would change

> **Status, 2026-12-27:** Estimates. Measured since on an RTX PRO 6000 (docs/RESULTS.md): cuGeo's GPU work got about 3 times faster, and plain HeavyDB about 2 times.

2026-12-26

**A bigger GPU alone would make buffering roughly 1.3 to 3 times faster and barely change clipping.** The larger gain needs a software change: keeping shapes on the GPU between HeavyDB and cuGeo. The hardware figures here are estimates; nothing has been run on a bigger GPU yet.

## Where the time goes today

Clipping spends under a quarter of its time on the GPU, so a faster GPU has little to speed up. These are seconds for 9.6 million New York metro buildings on dellGPU (RTX 5000 Ada laptop GPU), counting results.

| Stage | Buffer | Clip | Helped by |
|---|---|---|---|
| cuGeo work on the GPU | 6.3 | 0.6 | Faster GPU |
| Copies to and from the GPU | 1.5 | 0.1 | Faster link and host memory |
| Handing shapes between HeavyDB and cuGeo, on the CPU | 2.0 | 1.9 | Software changes |
| **Total** | **9.8** | **2.6** |  |

- **More CPU cores did not help** the combined version beyond 8, at 1 million buildings.
- **Bigger batches did not help either.** Buffering 1 million buildings in one batch was slower than in four. More GPU memory allows bigger work, but does not by itself speed it up.
- **Time grows in line with the data:** buffering took 1.0 s for 1 million and 9.8 s for 9.6 million.

For comparison, plain HeavyDB on this laptop took 118 s to buffer and 20 s to clip the same buildings, adding up the areas. The combined version took 11.1 s and 2.5 s for that.

## Estimates for bigger GPUs

Only the GPU and copy stages were scaled; the CPU stage was left as it is. Seconds for the same 9.6 million buildings:

|  | This laptop, measured | RTX PRO 6000 Server, estimated | H200, estimated | Limit with an infinitely fast GPU |
|---|---|---|---|---|
| Buffer | 9.8 | 4.6 to 5.7 | 3.1 to 7.4 | 2.0 |
| Clip | 2.6 | 2.1 to 2.2 | 2.0 to 2.4 | 1.9 |
| GPU memory | 16 GB | 96 GB | 141 GB |  |
| Memory bandwidth | 576 GB/s | 1,597 GB/s | 4,800 GB/s |  |
| Single-precision speed | 42.6 TFLOPS | 120 TFLOPS | 67 TFLOPS |  |

The published figures come from NVIDIA’s pages for the [laptop GPU](https://www.nvidia.com/en-eu/products/workstations/professional-laptops/compare.md), [RTX PRO 6000](https://www.nvidia.com/en-us/data-center/rtx-pro-6000-blackwell-server-edition.md) and [H200](https://www.nvidia.com/en-us/data-center/h200.md).

- **How the ranges work:** the slow end uses the smaller of the two hardware ratios and unchanged copies. The fast end uses the larger ratio and copies 4 times faster, which assumes a full-width PCIe Gen 5 link.
- **Why the H200 range is wide:** we don’t know whether cuGeo is limited by memory bandwidth or arithmetic. If it leans on double-precision math, the H200 could beat this range, because it is built for that.
- **Plain HeavyDB would also change on a server.** On this laptop it stopped gaining at 8 to 16 cores, but a server has more memory bandwidth and cooling. Our current lead over it should not be carried over to other hardware.

## What would make bigger hardware pay off

1. **Keep shapes on the GPU.** HeavyDB can already hold columns in GPU memory, but shapes go to cuGeo and back through the CPU. Without that detour, only the GPU work is left: 6.3 s to buffer and 0.6 s to clip on this laptop. On an RTX PRO 6000 that would be about 2.3 s and 0.2 s. This is the largest gain, and the largest change to HeavyDB.
2. **Overlap the stages.** While the GPU works on one batch, the CPU could prepare the next and unload the last. This is a smaller change and would mostly help buffering.
3. **Use several GPUs.** The bridge uses one GPU today. Batches are independent, so they could be spread across cards once the CPU stage is no longer the limit.

## What to test first

A few hours on a rented server with an RTX PRO 6000 or H200 would replace these estimates with measurements. Run the same 9.6 million buildings, with and without cuGeo, then a larger region that does not fit on this laptop.
