---
venue: ICRA
year: 2026
repo: BIT-TYJ__SD-SGM
url: https://github.com/BIT-TYJ/SD-SGM
commit: 158afe7
paper: Reliable LiDAR Loop Detection through Structural Descriptors and Semantic Graph Matching
languages: C++, Python
ros: none
upstream_docker: none
replication_files: Dockerfile, docker/run_demo.sh, docker/patch_eigen34.sh, docker/fetch_labels.py, docker/fetch_kitti_seq.py, docker/scan_context.py, docker/eval_pr.py
base_image: ubuntu:24.04
gpu_required: "no"
data: downloaded KITTI odometry seq 07 velodyne (1101 scans, 2.0 GB, range requests from the official zip) + SegNet4D labels for seq 07 (7 MB compressed / 512 MB unpacked) and SSC neg_100 pairs, extracted by range requests from the authors' public OneDrive zip (500 MB)
demo: eval_lcd_seq (SD-SGM) on all 185133 SSC distance-based pairs of KITTI 07 (1833 positives) with the authors' pre-computed SegNet4D labels, plus a Scan Context baseline on the same pairs; prints F1max / EP / recall@100%P
run_command: docker build --build-arg JOBS=3 -t osrr/bit-tyj__sd-sgm:demo . && docker run --rm --name osrr_sdsgm -v $PWD/data:/data -e SEQS=07 -e NPROC=4 osrr/bit-tyj__sd-sgm:demo
result: success
result_detail: "KITTI 07, 185133 pairs: SD-SGM F1max 0.998 / EP 0.998 / R@P100 0.997 (SGLC predecessor paper reports 0.993/0.991); Scan Context baseline 0.638/0.555 (SGLC paper's SC row 0.662/0.554); 30.5 ms/pair CPU at host load 6-18; seqs 00/08 not run (KITTI S3 download ran at ~75 KB/s)"
fixes: Ceres >= 2.1 needed (ceres::Manifold) -> Ubuntu 24.04 (Ceres 2.2) instead of 22.04; Eigen 3.4 rejects double matrix size/index in SemanticGraph::build_graph -> build-time patch to int subinterval in the image copy; Sophus built from source (1.22.10); hard-coded ../config path -> per-process work dirs with generated config; OneDrive labels fetched anonymously with nested-zip range reads (intermittent 403 -> retry)
image_size: 3.45 GB
build_minutes: 6
work_minutes: 65
date: "2026-12-06"
---

## Summary

SD-SGM is a handcrafted, CPU-only C++ LiDAR loop-closure detector (successor of SGLC: semantic instance graph
matching fused with an NDT-based structural descriptor). It needs pre-computed per-point semantic labels; the
authors share SegNet4D predictions and the SSC loop pairs in one OneDrive zip. I containerised it (Ubuntu 24.04,
PCL 1.14, Ceres 2.2, Sophus 1.22.10), pulled only the KITTI 07 labels and pairs from the OneDrive zip with HTTP
range requests (no login), reused KITTI 07 velodyne scans already downloaded on this host for another
replication, and ran the authors' `eval_lcd_seq` over all 185,133 SSC `neg_100` pairs. SD-SGM got
**F1max 0.998 / EP 0.998** on KITTI 07. A Scan Context re-implementation on the same pairs got 0.638 / 0.555,
which matches the Scan Context row of the SGLC paper (0.662 / 0.554). The SD-SGM paper itself is not openly
accessible (IEEE, ICRA 2026; no arXiv version found), so its own table could not be read. The closest public
reference is the predecessor SGLC paper (RA-L, arXiv 2407.08106), which uses the same protocol and reports
0.993 / 0.991 on KITTI 07.

## Repository

- C++17, CMake (`project(SGLC)`): `semgraph/` library (SemanticGraph, NDT descriptor, CVC clustering,
  Max_clique pruning, FastIcp/PlaneIcp), executables in `src/` (`eval_lcd_seq`, `eval_lcd_pair`,
  `eval_loop_poses*`, overlap-based Apollo/Ford, KITTI-360). Bundles oneTBB and robin-map.
