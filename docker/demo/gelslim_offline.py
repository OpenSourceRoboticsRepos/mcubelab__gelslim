# -*- coding: utf-8 -*-
"""Offline, headless driver for the GelSlim 3.0 GUI scripts (Python 2.7).

Runs the *unmodified* upstream scripts from a scratch copy of Software/GUI/GelSlim:
  1. calibration.py        (ball-press images -> RGB->gradient lookup table)
  2. test_poisson.py       (lookup + fast_poisson depth reconstruction, figure)
  3. slip_detector_both.py (marker tracking slip flag, frames injected instead of ROS)
GUI calls are neutralised: cv2.imshow/destroyAllWindows -> no-op, cv2.waitKey -> 27 (ESC,
accepts the automatic contact circle in calibration.py), plt.show -> savefig into OUT.
"""
from __future__ import print_function
import os, sys, glob, re, shutil, runpy, json
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
import numpy as np
import cv2

SRC = sys.argv[1]          # upstream Software/GUI/GelSlim
WORK = sys.argv[2]         # scratch copy
OUT = sys.argv[3]          # results
SPLIT = os.environ.get('DEMO_SPLIT', 'heldout')

cv2.imshow = lambda *a, **k: None
cv2.waitKey = lambda *a, **k: 27
cv2.destroyAllWindows = lambda *a, **k: None
_fig_target = {'path': None}
def _show(*a, **k):
    if _fig_target['path']:
        plt.savefig(_fig_target['path'], dpi=110, bbox_inches='tight')
    plt.close('all')
plt.show = _show

checks = []
def check(name, ok, detail):
    checks.append((name, bool(ok), detail))
    print('[demo] CHECK %-34s %s  %s' % (name, 'ok  ' if ok else 'FAIL', detail))
    sys.stdout.flush()

def num(path):
    return int(re.findall(r'(\d+)\.jpg$', path)[0])

# ---------------------------------------------------------------- setup
if os.path.exists(WORK):
    shutil.rmtree(WORK)
shutil.copytree(SRC, WORK)
os.chdir(WORK)
sys.path.insert(0, WORK)
# The repo ships fast_poisson.pyc / calibration.pyc / gui.pyc next to their sources. Check that
# the compiled fast_poisson runs under this CPython 2.7 and matches the source, then remove the
# .pyc files so the .py sources are what runs below.
import imp
fp_src = imp.load_source('fp_src', 'fast_poisson.py')
fp_pyc = imp.load_compiled('fp_pyc', 'fast_poisson.pyc')
rng = np.random.RandomState(0)
gx, gy = rng.randn(60, 80), rng.randn(60, 80)
pyc_diff = float(np.abs(fp_src.fast_poisson(gx, gy) - fp_pyc.fast_poisson(gx, gy)).max())
cal_pyc_ok = True
try:
    _argv = sys.argv
    sys.argv = ['calibration.pyc', '-d', '7.6', '-p', '80']  # module-level float() of CLI args
    imp.load_compiled('cal_pyc', 'calibration.pyc')
    sys.argv = _argv
except Exception as e:
    cal_pyc_ok = False
    print('[demo] calibration.pyc load error: %r' % e)
check('bundled .pyc load under py2.7', pyc_diff < 1e-9 and cal_pyc_ok,
      'fast_poisson.pyc vs .py max diff %.1e; calibration.pyc imports=%s' % (pyc_diff, cal_pyc_ok))
for f in glob.glob('*.pyc'):
    os.remove(f)
for d in ('videos', 'load_bundled'):
    if not os.path.isdir(d):
        os.makedirs(d)
for f in glob.glob('load/*.npy'):
    shutil.move(f, 'load_bundled/')
samples = sorted(glob.glob('test_data/sample_*.jpg'), key=num)
heldout = []
if SPLIT != 'all':
    os.makedirs('heldout')
    for s in samples:
        if num(s) % 2 == 1:
            shutil.move(s, 'heldout/')
            heldout.append(os.path.join('heldout', os.path.basename(s)))
