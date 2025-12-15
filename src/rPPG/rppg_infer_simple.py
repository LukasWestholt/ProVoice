import random
import threading
import queue
from pathlib import Path
import site

import cv2
import numpy as np
from mmrphys.tools.run_inference.infer_from_frames import RemoteVitalSigns

class OnlineRPPG(RemoteVitalSigns):
    """
    A simple real-time rPPG interface that returns BPM when enough frames
    are accumulated.
    """
    def __init__(self,
                 frame_rate: int = 20,
                 window_size: int = 80,
                 batch_size: int = 30,
                 crop_size: int = 72,
                 device: str = "cuda"):
        self.window_size = window_size
        self.batch_size = batch_size
        self.device = device
        self.ingest_count_frame = 0

        site_packages = Path(site.getsitepackages()[1])
        model_path = site_packages / "mmrphys" / "final_model_release" / "SCAMPS" / \
                     "SCAMPS_MMRPhysSEF_BVP_RSP_RGBx180x9_SFSAM_Label_Epoch0.pth"
        config = {
            'model': {'path': model_path,
                      'type': 'torch', 'input_shape': {'num_frames': 181, 'channels': 3, 'height': crop_size, 'width': crop_size}},
            'video': {'sampling_rate': frame_rate},
            'processing': {
                'plot_duration': 20,  # seconds
                'inference_interval': 180  # frames
            }}

        super().__init__(config)

        self.inference_thread = threading.Thread(target=self.inference_thread)
        self.inference_thread.start()
        print("OnlineRPPG STARTED!")

    def __del__(self):
        self.stop()

    def stop(self):
        self.frame_queue.put(None)
        self.stop_event.set()
        self.inference_thread.join()

    def add_frame(self, face_frame: np.ndarray):
        """
        Add a single input frame and compute BPM when window is full.
        Returns:
            bpm (float) or None
        """

        if self.stop_event.is_set():
            print("interrupt add_frame")
            return None

        # Resize to expected network input size
        processed_frame = cv2.cvtColor(face_frame, cv2.COLOR_BGR2RGB)
        processed_frame = cv2.resize(processed_frame, (self.width, self.height))
        processed_frame = processed_frame[np.newaxis, :, :, :]
        processed_frame = processed_frame.transpose(0, 3, 1, 2)

        try:
            self.frame_queue.put((self.ingest_count_frame, face_frame, processed_frame, True),
                                 timeout=0.01)
        except queue.Full:
            print("Frame queue full!")
            return None

        self.ingest_count_frame += 1

        try:
            data = self.result_queue.get(block=False)
        except queue.Empty:
            return None
        if data is None:
            return None

        face_frame, bvp, rsp, hr, rr, face_detected = data
        bpm = hr
        print(f"BPM: {bpm}")
        return bpm
