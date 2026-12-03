import numpy as np


def is_moving(difference, pixel_thrs, count_thrs):
    """Returns True if the frame is deemed to be moving. This is when the 
    number of pixels with a brightness change over the pixel_thrs value, is 
    higher than the count_thrs value."""
    return (difference > pixel_thrs).sum() > count_thrs


def ab_diff(frame_1, frame_2):
    """Returns the absolute difference between two arrays. Plain subtraction 
    on unsigned 8-bit values wraps when the result would be negative."""
    return np.maximum(frame_1, frame_2) - np.minimum(frame_1, frame_2)
