# Task 6b: Models from different deep learning frameworks

Every model sits behind the `ObjectDetector` port and returns the same domain `Prediction`.
Supporting a new framework means writing **one adapter**; the use cases, endpoints and databases
do not change.

| | Status |
|---|---|
| PyTorch detector | **Implemented** |
| ONNX detector | Proposed |
| Serving strategy per framework | Proposed |
| Several models per framework | Proposed |

## 1. Implemented: PyTorch detector

- **Model:** SSDLite320 MobileNetV3 (torchvision, COCO). Same SSD + MobileNet family and similar
  accuracy as the TensorFlow model, so the comparison isolates the framework.
- **Adapter:** `TorchObjectDetector`, running in-process (loaded once at startup).
- **Use it:** `ENV=prod DETECTOR=torch` (default `tfs` keeps TensorFlow Serving). Weights download
  steps are in the README.
- **Tests:** fake-model tests (always run) and a real-model test (runs once the weights are downloaded).

## 2. What the adapter has to translate

| | TensorFlow (TF Serving) | PyTorch (torchvision) |
|---|---|---|
| Runs | Separate server, over HTTP | Inside the app |
| Input | Pixels 0-255, H x W x 3 | Float tensor 0-1, C x H x W |
| Resizing | Inside the model (300 x 300) | Inside the model (320 x 320) |
| Boxes | `[ymin, xmin, ymax, xmax]`, normalised | `[xmin, ymin, xmax, ymax]`, pixels |
| Class names | Label map file | Model metadata |
| Max detections | 100 | 300 |

## 3. Proposed: ONNX detector

ONNX is a common export format for PyTorch, TensorFlow and others, so one adapter covers many frameworks.

- `ONNXObjectDetector`, running `.onnx` files in-process with ONNX Runtime (`DETECTOR=onnx`).
- Verified candidate: SSD-MobileNet v1 from the ONNX Model Zoo (29 MB, about 0.03 s per image on CPU).
  It found person 0.99 in `boy.jpg`, cat 0.99 in `cat.jpg` and cup 0.98 in `food.jpg`.
- Its outputs match the TensorFlow format, so it reuses the TensorFlow conversion and label map.

## 4. Proposed: serving

| Framework | Development | Production |
|---|---|---|
| TensorFlow | TF Serving | Triton |
| PyTorch | In-process | Triton (TorchScript or `torch.export` model) |
| ONNX | In-process | Triton |

- **Triton in production:** one server for all frameworks, GPU support, dynamic batching and
  versioning. The app needs a single `TritonObjectDetector` adapter.
- **Not TorchServe:** its docs state it is in limited maintenance, with no bug fixes or security patches.
- **In-process vs server:** in-process is simplest, but every API worker loads every model and the
  model scales with the API. A server loads models once and scales them separately.

## 5. Proposed: several models per framework

1. **Model registry** (`models.yaml`): one entry per model, so adding a model is configuration, not code.

   ```yaml
   default_model: ssd_mobilenet_v2_tf
   models:
     ssd_mobilenet_v2_tf:
       serving: tfs
       version: 1
       output_format: tf_object_detection   # [ymin, xmin, ymax, xmax], normalised
     ssdlite_torch:
       serving: in_process
       weights: torchvision:SSDLite320_MobileNet_V3_Large_Weights.COCO_V1
       output_format: torchvision           # [xmin, ymin, xmax, ymax], pixels
   ```

2. **Model per request:** an optional `model` field on both endpoints, defaulting to `default_model`.
   Responses include the model and version used.
3. **Factory with a cache:** builds each adapter from its registry entry and loads each model once.
4. **One converter per model family** (chosen by `output_format`), plus a label map per model.
5. **Triton model repository** for production: many models and versions side by side
   (`model_repository/<model>/<version>/model.onnx`, `model.pt` or `model.savedmodel`).
6. **Versioning:** pinned versions, with `stable` and `canary` labels for safe rollout and rollback.
7. **Memory:** keep in-process models few; move the rest to Triton.

## 6. Testing

- **Fake-model tests:** box conversion and JSON-safe numbers; always run.
- **Real-model tests:** a known object is detected; skipped when the model is missing.
- **Contract tests:** every detector returns valid predictions for the same image.
- **Visual check:** debug images in `tmp/debug/` show boxes on the right objects.

## 7. Next steps

1. ONNX detector.
2. Model registry.
3. Triton adapter and model repository for production.

**References:**
[TorchServe maintenance notice](https://docs.pytorch.org/serve/README.html) ·
[ONNX Model Zoo SSD-MobileNet v1](https://huggingface.co/onnxmodelzoo/ssd_mobilenet_v1_12) ·
[torchvision detection models](https://docs.pytorch.org/vision/stable/models.html#object-detection)
