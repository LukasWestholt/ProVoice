# syntax=docker/dockerfile:1

FROM python:3.10

RUN --mount=type=cache,target=/root/.cache/pip python -m pip install --upgrade pip

RUN --mount=type=cache,target=/root/.cache/pip pip3 install torch==2.7.1 torchvision==0.22.1 \
    torchaudio==2.7.1 --index-url https://download.pytorch.org/whl/cu128

RUN --mount=type=cache,target=/root/.cache/pip pip3 install numpy==1.26.4 pandas==2.3.0 \
    matplotlib==3.10.3 opencv-python==4.11.0.86 tqdm==4.67.1 seaborn==0.13.2 \
    scipy==1.15.3 mediapipe==0.10.21 pyyaml==6.0.2 flask==3.0.3 carla==0.9.16

# For driverDistractedDetection
# RUN --mount=type=cache,target=/root/.cache/pip pip3 install dlib==20.0.0 imutils==0.5.4

# Install extra pip packages inside the env
RUN --mount=type=cache,target=/root/.cache/pip pip3 install dash==3.0.4 dash-bootstrap-components==2.0.3

RUN --mount=type=cache,target=/var/cache/apt,sharing=locked \
  --mount=type=cache,target=/var/lib/apt,sharing=locked \
  apt update && apt-get --no-install-recommends install -y libgl1

WORKDIR /app

COPY . .

EXPOSE 8050

ENV PYTHONPATH="/app/src:${PYTHONPATH}"

CMD ["python", "src/ProVoice/main.py", "participantid=001", "environment=city", "secondary_task=none", "functionname='Adjust seat positioning'", "modeltype=combined", "state_model=xlstm", "w_fcd=0.7"]