calib_set = sorted(glob.glob('test_data/sample_*.jpg'), key=num)
print('[demo] %d sample images: %d for calibration, %d held out (split=%s)'
      % (len(samples), len(calib_set), len(heldout), SPLIT))

# ---------------------------------------------------------------- 1. calibration
print('[demo] === 1. calibration.py (lookup table) ===')
sys.argv = ['calibration.py', '-d', '7.6', '-p', '80']
import time
t0 = time.time()
runpy.run_path('calibration.py', run_name='__main__')
t_cal = time.time() - t0
used = len(glob.glob('test_data/sample_*.jpg'))
table = np.load('load/table_3_smooth.npy')
count = np.load('load/count_map.npy')
filled = int((count > 0).sum())
filled_s = int((np.abs(table).sum(-1) > 0).sum())
print('[demo] calibration %.0f s; images kept %d/%d; filled bins %d raw, %d after smoothing; '
      'gradient range [%.3f, %.3f]' % (t_cal, used, len(calib_set), filled, filled_s,
                                         table.min(), table.max()))
check('calibration table generated', filled > 1000 and np.isfinite(table).all(),
      '%d filled bins of 90^3' % filled)
bund = np.load('load_bundled/table_3_smooth.npy')
both = (np.abs(table).sum(-1) > 0) & (np.abs(bund).sum(-1) > 0)
corr = [float(np.corrcoef(table[both][:, i], bund[both][:, i])[0, 1]) for i in (0, 1)]
print('[demo] vs bundled load/table_3_smooth.npy: %d common bins, corr gx %.3f gy %.3f'
      % (int(both.sum()), corr[0], corr[1]))
check('table agrees with bundled table', min(corr) > 0.5,
      'corr gx %.2f gy %.2f on %d common bins' % (corr[0], corr[1], int(both.sum())))

# slice figure of the table (gx, gy at mid blue bin)
fig, ax = plt.subplots(2, 2, figsize=(8, 7))
for j, (t, nm) in enumerate(((table, 'replicated'), (bund, 'bundled'))):
    for i in (0, 1):
        ax[j, i].imshow(t[45, :, :, i], cmap='coolwarm', vmin=-0.3, vmax=0.3)
        ax[j, i].set_title('%s table, %s (blue bin 45)' % (nm, 'gx' if i == 0 else 'gy'), fontsize=8)
plt.savefig(os.path.join(OUT, 'calibration_table_slices.png'), dpi=100)
plt.close('all')

# ---------------------------------------------------------------- 2. reconstruction
print('[demo] === 2. test_poisson.py (gradient lookup + Poisson depth) ===')
TABLE = './load/table_3_smooth.npy'
PIXMM = 0.10577     # mm/px used by calibration.py (BallRad 3.8 mm)
BALL_R = 7.6 / 2

def reconstruct(img_path, tag):
    sys.argv = ['test_poisson.py', '-n', img_path, '-c', TABLE, '-d', '4.76', '-p', '80']
    _fig_target['path'] = os.path.join(OUT, 'recon_%s.png' % tag)
    g = runpy.run_path('test_poisson.py', run_name='__main__')
    d = g['depth2']
    np.save(os.path.join(OUT, 'depth_%s.npy' % tag), d.astype(np.float32))
    return d, g

def contact_region(g):
    """Contact mask for evaluation. test_poisson's own contact_detection() compares the raw
    frame (markers present) with the marker-inpainted reference, so every marker dot counts as
    contact (mask ~ whole image). Here marker pixels are excluded before thresholding."""
    diff = np.max(np.abs(g['test_img'] - g['ref_blur']), axis=2)
    mk = cv2.dilate(g['marker_mask'].astype(np.uint8), np.ones((7, 7), np.uint8))
    c = ((diff > 25) & (mk == 0)).astype(np.uint8)
    c = cv2.morphologyEx(c, cv2.MORPH_OPEN, np.ones((3, 3), np.uint8))
    c = cv2.morphologyEx(c, cv2.MORPH_CLOSE, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (15, 15)))
    n, lab, st, _ = cv2.connectedComponentsWithStats(c)
    if n < 2:
        return np.zeros(c.shape, bool)
    return lab == 1 + int(np.argmax(st[1:, cv2.CC_STAT_AREA]))

