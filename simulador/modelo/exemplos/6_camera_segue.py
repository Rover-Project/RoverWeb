"""Só a câmera se move, acompanhando a bola com o pan-tilt. Cenário: Bola em movimento."""
from pathlib import Path

import cv2

from roverlib import ProcessingImage, Rover

CONFIG = Path(__file__).resolve().parents[1] / "config.yaml"

with Rover.from_config(CONFIG) as rover:
    while True:
        frame = rover.camera.get_frame()
        m = cv2.moments(ProcessingImage.color_segmentation(frame), binaryImage=True)
        if m["m00"] > 150:
            altura, largura = frame.shape[:2]
            erro_x = m["m10"] / m["m00"] / largura - 0.5      # positivo: à direita
            erro_y = m["m01"] / m["m00"] / altura - 0.5       # positivo: abaixo
            rover.pan_tilt.pan(erro_x * 40 if abs(erro_x) > 0.04 else 0)
            if abs(erro_y) > 0.05:
                rover.pan_tilt.tilt_to(rover.pan_tilt.tilt_angle - 6 * erro_y)
        else:
            rover.pan_tilt.stop_pan()
        cv2.putText(frame, f"pan {rover.pan_tilt.pan_position:.0f} graus", (10, 35),
                    cv2.FONT_HERSHEY_SIMPLEX, 0.9, (0, 200, 0), 2)
        cv2.imshow("Camera", frame)
        if cv2.waitKey(1) & 0xFF == ord("q"):
            break
