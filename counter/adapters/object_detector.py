import json
from typing import List, BinaryIO

import numpy as np
import requests
import torch
from PIL import Image
from torchvision.models.detection import ssdlite320_mobilenet_v3_large, SSDLite320_MobileNet_V3_Large_Weights

from counter.domain.models import Prediction, Box
from counter.domain.ports import ObjectDetector


class FakeObjectDetector(ObjectDetector):
    """Always detects one cat. Used in dev mode and tests, so no model server is needed."""

    def predict(self, image: BinaryIO) -> List[Prediction]:
        return [Prediction(class_name='cat',
                           score=0.999190748,
                           box=Box(xmin=0.367288858, ymin=0.278333426,
                                   xmax=0.735821366, ymax=0.6988855)
                           ),
                ]


class TFSObjectDetector(ObjectDetector):
    """Detects objects by calling a model served by TensorFlow Serving's REST API."""

    def __init__(self, host, port, model):
        self.url = f"http://{host}:{port}/v1/models/{model}:predict"
        self.classes_dict = self.__build_classes_dict()  # model class ID -> class name

    def predict(self, image: BinaryIO) -> List[Prediction]:
        np_image = self.__to_np_array(image)
        predict_request = '{"instances" : %s}' % np.expand_dims(np_image, 0).tolist()        
        print(f"Sending request to TFS...{self.url}")
        response = requests.post(self.url, data=predict_request)
        predictions = response.json()['predictions'][0]
        return self.__raw_predictions_to_domain(predictions)

    @staticmethod
    def __build_classes_dict():
        with open('counter/adapters/mscoco_label_map.json') as json_file:
            labels = json.load(json_file)
            return {label['id']: label['display_name'] for label in labels}

    @staticmethod
    def __to_np_array(image: BinaryIO):
        # Image -> (height, width, 3) uint8 array, the input format the model expects.
        image_ = Image.open(image)
        (im_width, im_height) = image_.size
        return np.array(image_.getdata()).reshape((im_height, im_width, 3)).astype(np.uint8)

    def __raw_predictions_to_domain(self, raw_predictions: dict) -> List[Prediction]:
        print("Parsing raw predictions...")
        num_detections = int(raw_predictions.get('num_detections'))
        predictions = []
        for i in range(0, num_detections):
            detection_box = raw_predictions['detection_boxes'][i]
            # TF Serving returns [ymin, xmin, ymax, xmax]; reorder into our Box.
            box = Box(xmin=detection_box[1], ymin=detection_box[0], xmax=detection_box[3], ymax=detection_box[2])
            detection_score = raw_predictions['detection_scores'][i]
            detection_class = raw_predictions['detection_classes'][i]
            class_name = self.classes_dict[detection_class]
            predictions.append(Prediction(class_name=class_name, score=detection_score, box=box))
        print(predictions)
        return predictions


class TorchObjectDetector(ObjectDetector):
    """Detects objects by running a PyTorch (torchvision) model in-process.

    Uses SSDLite320 MobileNetV3, pretrained on COCO. 
    If weight not downloaded yet, torchvision downloads the weights
    on first use (about 14 MB) and caches them, by default in ~/.cache/torch.
    """

    WEIGHTS = SSDLite320_MobileNet_V3_Large_Weights.COCO_V1

    def __init__(self):
        # Loaded once at startup and reused for every request.
        self.model = ssdlite320_mobilenet_v3_large(weights=self.WEIGHTS)
        self.model.eval()  # inference mode: turns off training-only behaviour
        self.preprocess = self.WEIGHTS.transforms()  # PIL image -> float tensor scaled to 0-1
        self.class_names = self.WEIGHTS.meta['categories']  # model class ID -> class name

    def predict(self, image: BinaryIO) -> List[Prediction]:
        pil_image = Image.open(image).convert('RGB')
        image_width, image_height = pil_image.size
        with torch.inference_mode():  # no gradient tracking: faster and uses less memory
            output = self.model([self.preprocess(pil_image)])[0]  # one image in, one result out
        return [self.__to_prediction(box, score, label, image_width, image_height)
                for box, score, label in zip(output['boxes'], output['scores'], output['labels'])]

    def __to_prediction(self, box, score, label, image_width, image_height) -> Prediction:
        # torchvision returns [xmin, ymin, xmax, ymax] in pixels; our Box is normalised to 0-1.
        xmin, ymin, xmax, ymax = box.tolist()
        return Prediction(class_name=self.class_names[int(label)],
                          score=float(score),
                          box=Box(xmin=xmin / image_width, ymin=ymin / image_height,
                                  xmax=xmax / image_width, ymax=ymax / image_height))