rec_rows = []
for p in sorted(glob.glob('reconstruction/images/reconstruct_*.jpg'), key=num):
    d, g = reconstruct(p, 'reconstruct_%d' % num(p))
    cm = contact_region(g)
    area = int(cm.sum())
    pk = float(d.max())
    inside = float(d[cm].mean()) if area else 0.0
    outside = float(d[~cm].mean())
    rec_rows.append((os.path.basename(p), area, pk, inside, outside))
    print('[demo] %-20s contact %6d px  depth max %.3f mm  mean in contact %.3f  outside %.3f'
          % (os.path.basename(p), area, pk, inside, outside))
pressed = [r for r in rec_rows if r[1] > 1000]
noc = [r for r in rec_rows if r[1] <= 1000]
check('reconstruction runs on all images', len(rec_rows) == len(glob.glob('reconstruction/images/reconstruct_*.jpg')),
      '%d images' % len(rec_rows))
check('depth higher in contact (>1.5x)', len(pressed) > 0 and all(r[3] > 1.5 * max(r[4], 1e-6) for r in pressed),
      '%d pressed images; in/out mean ratio min %.1f' %
      (len(pressed), min([r[3] / max(r[4], 1e-6) for r in pressed]) if pressed else 0))
if noc:
    check('no-contact frame: small depth', max(r[2] for r in noc) < 0.5 * np.median([r[2] for r in pressed]),
          'no-contact peak %.2f mm vs pressed median %.2f mm'
          % (max(r[2] for r in noc), np.median([r[2] for r in pressed])))

# held-out ball presses: geometry check (spherical cap of radius 3.8 mm)
ball_rows = []
eval_set = heldout if heldout else calib_set
for p in eval_set:
    d, g = reconstruct(p, 'ball_%d' % num(p))
    blob = contact_region(g)
    if blob.sum() < 200:
        print('[demo] ball sample_%d: no contact region found, skipped' % num(p))
        continue
    a_px = np.sqrt(blob.sum() / np.pi)
    a_mm = a_px * PIXMM
    h_exp = BALL_R - np.sqrt(max(BALL_R ** 2 - min(a_mm, BALL_R) ** 2, 0))
    # fit z = c - r^2/(2R) around the peak (pixels above 50 % of peak inside the blob)
    dd = d * blob
    iy, ix = np.unravel_index(np.argmax(dd), dd.shape)
    sel = blob & (d > 0.5 * dd.max())
    yy, xx = np.nonzero(sel)
    r2 = ((xx - ix) ** 2 + (yy - iy) ** 2) * PIXMM ** 2
    if sel.sum() > 20 and np.ptp(r2) > 0:
        A = np.vstack([np.ones_like(r2), r2]).T
        c, b = np.linalg.lstsq(A, d[sel], rcond=None)[0]
        R_fit = -1.0 / (2 * b) if b < 0 else float('inf')
    else:
        R_fit = float('nan')
    ball_rows.append((num(p), a_mm, h_exp, float(dd.max()), R_fit))
    print('[demo] ball sample_%-3d contact radius %.2f mm  expected cap %.3f mm  '
          'reconstructed peak %.3f mm  fitted R %.2f mm' % ball_rows[-1])
