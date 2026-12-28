# HeavyDB with cuGeo: kit for a bigger GPU

Runs our prototype on another machine without building anything, and compares its speed with the laptop's
(RTX 5000 Ada, 16 GB). It holds the built programs, the New York building data, two demo pages and a benchmark: buffer and clip with
and without cuGeo, and a satellite image search that joins look-alike places to buildings, answers four land
use questions, explains each step and has its own speed test.

This is a prototype. Do not put real data in it.

## The machine

| Needs | Why |
|---|---|
| x86-64, Ubuntu 24.04, root | the programs were built there; Grace (ARM) machines need a build from source |
| NVIDIA Ada, Hopper, Blackwell or newer, such as L4, L40S, H100, H200 or RTX PRO 6000 | older GPUs, such as A100, are not covered by the build |
| Driver 580 or newer | cuGeo uses CUDA 13 |
| 48 GB of memory, 30 GB of disk, internet access | 9.6 million buildings; a few packages are installed |

**Keep ports 6294 to 6299 and 8770 closed to the internet.** HeavyDB listens on all of the machine's network addresses with its
published default password.

It has run on the laptop, where setup took about 4 minutes and the benchmark 7, and on an RTX PRO 6000 on AWS (`docs/RESULTS.md` in the repository). The cuGeo
library has ready-made code for Ada and Blackwell. Other generations, such as Hopper (H100, H200), compile it on first use, which can
take more than 10 minutes, once. HeavyDB's smaller GPU parts are compiled on first use everywhere.

## Run it

The kit is in the Releases of the project's GitHub repository, in parts. On the new machine:

```bash
sudo apt-get update && sudo apt-get install -y gh
gh auth login --hostname github.com --git-protocol https --web     # shows a code to enter at github.com/login/device
gh repo clone mwaldrop-dev/heavynemo
heavynemo/kit/get-kit.sh           # downloads, checks and unpacks it here
cd heavydb-cugeo-kit
sudo ./setup.sh           # checks the machine, installs packages, loads the data
sudo ./check.sh           # compares 100,000 buildings with GEOS; every line should say OK
sudo ./bench.sh           # times everything next to the laptop's times
sudo ./bench.sh batches   # does a bigger GPU gain from bigger batches?
sudo ./check.sh images    # loads the image search and checks it, with the questions, "How it works" and the speed test
sudo ./image-demo.sh speed  # runs the page's eight speed tests, so that it announces this machine's waits
sudo ./image-demo.sh      # the image search page, port 8770
sudo ./demo.sh            # the older side-by-side page, port 8765
```

To see the pages from your own computer, run `ssh -L 8765:localhost:8765 -L 8770:localhost:8770 USER@MACHINE` and open
http://localhost:8770 or http://localhost:8765. Keep the port numbers the same on both sides; the page refuses others. Use one page
at a time. `DEMO_PORT=8772` before `./image-demo.sh` picks another port for the image search.

**Without GitHub,** for example from an internal GitLab: a git clone or pull does not include the kit. Copy the release's
`heavydb-cugeo-kit.tar.gz.*` files to the machine, then run this in place of the plain `get-kit.sh`:

```bash
KIT_FILES=/path/to/those/files heavynemo/kit/get-kit.sh
```

**On an L4** (24 GB): not tried yet. It passes the setup check, and the kit would give cuGeo 11 GB there. Start with the 4 GB used for the
laptop's times: `sudo CUGEO_GB=4 ./setup.sh`, and later `sudo CUGEO_GB=4 ./server.sh restart`. It has about half the laptop GPU's memory
bandwidth, so expect it to be a little slower: we estimate 12 to 16 s to buffer all 9.6 million buildings and about 3 s to clip them.

Bring back the `results` folder. `sudo ./server.sh stop` stops HeavyDB.

## On AWS, with one RTX PRO 6000

First run on 27 December 2026. Use a `g7e.8xlarge` (32 vCPUs, 256 GiB of memory) with an Ubuntu 24.04 image that has the NVIDIA
driver, version 580 or newer. Recent AWS Deep Learning Base images for Ubuntu 24.04 list this instance and driver 595.

**Before you launch, have these ready:**

- **Quota:** at least 32 vCPUs for "Running On-Demand G and VT instances", in the region you use (AWS console, Service Quotas, Amazon
  EC2). AWS lists 0 as the default, and a request can take time.
- **Region:** one that has G7e, such as us-east-1 (N. Virginia) or us-west-2 (Oregon). A price tracking site listed about $5.27 an hour in
  us-east-1 on 27 December 2026.
- **Image:** "Deep Learning Base OSS Nvidia Driver GPU AMI (Ubuntu 24.04)", for x86-64.
- **Key pair:** an SSH key made in that region, with its `.pem` file saved on the laptop.

1. When you launch it, give the root disk 150 GB, because the image itself takes part of it, and let the security group accept only SSH
   (port 22), only from your address. Keep the kit on that disk: the instance's fast local disk is erased when it stops.
2. From PowerShell on the laptop, with your own key file and the instance's address:

```powershell
ssh -i KEY.pem -L 8770:localhost:8770 -L 8765:localhost:8765 ubuntu@ADDRESS
```

