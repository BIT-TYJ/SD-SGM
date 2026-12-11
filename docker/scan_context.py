#!/usr/bin/env python3
"""Scan Context baseline (Kim & Kim, IROS 2018) on the same SSC pairs file as eval_lcd_seq.

Re-implementation of the reference descriptor: 20 rings x 60 sectors, 80 m max range, bin value =
max(z + 2.0 m lidar height), distance = mean column-wise cosine distance minimised over all 60 sector
shifts. Score written per pair is 1 - distance, in the same "score label" format as eval_lcd_seq.

  python3 scan_context.py <velodyne_dir> <pairs_file> <out_file>
"""
import sys
import numpy as np

RINGS, SECTORS, MAX_R, LIDAR_H = 20, 60, 80.0, 2.0


def make_sc(path):
    p = np.fromfile(path, dtype=np.float32).reshape(-1, 4)
    x, y, z = p[:, 0], p[:, 1], p[:, 2] + LIDAR_H
    r = np.hypot(x, y)
    m = (r < MAX_R) & (r > 0)
    x, y, z, r = x[m], y[m], z[m], r[m]
    ang = (np.degrees(np.arctan2(y, x)) + 360.0) % 360.0
    ri = np.minimum((r / MAX_R * RINGS).astype(int), RINGS - 1)
    si = np.minimum((ang / 360.0 * SECTORS).astype(int), SECTORS - 1)
    sc = np.zeros((RINGS, SECTORS), dtype=np.float64)
    np.maximum.at(sc, (ri, si), np.maximum(z, 0.0))
    return sc


def sc_dist(a, b):
    best = 1e9
    na = np.linalg.norm(a, axis=0)
    for s in range(SECTORS):
        bs = np.roll(b, s, axis=1)
        nb = np.linalg.norm(bs, axis=0)
        valid = (na > 0) & (nb > 0)
        if not valid.any():
            continue
        cos = (a[:, valid] * bs[:, valid]).sum(0) / (na[valid] * nb[valid])
        d = 1.0 - cos.mean()
        best = min(best, d)
    return best if best < 1e9 else 1.0


def main(vdir, pairs_file, out_file):
    cache = {}

    def sc(i):
        if i not in cache:
            cache[i] = make_sc('%s/%06d.bin' % (vdir, i))
        return cache[i]

    pairs = np.loadtxt(pairs_file, dtype=int)
    with open(out_file, 'w') as f:
        for k, (i, j, lab) in enumerate(pairs):
            f.write('%f %d\n' % (1.0 - sc_dist(sc(i), sc(j)), lab))
            if (k + 1) % 5000 == 0:
                print('[sc] %d/%d pairs' % (k + 1, len(pairs)), flush=True)


if __name__ == '__main__':
    main(*sys.argv[1:4])