if ball_rows:
    br = np.array(ball_rows)
    ratio = br[:, 3] / np.maximum(br[:, 2], 1e-6)
    Rf = br[np.isfinite(br[:, 4]), 4]
    print('[demo] ball presses (%d): peak/expected depth median %.2f (IQR %.2f-%.2f); '
          'fitted radius median %.2f mm (true %.2f)'
          % (len(br), np.median(ratio), np.percentile(ratio, 25), np.percentile(ratio, 75),
             np.median(Rf) if len(Rf) else float('nan'), BALL_R))
    check('ball depth plausible (0.33-3x cap)', 1. / 3 < np.median(ratio) < 3,
          'median peak/expected %.2f' % np.median(ratio))
    check('ball curvature plausible (1.9-7.6mm)', len(Rf) and BALL_R / 2 < np.median(Rf) < 2 * BALL_R,
          'median fitted R %.2f mm' % (np.median(Rf) if len(Rf) else float('nan')))
    with open(os.path.join(OUT, 'ball_presses.csv'), 'w') as f:
        f.write('sample,contact_radius_mm,expected_cap_mm,recon_peak_mm,fitted_R_mm\n')
        for r in ball_rows:
            f.write('%d,%.4f,%.4f,%.4f,%.4f\n' % r)

# ---------------------------------------------------------------- 3. slip detection
print('[demo] === 3. slip_detector_both.py (marker displacement, replayed frames) ===')
from sensor_msgs.msg import CompressedImage
sdb = imp.load_source('slip_detector_both', 'slip_detector_both.py')
det = sdb.slip_detector()

def frame(img):
    ok, buf = cv2.imencode('.jpg', img)
    return CompressedImage(buf.tobytes())

ref = cv2.imread('test_data/ref.jpg')
press = cv2.imread('reconstruction/images/reconstruct_5.jpg')
seq = [('ref (init)', ref), ('ref', ref), ('ref', ref)]
for s in [p for p in sorted(glob.glob('test_data/sample_*.jpg'), key=num)][:3]:
    seq.append(('press %s' % os.path.basename(s), cv2.imread(s)))
for k in (1, 2, 3, 4, 6, 8):
    M = np.float32([[1, 0, k], [0, 1, 0]])
    seq.append(('ref shifted %dpx (synthetic shear)' % k,
                cv2.warpAffine(ref, M, (ref.shape[1], ref.shape[0]), borderMode=cv2.BORDER_REFLECT)))
slip_rows = []
for name, img in seq:
    det.call_back1(frame(img))
    m = float(getattr(det, 'absmotion1', 0.0))
    slip_rows.append((name, m, bool(det.slip_indicator1)))
    print('[demo] slip frame %-38s mean marker motion %.2f px  slip=%s' % slip_rows[-1])
static_ok = all(not r[2] for r in slip_rows if r[0] == 'ref')
big_ok = all(r[2] for r in slip_rows if 'shifted 6' in r[0] or 'shifted 8' in r[0])
small_ok = all(not r[2] for r in slip_rows if 'shifted 1px' in r[0] or 'shifted 2px' in r[0])
check('slip flag: static frames -> no slip', static_ok, '')
check('slip flag: 1-2px shift -> no slip', small_ok, 'threshold collideThre=2.5 px')
check('slip flag: 6-8px shift -> slip', big_ok, '')

# ---------------------------------------------------------------- summary
with open(os.path.join(OUT, 'summary.json'), 'w') as f:
    json.dump({'checks': checks, 'reconstruct': rec_rows, 'ball': ball_rows, 'slip': slip_rows,
               'table_corr': corr, 'filled_bins': filled}, f, indent=1)
for d in ('load',):
    for fn in glob.glob(d + '/*.npy'):
        shutil.copy(fn, OUT)
n_ok = sum(c[1] for c in checks)
print('[demo] %d/%d checks passed; outputs in %s' % (n_ok, len(checks), OUT))
print('[demo] RESULT: %s' % ('PASS' if n_ok == len(checks) else 'FAIL'))
sys.exit(0 if n_ok == len(checks) else 1)