3. In that window, first set a safety stop, `sudo shutdown -h +240`: the machine then stops by itself after 4 hours, unless you chose
   "Terminate" as its shutdown behavior. `sudo shutdown -c` cancels it. Then run the commands from "Run it", which fetch the kit from GitHub. Close the demo on the laptop first, because both use port 8770. While the window
   is open, http://localhost:8770 on the laptop shows the page on AWS.
4. Copy the results back, from a second PowerShell window:

```powershell
scp -i KEY.pem -r ubuntu@ADDRESS:heavydb-cugeo-kit/results "C:\HeavyNemo Project\kit\results-aws"
```

5. Run `gh auth logout` on the instance, so that your GitHub sign-in does not stay on its disk.
6. **Stop the instance in the AWS console when you are done.** It costs money for as long as it runs, even when nobody uses it. A
   stopped instance keeps the disk, which costs a little; terminating it normally deletes the disk too.

## Image search

Click a place in the satellite picture. HeavyDB ranks 28,524 image tiles by how alike they look, counts the buildings in the best 50,
and cuGeo finds the buildings within 500 m of them. On the laptop the three steps took about 25 to 85 ms, 20 to 50 ms and 0.5 to 1.0 s.

- **Four questions** find quarries, industrial areas, farmland and golf courses. Each gives 25 squares, compared with a public map, and a
  list to save. They are leads to check, not findings.
- **Pick your parts** and **Data sources** show what the demo is made of. Their times are the laptop's.
- **How it works** explains the preparation, your last click with its real values, and an example with an AI agent. Loading times are
  measured on the new machine; the time to make the fingerprints stays the laptop's, and the page says so.
- **Speed test** runs the same job with and without cuGeo, for 100,000 to 9.6 million buildings. The largest needs about 29 GB of free
  ordinary memory and is refused with less. Until you run `./image-demo.sh speed`, the page does not say how long a test takes. That
  command took about 4 minutes on the laptop and saves its times in `results`. If it refuses a size for lack of memory, run that one alone,
  such as `./image-demo.sh speed clip-9634452`; the laptop, with 47 GB, needed that.

The tiles' fingerprints were made on the laptop with GeoNeMo and the Clay v1.5 model. The kit has only the result, so it cannot
fingerprint a new picture or time the model on a bigger GPU. The read-only tools for an AI agent are not in the kit either.

## What to look for

- **`compute` in `stages_ms`** is cuGeo's work on the GPU. This is what a faster GPU should shorten, and its ratio to the
  laptop's is the number our estimates are missing.
- **`upload` and `download`** depend on the link between CPU and GPU.
- **`marshal`, `write` and the time not listed** are HeavyDB's CPU work, about 2 seconds at 9.6 million buildings on the laptop.
  If they stay near that, keeping shapes on the GPU is the next thing to build.
- **Plain HeavyDB** may speed up as well on a server with many cores. Compare against its time on the same machine.

## Settings

| Setting | Meaning | Default |
|---|---|---|
| `CUGEO_GB=40 ./server.sh restart` | GPU memory cuGeo may use; more than 55% of the card is refused | half the card, or 2 GB below 20 GB |
| `CUGEO_BATCH_ROWS=1000000 ./server.sh restart` | most rows sent to the GPU at once | 250,000 |
| `GPU=1` before any command | which card to use; one at a time | 0 |

With `sudo`, put the setting after it: `sudo CUGEO_GB=40 ./server.sh restart`.

`CUGEO_GB` limits cuGeo only. HeavyDB's tables and any other program on the card, such as an AI model, come on top. On the
laptop, all 9.6 million buildings took 8.0 GB in total with a 4 GB limit. So `server.sh` does not start HeavyDB when other programs
leave too little room, and ends it when all programs together pass 90% of the card (8,000 MiB on cards below 20 GB). The next start
says so. Run one large query at a time.

The laptop's times in the benchmark were measured with a 4 GB limit. With 2 GB, now the default there, buffering all the buildings
took 13.8 s instead of 10.9 s; clipping did not change.

## Known limits

- `ST_AsBinary(geom)` on a cuGeo function's result stops the server. Select `geom` itself, which comes back as text.
- Distance, the yes/no relationship tests, centroid and boundary do not run in batches, so large inputs can run out of GPU memory.

## A larger area

`get_overture.py` downloads any longitude and latitude box, and `load.py` loads it. Not tried yet beyond New York. Shapes are
projected for the New York zone, so stay in the eastern United States. For example, from the kit's folder as root:

```bash
source ./env.sh
$PY scripts/cugeo/get_overture.py data-east -80 36 -69 45
$PY load.py data-east all
```

The loader prints the number of buildings; `./bench.sh NUMBER` then times it. Overture removes old releases: if the download
fails, update `RELEASE` in `get_overture.py`.

## What is inside

`source/` has our changes as patches on HeavyDB pull request 1115, with the versions used. `pack.sh`, on the laptop, makes the archive.

Building data © OpenStreetMap contributors, Overture Maps Foundation, under the ODbL. `image-search/DATA-SOURCES.md` lists every source with its
license and credit; some buildings are from Microsoft and Esri Community Maps. The satellite picture and fingerprints contain
modified Copernicus Sentinel data 2026; pass this line on with them. The Clay model is not included: GeoNeMo and
its Hugging Face page list the weights as Apache-2.0, but Clay's own documentation says OpenRAIL-M, so check its terms before sharing it.