- `eval_lcd_seq` reads `../config/config_kitti_graph.yaml` relative to the cwd. It loops over the pairs
  file `i j label`, calls `SemanticGraph::loop_pairs_similarity`, and writes `score label`.
  `scripts/pr_curve.py` computes F1max / EP / recall@100%P with a hard-coded author path and `plt.show()`.
- Dependencies (README): Eigen 3.3.7, PCL 1.12, Ceres 2.1. The CMake also uses OpenCV, yaml-cpp, fmt
  and Sophus.
- Data: KITTI velodyne (official) + `label-loop_data.zip` (OneDrive, 500 MB). This zip is a stored zip that
  holds `SegNet4D_predictions.zip` (KITTI 00/02/05/06/07/08, KITTI-360 02/09, Apollo, Ford) and
  `loop_data.zip` (SSC pairs neg_1/10/20/50/100, overlap GT, loop poses).

## Steps

1. Read README, CMake and sources. There is no Docker setup, no GPU use and no network inference, because the
   labels are pre-computed. Started at 10:08 (host load 6-8 on 16 cores, GPU down, CPU-only anyway).
2. OneDrive: a plain `curl -L` on the 1drv.ms link with a browser User-Agent followed the redirect chain and
   started streaming `label-loop_data.zip` anonymously, but only at 150-300 KB/s. A HEAD with the
   cookie jar showed 499,833,038 bytes and `accept-ranges: bytes`. Reading the central directory from the tail
   showed two stored inner zips. I wrote `docker/fetch_labels.py`, which uses nested `zipfile` objects over HTTP
   range reads and extracts only the needed `.label` files and pairs. The redirect chain answers 403
   intermittently (throttling), so the script retries and re-creates the session. (An attempt to use the
   OneDrive anonymous badger-token API was blocked by the sandbox and was not pursued.)
3. Build 1 (ubuntu:22.04): failed.
   `PlaneIcp.cpp:150: error: 'Manifold' is not a member of 'ceres'` (jammy has Ceres 2.0; the code needs 2.1+), and
   `SemanticGraph.cpp:138: error: no match for 'operator+=' (... Eigen::IndexedView<..., double>)`. `build_graph`
   takes `double subinterval` and uses it as a matrix size and index. Eigen 3.3.7 converted it implicitly,
   but Eigen 3.4 treats a double index as an IndexedView.
4. Build 2 (ubuntu:24.04: Ceres 2.2, PCL 1.14, Eigen 3.4, OpenCV 4.6; Sophus 1.22.10 from source): added
   `docker/patch_eigen34.sh`, applied to the copy inside the image only. It renames the parameter and adds a
   local `const int subinterval`. The config value is 3, so the behaviour is unchanged. The build succeeded
   (compile 45 s with -j3).
5. KITTI velodyne: the official 80 GB zip is read with range requests (`docker/fetch_kitti_seq.py`, from an
   earlier replication). Here S3 delivered only about 75 KB/s (single stream), so a full seq 08 (7.8 GB, all
   4071 scans are referenced by the pairs) or 00 (8.8 GB) was not feasible within the time box. Instead I used
   **seq 07**, which another replication on this host had already downloaded with the same script (1101 scans,
   2.0 GB, hard-linked into this scratch dir). Seq 07 has a loop (end of sequence back to the start) and is part
   of the SGLC/SD-SGM KITTI evaluation. Labels and pairs for 07 came from the OneDrive zip
   (1101 labels, 185,133 pairs, 1833 positives, `neg_100`).
6. Timing check: 300 pairs took about 27 ms/pair on a single core. 185k pairs take about 85 min serially, so
   `run_demo.sh` splits the pairs into NPROC chunks. Each chunk runs `eval_lcd_seq` in its own work dir with a
   generated config (upstream yaml plus the `eval_seq` paths). The chunk outputs are concatenated in order.
   Bug fixed on the first run: `rm -rf $WORK/p*` also deleted `pairs_07.txt`.
