"""
Real-Time Black Ice Detection System.

Implements the multi-sensor pipeline:
- Module 1 — Sensor Acquisition: RGB Camera + MLX90640 Thermal Array + 2D LiDAR
- Module 2 — Temperature Screening: Calibrated road surface temperature vs icing-risk range
- Vision Model — Input image and output if it is black ice or not
- Module 5 — LiDAR Association: 2D ray association, center distance estimation, specular detection

Final Output:
Road condition · Ice confidence · Patch bounding box · Estimated distance · Uncertainty status
"""

import time
import cv2
import numpy as np
from pathlib import Path
from src.pipeline.black_ice_pipeline import BlackIcePipeline

# ---------------- LED SETUP (Pi compatible with graceful PC fallback) ----------------
LED_PIN = 17
gpio_handle = None
try:
    import lgpio
    gpio_handle = lgpio.gpiochip_open(0)
    lgpio.gpio_claim_output(gpio_handle, LED_PIN, 0)
    print("✓ Hardware GPIO LED alert enabled (Pin 17)")
except Exception:
    print("ℹ Hardware GPIO not detected (running in PC/simulation mode)")


def main():
    print("=" * 70)
    print("BLACK ICE MULTI-SENSOR DETECTION SYSTEM RUNNING")
    print("Pipeline: Camera + MLX90640 + 2D LiDAR -> Temp Screening -> LiDAR Assoc")
    print("Press 'q' in video window to exit")
    print("=" * 70)

    # Initialize complete multi-sensor pipeline
    pipeline = BlackIcePipeline(
        config_path="configs/sensor_pipeline.yaml",
        device="cuda:1",  # Falls back to CPU if CUDA is not available
        force_simulator=False
    )

    # Start Module 1 acquisition
    pipeline.sensor_hub.start()

    try:
        while True:
            # Module 1: Synchronized acquisition
            frame = pipeline.sensor_hub.acquire_frame()
            if frame is None or frame.rgb_frame is None:
                time.sleep(0.01)
                continue

            # Run through Module 2, Vision Model, Module 5, and Decision Fusion
            output = pipeline.process_sensor_frame(frame)

            # Hardware LED Alert
            is_hazard = (output.road_condition == "BLACK_ICE_HAZARD")
            if gpio_handle is not None:
                try:
                    lgpio.gpio_write(gpio_handle, LED_PIN, 1 if is_hazard else 0)
                except Exception:
                    pass

            # Terminal log in requested Final Output format
            dist_str = f"{output.estimated_distance:.2f} m" if output.estimated_distance is not None else "N/A"
            bbox_str = str(output.patch_bbox) if output.patch_bbox is not None else "None"
            print(
                f"Road condition: {output.road_condition:18s} | "
                f"Ice confidence: {output.ice_confidence:.1%} | "
                f"BBox: {bbox_str:24s} | "
                f"Distance: {dist_str:8s} | "
                f"Status: {output.uncertainty_status}"
            )

            # Visual overlay
            display_img = frame.rgb_frame.copy()
            if output.patch_bbox is not None:
                x1, y1, x2, y2 = output.patch_bbox
                color = (0, 0, 255) if is_hazard else (0, 165, 255)
                cv2.rectangle(display_img, (x1, y1), (x2, y2), color, 2)
                label = f"{output.road_condition} ({output.ice_confidence:.1%}) {dist_str}"
                cv2.putText(
                    display_img, label, (x1, max(y1 - 10, 20)),
                    cv2.FONT_HERSHEY_SIMPLEX, 0.6, color, 2
                )

            # Telemetry banner
            status_text = (
                f"Condition: {output.road_condition} | "
                f"Temp: {output.details['temperature_screening']['mean_surface_temp_c']} C | "
                f"Dist: {dist_str}"
            )
            cv2.putText(
                display_img, status_text, (15, 30),
                cv2.FONT_HERSHEY_SIMPLEX, 0.7, (0, 255, 0) if not is_hazard else (0, 0, 255), 2
            )

            cv2.imshow("Black Ice Detection Pipeline", display_img)
            if cv2.waitKey(1) & 0xFF == ord('q'):
                break

    finally:
        pipeline.sensor_hub.release()
        cv2.destroyAllWindows()
        if gpio_handle is not None:
            try:
                lgpio.gpio_write(gpio_handle, LED_PIN, 0)
                lgpio.gpiochip_close(gpio_handle)
            except Exception:
                pass
        print("\nPipeline shut down cleanly.")


if __name__ == "__main__":
    main()
