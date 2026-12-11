# SD-SGM (ICRA 2026) - LiDAR loop detection with structural descriptors + semantic graph matching.
# CPU-only, headless evaluation container (no ROS, no GPU, no network inference: semantic labels
# are the pre-computed SegNet4D predictions shared by the authors).
#
# Build:
#   docker build --progress=plain --build-arg JOBS=3 -t osrr/bit-tyj__sd-sgm:demo .
# Data (host, ~2.1 GB for seq 07; needs python3 + pip install remotezip requests):
#   python3 docker/fetch_kitti_seq.py 07 /path/to/data/kitti     # KITTI velodyne via HTTP range requests (2.0 GB)
#   python3 docker/fetch_labels.py /path/to/data/sdsgm 07         # SegNet4D labels + SSC pairs from the authors' OneDrive
# Run (default: KITTI 07, SSC neg_100 pairs = 185133 pairs; SD-SGM with NPROC=4 processes + Scan Context
# baseline; prints F1max / EP / recall@100%P; ~30 min on 4 cores):
#   docker run --rm --name osrr_sdsgm -v /path/to/data:/data osrr/bit-tyj__sd-sgm:demo
#   docker run --rm --name osrr_sdsgm -v /path/to/data:/data -e SEQS="00 08" -e NPROC=8 osrr/bit-tyj__sd-sgm:demo
#   (-e MAX_PAIRS=N keeps all positives + the first negatives up to N pairs, for a quick check)
# Ends with "[demo] RESULT: PASS|FAIL".
FROM ubuntu:24.04
ARG JOBS=3
ENV DEBIAN_FRONTEND=noninteractive
RUN apt-get update && apt-get install -y --no-install-recommends \
      build-essential cmake git ca-certificates pkg-config \
      libpcl-dev libopencv-dev libyaml-cpp-dev libfmt-dev libceres-dev libeigen3-dev \
      python3 python3-numpy python3-sklearn python3-yaml unzip \
    && rm -rf /var/lib/apt/lists/*
# Ubuntu 24.04: Ceres 2.2 (code needs >= 2.1 for ceres::Manifold; jammy only has 2.0), PCL 1.14, Eigen 3.4.
# Sophus is not packaged: header-only install of 1.22.10
RUN git clone --depth 1 -b 1.22.10 https://github.com/strasdat/Sophus.git /tmp/Sophus \
    && cmake -S /tmp/Sophus -B /tmp/Sophus/build -DBUILD_SOPHUS_TESTS=OFF -DBUILD_SOPHUS_EXAMPLES=OFF \
    && cmake --build /tmp/Sophus/build --target install && rm -rf /tmp/Sophus
COPY . /opt/SD-SGM
# docker/patch_eigen34.sh: build-time fix of the image copy (Eigen 3.4 rejects a double matrix size/index)
RUN cd /opt/SD-SGM && bash docker/patch_eigen34.sh && rm -rf build bin lib && mkdir build && cd build \
    && cmake .. -DCMAKE_BUILD_TYPE=Release -DTBB_TEST=OFF -DTBB_EXAMPLES=OFF -DTBB_STRICT=OFF \
    && make -j${JOBS} eval_lcd_seq eval_lcd_pair \
    && ls -la /opt/SD-SGM/bin
WORKDIR /opt/SD-SGM
CMD ["bash", "/opt/SD-SGM/docker/run_demo.sh"]
