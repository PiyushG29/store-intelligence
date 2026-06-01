from dataclasses import dataclass

import cv2
import numpy as np


@dataclass
class StaffClassifier:
    uniform_hue_range: tuple[int, int] = (100, 130)
    min_saturation: int = 50
    min_uniform_ratio: float = 0.22
    max_upper_body_ratio: float = 0.45

    def is_staff(self, crop_bgr: np.ndarray, zones_visited: int = 0) -> tuple[bool, float]:
        if crop_bgr is None or crop_bgr.size == 0:
            return False, 0.0

        upper_body = self._upper_body_crop(crop_bgr)
        if upper_body.size == 0:
            return False, 0.0

        hsv = cv2.cvtColor(upper_body, cv2.COLOR_BGR2HSV)
        hue_low, hue_high = self.uniform_hue_range
        hue = hsv[:, :, 0]
        saturation = hsv[:, :, 1]

        if hue_low <= hue_high:
            hue_mask = (hue >= hue_low) & (hue <= hue_high)
        else:
            hue_mask = (hue >= hue_low) | (hue <= hue_high)

        uniform_mask = hue_mask & (saturation > self.min_saturation)
        uniform_ratio = float(np.count_nonzero(uniform_mask)) / float(uniform_mask.size)
        movement_bonus = 0.08 if zones_visited >= 4 else 0.0
        confidence = min(0.99, uniform_ratio + movement_bonus)

        return confidence >= self.min_uniform_ratio, confidence

    def _upper_body_crop(self, crop_bgr: np.ndarray) -> np.ndarray:
        height = crop_bgr.shape[0]
        upper_height = max(1, int(height * self.max_upper_body_ratio))
        return crop_bgr[:upper_height, :]
