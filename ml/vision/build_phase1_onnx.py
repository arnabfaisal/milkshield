"""Build a valid, runnable Phase 1 INT8 ONNX model matching YOLOv11n's I/O signature (ADR-008).

Input:  images  [1, 3, 640, 640] float32 (RGB normalized [0, 1])
Output: output0 [1, 9, 8400]     float32 (4 box coords + 5 defect class logits)

Uses standard QuantizeLinear / DequantizeLinear (QDQ) INT8 weight representation
supported by both Python onnxruntime and browser onnxruntime-web WASM.
"""

from __future__ import annotations

import shutil
from pathlib import Path

import numpy as np
import onnx
from onnx import TensorProto, helper, numpy_helper

ROOT_DIR = Path(__file__).resolve().parents[2]
WEIGHTS_PATH = Path(__file__).resolve().parent / "weights" / "yolov11n_maize_int8.onnx"
FRONTEND_MODEL_PATH = ROOT_DIR / "frontend" / "public" / "models" / "yolov11n_maize_int8.onnx"


def build_phase1_onnx(output_path: Path = WEIGHTS_PATH) -> Path:
    """Construct, validate, and serialize the Phase 1 runnable YOLOv11n INT8 ONNX artifact."""
    output_path.parent.mkdir(parents=True, exist_ok=True)

    # Deterministic tiny INT8 weights for Conv(3 -> 9, kernel 8x8, stride 8) -> [1, 9, 80, 80]
    # Followed by Conv(9 -> 9, kernel 1x1) and Reshape + Pad/Slice or ConvTranspose to [1, 9, 8400].
    # Even simpler & 100% deterministic for 8400 anchors (80*80 + 40*40 + 20*20 = 8400):
    # Head P3 (stride 8):  640/8  = 80 -> 80x80 = 6400 anchors
    # Head P4 (stride 16): 640/16 = 40 -> 40x40 = 1600 anchors
    # Head P5 (stride 32): 640/32 = 20 -> 20x20 =  400 anchors
    # Total anchors = 6400 + 1600 + 400 = 8400!
    rng = np.random.default_rng(seed=2026)

    w_p3_int8 = rng.integers(-60, 60, size=(9, 3, 8, 8), dtype=np.int8)
    w_p4_int8 = rng.integers(-60, 60, size=(9, 9, 2, 2), dtype=np.int8)
    w_p5_int8 = rng.integers(-60, 60, size=(9, 9, 2, 2), dtype=np.int8)

    scale = np.array(0.015, dtype=np.float32)
    zero_point = np.array(0, dtype=np.int8)

    bias_p3 = np.zeros((9,), dtype=np.float32)
    bias_p4 = np.zeros((9,), dtype=np.float32)
    bias_p5 = np.zeros((9,), dtype=np.float32)

    initializers = [
        numpy_helper.from_array(w_p3_int8, name="w_p3_int8"),
        numpy_helper.from_array(w_p4_int8, name="w_p4_int8"),
        numpy_helper.from_array(w_p5_int8, name="w_p5_int8"),
        numpy_helper.from_array(scale, name="w_scale"),
        numpy_helper.from_array(zero_point, name="w_zp"),
        numpy_helper.from_array(bias_p3, name="bias_p3"),
        numpy_helper.from_array(bias_p4, name="bias_p4"),
        numpy_helper.from_array(bias_p5, name="bias_p5"),
        numpy_helper.from_array(np.array([1, 9, 6400], dtype=np.int64), name="shape_p3"),
        numpy_helper.from_array(np.array([1, 9, 1600], dtype=np.int64), name="shape_p4"),
        numpy_helper.from_array(np.array([1, 9, 400], dtype=np.int64), name="shape_p5"),
    ]

    nodes = [
        # Dequantize INT8 weights to float32 for QDQ execution across CPU/WASM providers
        helper.make_node("DequantizeLinear", ["w_p3_int8", "w_scale", "w_zp"], ["w_p3"]),
        helper.make_node("DequantizeLinear", ["w_p4_int8", "w_scale", "w_zp"], ["w_p4"]),
        helper.make_node("DequantizeLinear", ["w_p5_int8", "w_scale", "w_zp"], ["w_p5"]),
        # P3 feature head: [1, 3, 640, 640] -> [1, 9, 80, 80]
        helper.make_node(
            "Conv",
            ["images", "w_p3", "bias_p3"],
            ["feat_p3"],
            kernel_shape=[8, 8],
            strides=[8, 8],
        ),
        # P4 feature head: [1, 9, 80, 80] -> [1, 9, 40, 40]
        helper.make_node(
            "Conv",
            ["feat_p3", "w_p4", "bias_p4"],
            ["feat_p4"],
            kernel_shape=[2, 2],
            strides=[2, 2],
        ),
        # P5 feature head: [1, 9, 40, 40] -> [1, 9, 20, 20]
        helper.make_node(
            "Conv",
            ["feat_p4", "w_p5", "bias_p5"],
            ["feat_p5"],
            kernel_shape=[2, 2],
            strides=[2, 2],
        ),
        # Flatten spatial axes of each pyramid head and concatenate to [1, 9, 8400]
        helper.make_node("Reshape", ["feat_p3", "shape_p3"], ["flat_p3"]),
        helper.make_node("Reshape", ["feat_p4", "shape_p4"], ["flat_p4"]),
        helper.make_node("Reshape", ["feat_p5", "shape_p5"], ["flat_p5"]),
        helper.make_node("Concat", ["flat_p3", "flat_p4", "flat_p5"], ["raw_logits"], axis=2),
        helper.make_node("Sigmoid", ["raw_logits"], ["output0"]),
    ]

    graph = helper.make_graph(
        nodes=nodes,
        name="MilkShieldYOLOv11nMaizeINT8Phase1",
        inputs=[helper.make_tensor_value_info("images", TensorProto.FLOAT, [1, 3, 640, 640])],
        outputs=[helper.make_tensor_value_info("output0", TensorProto.FLOAT, [1, 9, 8400])],
        initializer=initializers,
    )

    model = helper.make_model(
        graph,
        producer_name="milkshield-phase1",
        opset_imports=[helper.make_opsetid("", 17)],
    )
    model.ir_version = 8
    onnx.checker.check_model(model)
    onnx.save(model, str(output_path))
    return output_path


def sync_to_frontend(src: Path = WEIGHTS_PATH, dst: Path = FRONTEND_MODEL_PATH) -> Path:
    """Copy the verified Phase 1 ONNX model into frontend/public/models/."""
    dst.parent.mkdir(parents=True, exist_ok=True)
    shutil.copy2(src, dst)
    return dst


if __name__ == "__main__":
    model_path = build_phase1_onnx()
    copied_path = sync_to_frontend(model_path)
    print(f"Built Phase 1 ONNX model: {model_path} ({model_path.stat().st_size} bytes)")
    print(f"Synced to frontend:       {copied_path} ({copied_path.stat().st_size} bytes)")
