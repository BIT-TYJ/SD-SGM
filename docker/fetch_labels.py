#!/usr/bin/env python3
"""Fetch only what the demo needs from the authors' OneDrive archive label-loop_data.zip (500 MB):
SegNet4D predictions of the chosen KITTI sequences + the SSC loop pairs. The archive is a stored
(uncompressed) zip that contains SegNet4D_predictions.zip and loop_data.zip, so members are read
with HTTP range requests through nested zipfile objects. No login: the public share link is
redeemed anonymously (cookies from the redirect chain), like a browser "Download" click.

  python3 fetch_labels.py OUT_DIR 08 [00 ...]
-> OUT_DIR/SegNet4D_predictions/kitti/<SEQ>/predictions/*.label, OUT_DIR/loop_data/...
"""
import sys, os, zipfile, struct, requests
from concurrent.futures import ThreadPoolExecutor

SHARE = 'https://1drv.ms/u/c/807229e8eebd9eb1/Edbvmep12YdGvGoyMPiKEVAB4VyR7-brHEzbJ_zFS3QeOQ?download=1'
UA = {'User-Agent': 'Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 Chrome/120 Safari/537.36'}


def session():
    import time
    for attempt in range(10):  # the OneDrive redirect chain answers 403 intermittently: retry
        s = requests.Session(); s.headers.update(UA)
        r = s.head(SHARE, allow_redirects=True, timeout=60)
        if r.ok and 'content-length' in r.headers:
            return s, r.url, int(r.headers['content-length'])
        print('[fetch] share redirect returned %d, retrying' % r.status_code, flush=True)
        time.sleep(5 * (attempt + 1))
    r.raise_for_status()


class RangeFile:
    """Seekable read-only view [base, base+size) of a remote file, read with HTTP Range."""
    def __init__(self, s, url, base, size):
        self.s, self.url, self.base, self.size, self.pos = s, url, base, size, 0
    def seek(self, off, whence=0):
        self.pos = off if whence == 0 else (self.pos + off if whence == 1 else self.size + off)
        return self.pos
    def tell(self): return self.pos
    def seekable(self): return True
    def readable(self): return True
    def read(self, n=-1):
        if n is None or n < 0: n = self.size - self.pos
        n = min(n, self.size - self.pos)
        if n <= 0: return b''
        a = self.base + self.pos
        import time
        for attempt in range(8):
            try:
                r = self.s.get(self.url, headers={'Range': 'bytes=%d-%d' % (a, a + n - 1)}, timeout=300)
                if r.status_code == 206 and len(r.content) == n: break
                print('[fetch] range read: HTTP %d, %d bytes; new session' % (r.status_code, len(r.content)), flush=True)
            except requests.RequestException as e:
                print('[fetch] range read error:', e, flush=True)
            time.sleep(3 * (attempt + 1))
            try:
                self.s, self.url, _ = session()  # cookies/redeem may have expired
            except Exception as e:
                print('[fetch] re-session failed:', e, flush=True)
        else:
            raise IOError('range read failed')
        self.pos += n
        return r.content


def inner(outer, name, s, url):
    info = outer.getinfo(name); assert info.compress_type == 0
    hdr = RangeFile(s, url, info.header_offset, 30).read(30)
    nlen, xlen = struct.unpack('<HH', hdr[26:30])
    return zipfile.ZipFile(RangeFile(s, url, info.header_offset + 30 + nlen + xlen, info.file_size))


def main(out, seqs):
    s, url, size = session()
    outer = zipfile.ZipFile(RangeFile(s, url, 0, size))
    print('[fetch] outer:', outer.namelist(), flush=True)
    loop = inner(outer, 'loop_data.zip', s, url)
    want = [n for n in loop.namelist() if '/pairs_kitti/neg_100/' in n and n.endswith('.txt')
            and os.path.basename(n)[:-4] in seqs]
    os.makedirs(out, exist_ok=True)
    for n in want:
        loop.extract(n, out); print('[fetch]', n, flush=True)
    pred = inner(outer, 'SegNet4D_predictions.zip', s, url)
    names = [n for n in pred.namelist() if n.endswith('.label')
             and any('/kitti/%s/predictions/' % q in n for q in seqs)]
    print('[fetch] %d label files for seqs %s (%.0f MB compressed)' % (
        len(names), seqs, sum(pred.getinfo(n).compress_size for n in names) / 1e6), flush=True)
    if not names:
        print('\n'.join(pred.namelist()[:20])); return

    infos = sorted((pred.getinfo(n) for n in names), key=lambda i: i.header_offset)
    def get(chunk):  # one nested-zip view per thread (RangeFile keeps a position)
        p = inner(outer, 'SegNet4D_predictions.zip', s, url)
        for i in chunk:
            p.extract(i.filename, out)
        return len(chunk)
    with ThreadPoolExecutor(8) as ex:
        print('[fetch] done:', sum(ex.map(get, [infos[k::8] for k in range(8)])), 'labels', flush=True)


if __name__ == '__main__':
    main(sys.argv[1], sys.argv[2:])
