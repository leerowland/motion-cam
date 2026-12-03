import os
import signal
import time
from datetime import datetime as dt

import cv2
from picamera2 import Picamera2
from picamera2.encoders import H264Encoder, Quality
from picamera2.outputs import PyavOutput

import detector as det


# Variables
pixel_thrs = 20 # Change in brightness required to register as a pixel seeing movement.
count_thrs = 500 # Number of pixels over the pixel threshold to register as a frame seeing movement.
motion_cooldown = 5 # Time in seconds that the camera records after motion has stopped.
image_capture = 0.25 # Time in seconds between frame movement checks.
filming = False # True if camera is filming. Used by Finally block to shutdown programme properly.
running = True # True if main loop is running. Used by handle_sigterm to shutdown programme properly. 
# Below finds current file directory so that programme can be used on different machines. 
directory = f"{os.path.dirname(os.path.abspath(__file__))}/video_recordings" 

def make_directory():
    """Creates a directory to store video recordings in, labelled by date"""
    os.makedirs(f"{directory}/{dt.now().strftime('%Y-%m-%d')}", exist_ok=True)

def blur(frame, height):
    """Blurs the frame to smooth anomalies. Frame array indexed this way as YUV420 stacks vertically and the 
    first height rows are the brightness data."""
    return cv2.GaussianBlur(frame[:height,:], (5,5), 0)

def handle_sigterm(signum, frame):
    """Used to shutdown properly if systemctl stop received while recording"""
    global running
    print("Termination signal received, running stopped.")
    running = False

signal.signal(signal.SIGTERM, handle_sigterm)

# Creating the camera and configuring
cam = Picamera2()
config = cam.create_video_configuration(main={"format": "YUV420"}, lores={"size": (640, 360), "format": "YUV420"})
cam.configure(config)
try:
    cam.start()

    # Encoder and directory
    encoder = H264Encoder()
    make_directory()

    time.sleep(2) # 2 Seconds to allow the camera to warm up
    cam_controls = cam.capture_metadata() # Captures the cam metadata after warm up for use below

    # Used to freeze camera controls so that natural changes in brightness don't consistently register as movement 
    control_dict= ({"AeEnable": False,
                    "ExposureTime": cam_controls["ExposureTime"],
                    "AnalogueGain": cam_controls["AnalogueGain"],
                    "AwbEnable": False,
                    "ColourGains": cam_controls["ColourGains"]})

    cam.set_controls(control_dict)
    frame_1 = cam.capture_array("lores")
    # YUV420 outputs an array of height x 1.5 of the image
    height = int(frame_1.shape[0]/1.5)
    frame_1 = blur(frame_1, height)
    print("Camera Running")

# Main loop
    while running:
        frame_2 = cam.capture_array("lores")
        frame_2 = blur(frame_2, height)
        difference = det.ab_diff(frame_1, frame_2)
        frame_1 = frame_2

        if det.is_moving(difference, pixel_thrs, count_thrs):
            last_motion_time = time.time()
            if not filming:
                destination = (
                    f"{directory}/{dt.now().strftime('%Y-%m-%d')}/"
                    f"{dt.now().strftime('%Y-%m-%d_%H-%M-%S')}.mp4"
                )
                make_directory()
                output = PyavOutput(destination)
                filming = True
                cam.start_encoder(encoder, output, quality=Quality.MEDIUM)
                print("Starting Filming")

        elif filming: # noqa: SIM102 - keep nested, pre-roll logic will be going here
            if last_motion_time + motion_cooldown <= time.time():
                cam.stop_encoder()
                print("Stopping Filming")
                print("Video Saved")
                filming = False

        time.sleep(image_capture)
finally:
    if filming:
        cam.stop_encoder()
    cam.stop()
    print("Camera Shutdown Correctly")