7. Full run (10:37-11:07, NPROC=4, host load 6.6 at start, 10-18 during the run because other replications were
   running): SD-SGM 1412 s (30.5-31.5 ms/pair per process), Scan Context 357 s. RESULT: PASS. A quick
   `MAX_PAIRS=3000` check with the final image also passed.

## Result

```
[demo] host: 16 cpus, load 8.54 6.76 6.53
[demo] seq 07: velodyne=/data/kitti/dataset/sequences/07/velodyne/ labels=/data/sdsgm/SegNet4D_predictions/kitti/07/predictions/ pairs=/data/sdsgm/loop_data/loop_detection/disnatnce_based/pairs_kitti/neg_100/07.txt
[demo] seq 07: 185133 pairs (1833 positives)
[sdsgm] chunk 00: 29670 pairs, mean 30.7168 ms/pair
...
[demo] seq 07: SD-SGM took 1412 s with 4 processes
[demo] seq 07: Scan Context took 357 s
method                    pairs    pos   F1max      EP  R@P100
SD-SGM_07                185133   1833   0.998   0.998   0.997
ScanContext_07           185133   1833   0.638   0.555   0.110
[demo] RESULT: PASS
```

Comparison on KITTI 07, F1max / EP:

| Method | This replication | Published |
|---|---|---|
| SD-SGM (SegNet4D labels) | **0.998 / 0.998** | SD-SGM paper not accessible (IEEE only); predecessor SGLC reports 0.993 / 0.991 |
| Scan Context (re-implementation, same pairs) | 0.638 / 0.555 | 0.662 / 0.554 (SC row of SGLC Table II, same SSC protocol) |

Runtime: about 30.5 ms per pair for SD-SGM (it loads both scans and labels, builds the descriptors and the
graph, and matches them; one process per core, host load 10-18). SGLC reports 10.2 ms for descriptor + LCD only,
so these numbers are not directly comparable.

## How to reproduce

```bash
git clone -b osrr-replication https://github.com/OpenSourceRoboticsRepos/BIT-TYJ__SD-SGM.git
cd BIT-TYJ__SD-SGM
docker build --progress=plain --build-arg JOBS=3 -t osrr/bit-tyj__sd-sgm:demo .
# data (host python with: pip install remotezip requests)
python3 docker/fetch_kitti_seq.py 07 DATA/kitti           # 2.0 GB, KITTI official zip via range requests
python3 docker/fetch_labels.py DATA/sdsgm 07               # SegNet4D labels + SSC pairs from the authors' OneDrive
docker run --rm --name osrr_sdsgm -v DATA:/data -e SEQS=07 -e NPROC=4 osrr/bit-tyj__sd-sgm:demo   # ~30 min
docker run --rm --name osrr_sdsgm -v DATA:/data -e MAX_PAIRS=3000 osrr/bit-tyj__sd-sgm:demo        # ~1 min check
```

## Limitations / notes

- Only KITTI 07 was evaluated. Seqs 00 and 08, which were requested, need 8-9 GB of velodyne each. The KITTI S3
  bucket delivered about 75 KB/s from this host today, and every scan of those sequences appears in the pairs
  files. To run them: `fetch_kitti_seq.py 08 ...`, `fetch_labels.py ... 08`, `-e SEQS="00 08"`.
- The SD-SGM paper's own table could not be read (no open-access version). The comparison uses the
  predecessor SGLC paper, which has the same protocol, pairs source (SSC) and authors' group.
- Scan Context is a faithful NumPy re-implementation (20x60, 80 m, max height, brute-force column-shift
  cosine distance), not the authors' C++ code. It matches the published SC numbers closely (EP 0.555 vs 0.554).
- `fetch_labels.py` depends on OneDrive's anonymous share redirect, which throttles with intermittent 403s.
  The script retries. The labels for seq 07 took about 10 min.
- The 3 build-time adaptations (Ubuntu 24.04 for Ceres >= 2.1, the int `subinterval` patch for Eigen 3.4,
  Sophus from source) do not change the algorithm. Upstream files are untouched.
- CPU only (no GPU code in the repo). The timing was measured while other replications were running (load 10-18 on 16 cores).
