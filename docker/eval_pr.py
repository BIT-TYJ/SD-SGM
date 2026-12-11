#!/usr/bin/env python3
"""Headless version of scripts/pr_curve.py: prints F1max, EP, recall@100%P for one or more
"score label" files (same metric code as upstream, without plt.show()).

  python3 eval_pr.py NAME=file.txt [NAME=file.txt ...]
"""
import sys
import numpy as np
from sklearn import metrics


def evaluate(path):
    db = np.nan_to_num(np.genfromtxt(path))
    precision, recall, _ = metrics.precision_recall_curve(db[:, 1], db[:, 0])
    f1 = np.nan_to_num(2 * precision * recall / (precision + recall))
    rp100 = recall[precision == 1.0]
    rp100 = float(np.max(rp100)) if len(rp100) else 0.0
    p_r0 = float(precision[np.argmin(recall)])
    return dict(pairs=len(db), pos=int(db[:, 1].sum()), F1=float(np.max(f1)), EP=(p_r0 + rp100) / 2,
                R_P100=rp100, P_R0=p_r0)


if __name__ == '__main__':
    print('%-22s %8s %6s %7s %7s %7s' % ('method', 'pairs', 'pos', 'F1max', 'EP', 'R@P100'))
    for arg in sys.argv[1:]:
        name, path = arg.split('=', 1)
        r = evaluate(path)
        print('%-22s %8d %6d %7.3f %7.3f %7.3f' % (name, r['pairs'], r['pos'], r['F1'], r['EP'], r['R_P100']))
