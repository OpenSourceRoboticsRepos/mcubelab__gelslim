# CLAUDE.md

## What this is

GelSlim 3.0 (Taylor et al., ICRA 2022): a compact vision-based tactile finger measuring contact
shape, force and slip. The repository is mostly **hardware** (CAD/STL/STEP of body and shaping
lens, KiCad/Gerber files of the LED driver and harness, BOMs, a fabrication PDF) plus a small
Python 2.7 GUI in `Software/GUI/GelSlim` that talks to a Raspberry Pi camera over ROS Melodic.
No force-estimation code is published (README: "Tangential/Normal Force Calculation" not present).

## Software layout (`Software/GUI/GelSlim`)

- `gui.py` (+ `gui.pyc`): Tkinter GUI; launches the scripts below via `os.system`, starts
  `roscore` + `ssh raspi ... roslaunch raspberry_new.launch` (`ROS.sh`, `raspi_connect.sh`).
- `img_processor.py` / `recon_jpg.py`: capture frames from `/raspicam_node1/image/compressed`
  into `test_data/` (calibration ball presses + `ref.jpg`) or `reconstruction/images/`.
- `calibration.py` (+ `.pyc`): marker masking (blob detection + inpainting), contact circle of
  the calibration ball (interactive key loop: ESC accepts), analytic sphere gradients, 90^3
  RGB-difference -> (gx, gy) lookup table, nearest-neighbour hole filling;
  writes `load/table_3.npy`, `load/count_map.npy`, `load/table_3_smooth.npy`.
  Hard-coded ball radius 3.8 mm and 0.10577 mm/px (CLI args are ignored).
- `fast_poisson.py` (+ `.pyc`): DST-based Poisson integration of the gradient field.
- `test_poisson.py`: offline reconstruction of one image: `-n img -c table -d ballmm -p ballpx`;
  applies the `abe_corr.npz` undistortion remap, lookup, Poisson, 6-panel matplotlib figure.
- `depth_realtime.py`: same pipeline live on the ROS stream (OpenCV window).
- `slip_detector_both.py`: marker tracking on two sensors' streams; slip flag when mean marker
  displacement > 2.5 px (`collideThre`); writes an AVI to `./videos/`.
- Data: `test_data/` (ref + 41 ball presses, 427x320), `reconstruction/images/` (11 frames of a
  pressed object), `load/` (precomputed tables), `reconstruction/plots/` (upstream figures).
- All `.pyc` are CPython 2.7 (magic 03f3) and all have their `.py` source in the repo.

## Docker (replication)

- `Dockerfile` (Ubuntu 18.04, Python 2.7, OpenCV 3.4.4.19, numpy 1.16, scipy 1.2,
  matplotlib 2.2, scikit-image 0.14; no ROS, no GPU).
- `docker/demo/stubs/`: minimal `rospy`, `sensor_msgs.msg`, `std_msgs.msg`,
  `visualization_msgs.msg`, `std_srvs.srv` so the scripts import without ROS.
- `docker/demo/gelslim_offline.py`: copies the GelSlim folder to a scratch dir and runs the
  unmodified upstream scripts with `runpy`, with `cv2.imshow` no-op, `cv2.waitKey` -> 27 and
  `plt.show` -> savefig: calibration on the even-numbered ball presses, reconstruction of
  `reconstruction/images/*` and of the held-out odd ball presses (sphere geometry check),
  slip flag on a replayed sequence (static, presses, synthetic 1-8 px shifts).
- `docker/demo/run_demo.sh`: entry point; prints `[demo] RESULT: PASS|FAIL`.

```bash
docker build --progress=plain -t osrr/mcubelab__gelslim:demo .
docker run --rm --cpus=3 --name osrr_gelslim -v $PWD/out:/out osrr/mcubelab__gelslim:demo
```
Outputs in `out/`: `recon_*.png` (upstream 6-panel figure), `depth_*.npy`,
`calibration_table_slices.png`, `ball_presses.csv`, `summary.json`, generated tables.
