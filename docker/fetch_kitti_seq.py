#!/usr/bin/env python3
"""Fetch one KITTI odometry sequence (velodyne scans, times.txt, GT poses) without
downloading the 80 GB data_odometry_velodyne.zip: the zips are stored uncompressed,
so individual members are read with HTTP range requests (pip install remotezip).

  python3 fetch_kitti_seq.py 07 /path/to/kitti      ->  /path/to/kitti/dataset/sequences/07/...
Seq 07: 1101 scans, 2.1 GB (loop closure at scans ~1045-1100 back to scans 0-28).
Use --max N to fetch only the first N scans.
"""
import argparse
from concurrent.futures import ThreadPoolExecutor
from remotezip import RemoteZip

BASE = 'https://s3.eu-central-1.amazonaws.com/avg-kitti/'
ap = argparse.ArgumentParser()
ap.add_argument('seq'); ap.add_argument('out')
ap.add_argument('--max', type=int, default=0); ap.add_argument('--threads', type=int, default=8)
a = ap.parse_args()

RemoteZip(BASE + 'data_odometry_calib.zip').extract('dataset/sequences/%s/times.txt' % a.seq, a.out)
try:
    RemoteZip(BASE + 'data_odometry_poses.zip').extract('dataset/poses/%s.txt' % a.seq, a.out)
except KeyError:
    pass  # sequences 11-21 have no public ground truth

url = BASE + 'data_odometry_velodyne.zip'
names = sorted(i.filename for i in RemoteZip(url).infolist()
               if i.filename.startswith('dataset/sequences/%s/velodyne/' % a.seq) and i.filename.endswith('.bin'))
if a.max:
    names = names[:a.max]
print('fetching %d scans' % len(names), flush=True)

def get(chunk):
    with RemoteZip(url) as z:
        for n in chunk:
            z.extract(n, a.out)
    return len(chunk)

with ThreadPoolExecutor(a.threads) as ex:
    print('done:', sum(ex.map(get, [names[i::a.threads] for i in range(a.threads)])), 'scans', flush=True)
