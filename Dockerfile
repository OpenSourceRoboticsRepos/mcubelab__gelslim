#### Headless, offline replication image for GelSlim 3.0 (ICRA 2022) software.
####
#### The upstream GUI (Software/GUI/GelSlim) targets Ubuntu 18.04 + Python 2.7 + ROS Melodic and
#### streams images from a Raspberry Pi camera inside the sensor. This image reproduces the same
#### Python 2.7 stack (OpenCV 3.4.4 as in the GUI README) without ROS/hardware: small stand-in
#### modules (docker/demo/stubs) replace rospy/sensor_msgs, and docker/demo/gelslim_offline.py
#### drives the unmodified upstream scripts on the bundled sample images:
####   1. calibration.py      -> RGB->gradient lookup table from ball-press images (test_data/)
####   2. test_poisson.py     -> gradient lookup + fast Poisson (DST) depth reconstruction
####                             (reconstruction/images/ and held-out ball presses)
####   3. slip_detector_both.py -> marker-displacement slip flag on a replayed frame sequence
#### Figures/tables are written to /out (mount it to keep them). No GPU needed.
####
#### Build (from the repository root):
####   docker build --progress=plain -t osrr/mcubelab__gelslim:demo .
#### Run the demo (~5-10 min on 3 cores; prints "[demo] RESULT: PASS|FAIL"):
####   docker run --rm --cpus=3 --name osrr_gelslim -v $PWD/out:/out osrr/mcubelab__gelslim:demo
#### Options: -e DEMO_SPLIT=all  (calibrate on all samples as upstream, no held-out evaluation)
#### Shell:   docker run --rm -it --name osrr_gelslim osrr/mcubelab__gelslim:demo bash
FROM ubuntu:18.04

ENV DEBIAN_FRONTEND=noninteractive LANG=C.UTF-8 MPLBACKEND=Agg
RUN apt-get update && apt-get install -y --no-install-recommends \
        python python-pip python-setuptools python-wheel python-psutil python-tk python-subprocess32 \
        libglib2.0-0 libsm6 libxext6 libxrender1 unzip ca-certificates \
    && rm -rf /var/lib/apt/lists/*

# Versions of the GUI era (2020); last Python 2.7 wheels.
RUN python -m pip install --no-cache-dir \
        numpy==1.16.6 scipy==1.2.3 matplotlib==2.2.5 \
        opencv-python==3.4.4.19 \
        PyWavelets==1.0.3 networkx==2.2 Pillow==6.2.2 cloudpickle==1.3.0 \
        scikit-image==0.14.5

COPY . /opt/gelslim
ENV PYTHONPATH=/opt/gelslim/docker/demo/stubs
WORKDIR /opt/gelslim
CMD ["bash", "/opt/gelslim/docker/demo/run_demo.sh"]
