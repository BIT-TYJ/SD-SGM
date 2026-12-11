#!/bin/bash
# SD-SGM demo: KITTI loop-closure detection on the SSC distance-based pairs (neg_100), with the
# authors' pre-computed SegNet4D labels. Runs eval_lcd_seq (SD-SGM) and a Scan Context baseline on
# the same pairs and prints F1max / EP / recall@100%P. Ends with "[demo] RESULT: PASS|FAIL".
#
# Env: DATA (default /data) containing
#   kitti/dataset/sequences/<SEQ>/velodyne/*.bin
#   sdsgm/SegNet4D_predictions/kitti/<SEQ>/predictions/*.label
#   sdsgm/.../pairs_kitti/neg_100/<SEQ>.txt
# SEQS (default "07"), MAX_PAIRS (default 0 = all pairs), NPROC (default 4 eval_lcd_seq processes), SKIP_SC=1.
set -eo pipefail
DATA=${DATA:-/data}; SEQS=${SEQS:-07}; MAX_PAIRS=${MAX_PAIRS:-0}; NPROC=${NPROC:-4}
OUT=${OUT:-$DATA/out}; mkdir -p "$OUT"
WORK=/tmp/sdsgm; mkdir -p $WORK
LABEL_ROOT=${LABEL_ROOT:-$DATA/sdsgm}
echo "[demo] host: $(nproc) cpus, load $(cut -d' ' -f1-3 /proc/loadavg)"
status=PASS
for SEQ in $SEQS; do
  VEL=$DATA/kitti/dataset/sequences/$SEQ/velodyne/
  LAB=$(find "$LABEL_ROOT" -type d -path "*kitti/$SEQ/predictions" | head -1)/
  PAIRS=$(find "$LABEL_ROOT" -type f -path "*pairs_kitti/neg_100/$SEQ.txt" | head -1)
  echo "[demo] seq $SEQ: velodyne=$VEL labels=$LAB pairs=$PAIRS"
  [ -d "$VEL" ] && [ -d "$LAB" ] && [ -f "$PAIRS" ] || { echo "[demo] missing data for seq $SEQ"; status=FAIL; continue; }
  if [ "$MAX_PAIRS" -gt 0 ]; then
    # keep all positives + the first negatives up to MAX_PAIRS in total (deterministic)
    awk -v m=$MAX_PAIRS '$3==1{print; n++} END{}' "$PAIRS" > $WORK/pairs_$SEQ.txt
    np=$(wc -l < $WORK/pairs_$SEQ.txt)
    awk '$3==0' "$PAIRS" | awk -v k=$((MAX_PAIRS-np)) 'NR<=k' >> $WORK/pairs_$SEQ.txt
  else
    cp "$PAIRS" $WORK/pairs_$SEQ.txt
  fi
  echo "[demo] seq $SEQ: $(wc -l < $WORK/pairs_$SEQ.txt) pairs ($(awk '$3==1' $WORK/pairs_$SEQ.txt | wc -l) positives)"
  # eval_lcd_seq reads ../config/config_kitti_graph.yaml relative to its cwd: one work dir per process,
  # each with the upstream config and its own eval_seq paths; the pairs are split into NPROC chunks.
  rm -rf $WORK/proc_* $WORK/chunk_*; split -d -n l/$NPROC $WORK/pairs_$SEQ.txt $WORK/chunk_
  t0=$(date +%s)
  for c in $WORK/chunk_*; do
    k=${c##*_}; W=$WORK/proc_$k; mkdir -p $W/bin $W/config; cp /opt/SD-SGM/bin/eval_lcd_seq $W/bin/
    python3 - "$VEL" "$LAB" "$c" "$W/out.txt" $W/config/config_kitti_graph.yaml <<'PY'
import sys, re
src = open('/opt/SD-SGM/config/config_kitti_graph.yaml').read()
blk = 'eval_seq:\n  cloud_path: "%s"\n  label_path: "%s"\n  pairs_file: "%s"\n  out_file: "%s"\n' % tuple(sys.argv[1:5])
src, n = re.subn(r'eval_seq:\n(  .*\n){4}', blk, src); assert n == 1
open(sys.argv[5], 'w').write(src)
PY
    (cd $W/bin && ./eval_lcd_seq | awk -v k=$k 'NR%10000==0{print "[sdsgm] chunk "k": "$2" pairs, mean "$1" ms/pair"; fflush()} {l=$0} END{print "[sdsgm] chunk "k" done: mean ms/pair, pairs = "l}') &
  done
  wait
  cat $WORK/proc_*/out.txt > "$OUT/sdsgm_$SEQ.txt"
  echo "[demo] seq $SEQ: SD-SGM took $(( $(date +%s)-t0 )) s with $NPROC processes"
  ARGS="SD-SGM_$SEQ=$OUT/sdsgm_$SEQ.txt"
  if [ "${SKIP_SC:-0}" != 1 ]; then
    t0=$(date +%s)
    python3 /opt/SD-SGM/docker/scan_context.py "$VEL" $WORK/pairs_$SEQ.txt "$OUT/sc_$SEQ.txt"
    echo "[demo] seq $SEQ: Scan Context took $(( $(date +%s)-t0 )) s"
    ARGS="$ARGS ScanContext_$SEQ=$OUT/sc_$SEQ.txt"
  fi
  python3 /opt/SD-SGM/docker/eval_pr.py $ARGS | tee $OUT/metrics_$SEQ.txt
  n=$(wc -l < "$OUT/sdsgm_$SEQ.txt"); [ "$n" -eq "$(wc -l < $WORK/pairs_$SEQ.txt)" ] || status=FAIL
  f1=$(awk '/^SD-SGM/{print $4}' $OUT/metrics_$SEQ.txt); awk -v f=$f1 'BEGIN{exit !(f>0.5)}' || status=FAIL
done
echo "[demo] RESULT: $status"
