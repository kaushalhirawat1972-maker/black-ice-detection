"""
Unit and Integration Tests for Black Ice Multi-Sensor Pipeline.
Verifies Module 1, Module 2, Vision Model, Module 5, and Final Output.
"""

import os
import sys
import tempfile
from pathlib import Path

# Ensure writable cache dirs and root path in sys.path
os.environ["YOLO_CONFIG_DIR"] = tempfile.gettempdir()
os.environ["MPLCONFIGDIR"] = tempfile.gettempdir()
sys.path.insert(0, str(Path(__file__).parent.parent))

import unittest
import numpy as np

from src.inference.detector import BlackIceDetector
from src.sensors.mlx90640 import MLX90640Simulator
from src.sensors.lidar2d import Lidar2DSimulator, LidarScan2D
from src.sensors.acquisition import SensorAcquisitionHub
from src.screening.temperature import TemperatureScreener
from src.lidar.association import LidarAssociator
from src.pipeline.black_ice_pipeline import BlackIcePipeline, PipelineOutput


class TestBlackIcePipeline(unittest.TestCase):

    @classmethod
    def setUpClass(cls):
        cls.test_image_path = Path("data/processed/images/test/OD/image_001_png.rf.381fc2618490a9441010c7a2a03c8bdc.jpg")
        cls.model_path = Path("models/checkpoints/black_ice/weights/best.pt")

    def test_vision_model_input_image_output_black_ice(self):
        """Test that model takes an image and outputs if it is black ice or not."""
        detector = BlackIceDetector(model_path=self.model_path, conf_threshold=0.3)
        result = detector.predict_image(self.test_image_path)

        self.assertIn("is_black_ice", result)
        self.assertIn("label", result)
        self.assertIn("ice_confidence", result)
        self.assertIn("patch_bbox", result)

        self.assertTrue(result["is_black_ice"])
        self.assertEqual(result["label"], "BLACK_ICE")
        self.assertGreater(result["ice_confidence"], 0.5)
        self.assertIsNotNone(result["patch_bbox"])
        self.assertEqual(len(result["patch_bbox"]), 4)

    def test_module_1_sensor_acquisition(self):
        """Test Module 1: Sensor acquisition for RGB, MLX90640, and 2D LiDAR."""
        hub = SensorAcquisitionHub(force_simulator=True)
        frame = hub.create_frame_from_image(self.test_image_path)

        self.assertIsNotNone(frame.rgb_frame)
        self.assertEqual(frame.thermal_matrix.shape, (24, 32))
        self.assertIsInstance(frame.lidar_scan, LidarScan2D)
        self.assertGreater(len(frame.lidar_scan.angles_deg), 0)
        self.assertTrue(frame.sensor_health["camera"])
        self.assertTrue(frame.sensor_health["thermal_mlx90640"])
        self.assertTrue(frame.sensor_health["lidar_2d"])

    def test_module_2_temperature_screening_freezing_hazard(self):
        """Test Module 2: Screening road surface temperatures in freezing hazard range."""
        screener = TemperatureScreener(
            min_risk_temp_c=-10.0,
            max_risk_temp_c=3.0,
            critical_min_c=-3.0,
            critical_max_c=1.0
        )
        # Cold road surface at -2.0°C
        cold_thermal = np.full((24, 32), -2.0, dtype=np.float32)
        res = screener.screen_temperature(cold_thermal)

        self.assertTrue(res.is_icing_risk)
        self.assertIn(res.screening_status, ["CRITICAL_FREEZING", "NEAR_FREEZING", "SUB_ZERO_COLD"])
        self.assertGreaterEqual(res.thermal_risk_score, 0.8)

    def test_module_2_temperature_screening_above_freezing(self):
        """Test Module 2: Road surface safely above freezing (+15°C)."""
        screener = TemperatureScreener()
        warm_thermal = np.full((24, 32), 15.0, dtype=np.float32)
        res = screener.screen_temperature(warm_thermal)

        self.assertFalse(res.is_icing_risk)
        self.assertEqual(res.screening_status, "ABOVE_FREEZING_SAFE")
        self.assertEqual(res.thermal_risk_score, 0.0)

    def test_module_5_lidar_association_valid_distance(self):
        """Test Module 5: Associating visual patch with valid LiDAR rays and estimating distance."""
        associator = LidarAssociator(camera_fov_h_deg=65.0)
        patch_bbox = (250, 600, 390, 800)
        image_shape = (1080, 1080)
        az_center = associator.calculate_azimuth_from_pixel((250 + 390) / 2.0, 1080)

        # Simulator generating target at 12.5 meters matching patch azimuth
        lidar_sim = Lidar2DSimulator()
        lidar_scan = lidar_sim.read_scan(
            target_azimuth_deg=az_center,
            target_distance_m=12.5,
            azimuth_span_deg=10.0,
            specular_absorption=False
        )

        res = associator.associate(patch_bbox, image_shape, lidar_scan)

        self.assertIsNotNone(res.estimated_distance_m)
        self.assertAlmostEqual(res.estimated_distance_m, 12.5, delta=0.5)
        self.assertTrue(res.geometry_permitted)
        self.assertFalse(res.specular_drop_detected)
        self.assertEqual(res.association_status, "VALID_DISTANCE")

    def test_module_5_lidar_specular_absorption(self):
        """Test Module 5: Detecting LiDAR specular absorption on smooth black ice."""
        associator = LidarAssociator(camera_fov_h_deg=65.0)
        patch_bbox = (250, 600, 390, 800)
        image_shape = (1080, 1080)
        az_center = associator.calculate_azimuth_from_pixel((250 + 390) / 2.0, 1080)

        # Simulator generating specular dropout (zero returns) in patch sector
        lidar_sim = Lidar2DSimulator()
        lidar_scan = lidar_sim.read_scan(
            target_azimuth_deg=az_center,
            target_distance_m=12.5,
            azimuth_span_deg=10.0,
            specular_absorption=True
        )

        res = associator.associate(patch_bbox, image_shape, lidar_scan)
        self.assertTrue(res.specular_drop_detected)
        self.assertEqual(res.association_status, "SPECULAR_ABSORPTION_DETECTED")

    def test_end_to_end_final_output_structure(self):
        """Verify the 5 required fields of the Final Output."""
        pipeline = BlackIcePipeline(force_simulator=True)
        out = pipeline.process_image(
            image=self.test_image_path,
            road_surface_temp_c=-2.5,
            lidar_distance_m=14.0
        )

        self.assertIsInstance(out, PipelineOutput)
        # Check the 5 required output attributes
        self.assertIn(out.road_condition, ["BLACK_ICE_HAZARD", "WET_ROAD_NO_ICE", "POTENTIAL_RISK", "CLEAR"])
        self.assertIsInstance(out.ice_confidence, float)
        self.assertTrue(0.0 <= out.ice_confidence <= 1.0)
        self.assertIsNotNone(out.patch_bbox)
        self.assertEqual(len(out.patch_bbox), 4)
        self.assertIsNotNone(out.estimated_distance)
        self.assertAlmostEqual(out.estimated_distance, 14.0, delta=1.0)
        self.assertIsInstance(out.uncertainty_status, str)
        self.assertEqual(out.road_condition, "BLACK_ICE_HAZARD")

    def test_temperature_screening_prevents_false_positive_on_wet_road(self):
        """If model sees ice-like patch but road temp is warm (+18°C), classify as wet road."""
        pipeline = BlackIcePipeline(force_simulator=True)
        out = pipeline.process_image(
            image=self.test_image_path,
            road_surface_temp_c=18.0,
            lidar_distance_m=10.0
        )

        self.assertEqual(out.road_condition, "WET_ROAD_NO_ICE")
        self.assertEqual(out.uncertainty_status, "TEMP_SAFE_WET_SURFACE")


if __name__ == "__main__":
    unittest.main()
