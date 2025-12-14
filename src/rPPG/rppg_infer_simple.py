import collections
import threading
import queue
import time
from pathlib import Path

import cv2
import numpy as np
from mmrphys.tools.run_inference.infer_from_video import RemoteVitalSigns, SignalProcessor, InferenceWorker, \
    FaceDetector, SignalPlotter

class SignalPlotterMock:
    def __init__(self, fs, plot_duration, is_live_capture):
        self.fs = fs
        self.plot_duration = plot_duration
        self.is_live_capture = is_live_capture
        self.should_stop = False
        self.is_paused = False

class OnlineRPPG(RemoteVitalSigns):
    """
    A simple real-time rPPG interface that returns BPM when enough frames
    are accumulated.
    """
    def __init__(self,
                 frame_rate: int =20,
                 window_size: int =80,
                 batch_size: int =30,
                 crop_size: int =72,
                 device: str = "cuda"):
        self.window_size = window_size
        self.batch_size = batch_size
        self.device = device
        self.ingest_count_frame = 0

        config = {
            'model': {'path': '.venv/lib/python3.10/site-packages/mmrphys/final_model_release/SCAMPS/SCAMPS_MMRPhysSEF_BVP_RSP_RGBx180x9_SFSAM_Label_Epoch0.pth',
                      'type': 'torch', 'input_shape': {'num_frames': 181, 'channels': 3, 'height': crop_size, 'width': crop_size}},
            'video': {'path': 0, 'sampling_rate': frame_rate},
            'processing': {
                'plot_duration': 20,  # seconds
                'face_detection_interval': 30,  # frames
                'inference_interval': 180  # frames
            }}
        # super().__init__(config, ".")

        self.model_path = Path(config['model']['path'])
        if not self.model_path.exists():
            raise FileNotFoundError(f"Model file not found: {self.model_path}")

        try:
            self.video_file = int(config['video']['path'])
        except ValueError:
            self.video_file = Path(config['video']['path'])
            if not self.video_file.exists():
                raise FileNotFoundError(f"Video file not found: {self.video_file}")

        # Initialize all parameters from config
        self.model_type = config['model']['type']
        self.num_frames = config['model']['input_shape']['num_frames']
        self.in_channels = config['model']['input_shape']['channels']
        self.height = config['model']['input_shape']['height']
        self.width = config['model']['input_shape']['width']
        self.fs = config['video']['sampling_rate']
        self.face_detection_interval = int(config['processing']['face_detection_interval'])
        self.inference_interval = int(config['processing']['inference_interval'])
        self.plot_duration = config['processing']['plot_duration']

        # Initialize components
        self.signal_processor = SignalProcessor(self.fs)
        self.model_instance = InferenceWorker(config)
        self.face_detector = FaceDetector()

        # Initialize buffers
        self.init_buffers()

        # Initialize threading components
        self.frame_queue = queue.Queue(maxsize=100)
        self.result_queue = queue.Queue()
        self.stop_event = threading.Event()

        self.is_live_capture = True
        self.plotter = SignalPlotterMock(self.fs, self.plot_duration, self.is_live_capture)

        # Additional buffer initialization for smooth updates
        self.signal_buffer_size = int(self.fs * self.plot_duration)
        self.bvp_buffer = collections.deque(maxlen=self.signal_buffer_size)
        self.rsp_buffer = collections.deque(maxlen=self.signal_buffer_size)

        # Setup output files
        config_stem = Path(".").stem
        # Extract video name, append timestamp for live video
        if isinstance(self.video_file, Path):
            root_path = self.video_file.parent
            vid_name = self.video_file.stem
        else:
            # Default to Downloads folder for live capture
            root_path = Path.home().joinpath('Downloads', 'rPhys')
            vid_name = f"{time.strftime('%Y%m%d_%H%M%S')}"
            root_path.mkdir(exist_ok=True, parents=True)

        self.json_filename = root_path.joinpath(f"{config_stem}_{vid_name}_estimated.json")
        self.plot_filename = root_path.joinpath(f"{config_stem}_{vid_name}_estimated.png")

        self.inference_thread = threading.Thread(target=self.inference_thread)
        self.inference_thread.start()
        print("OnlineRPPG STARTED!")

    def __del__(self):
        self.frame_queue.put(None)
        self.stop_event.set()
        self.plotter.should_stop = True
        self.inference_thread.join()


    # ------------------------------------------------------------
    def add_frame(self, face_frame: np.ndarray):
        """
        Add a single input frame and compute BPM when window is full.
        Returns:
            bpm (float) or None
        """

        if self.stop_event.is_set():
            return None

        # Resize to expected network input size
        processed_frame = cv2.cvtColor(face_frame, cv2.COLOR_BGR2RGB)
        processed_frame = cv2.resize(processed_frame, (self.width, self.height))
        processed_frame = processed_frame[np.newaxis, :, :, :]
        processed_frame = processed_frame.transpose(0, 3, 1, 2)

        print("new frame to OnlineRPPG add")

        try:
            self.frame_queue.put((self.ingest_count_frame, face_frame, processed_frame, True),
                                 timeout=0.01)
        except queue.Full:
            print("Frame queue full!")  # Debug print
            return None

        self.ingest_count_frame += 1

        data = self.result_queue.get()
        if data is None:
            return None

        face_frame, bvp, rsp, hr, rr, face_detected = data
        bpm = hr
        print(f"BPM: {bpm}")
        return bpm
