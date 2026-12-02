import cv2
import numpy as np


class NanoDet:

    def __init__(
        self,
        modelPath,
        prob_threshold=0.35,
        iou_threshold=0.6,
        backend_id=0,
        target_id=0
    ):
        self.strides = (8, 16, 32)
        self.image_shape = (416, 416)
        self.reg_max = 7

        self.prob_threshold = prob_threshold
        self.iou_threshold = iou_threshold

        self.backend_id = backend_id
        self.target_id = target_id

        self.project = np.arange(
            self.reg_max + 1,
            dtype=np.float32
        )

        self.mean = np.array(
            [103.53, 116.28, 123.675],
            dtype=np.float32
        ).reshape(1, 1, 3)

        self.std = np.array(
            [57.375, 57.12, 58.395],
            dtype=np.float32
        ).reshape(1, 1, 3)

        self.net = cv2.dnn.readNet(modelPath)

        self.net.setPreferableBackend(self.backend_id)
        self.net.setPreferableTarget(self.target_id)

        self.anchors_mlvl = []

        for stride in self.strides:

            feat_h = self.image_shape[0] // stride
            feat_w = self.image_shape[1] // stride

            shift_x = np.arange(feat_w) * stride
            shift_y = np.arange(feat_h) * stride

            xv, yv = np.meshgrid(shift_x, shift_y)

            xv = xv.flatten()
            yv = yv.flatten()

            cx = xv + 0.5 * (stride - 1)
            cy = yv + 0.5 * (stride - 1)

            anchors = np.column_stack((cx, cy))

            self.anchors_mlvl.append(anchors)

    @property
    def name(self):
        return self.__class__.__name__

    def setBackendAndTarget(self, backendId, targetId):

        self.backend_id = backendId
        self.target_id = targetId

        self.net.setPreferableBackend(self.backend_id)
        self.net.setPreferableTarget(self.target_id)

    def pre_process(self, img):

        img = img.astype(np.float32)

        img = (img - self.mean) / self.std

        blob = cv2.dnn.blobFromImage(img)

        return blob

    def infer(self, srcimg):

        if srcimg.shape[:2] != self.image_shape:
            raise ValueError(
                "Input image must be 416x416 pixels"
            )

        blob = self.pre_process(srcimg)

        self.net.setInput(blob)

        outs = self.net.forward(
            self.net.getUnconnectedOutLayersNames()
        )

        return self.post_process(outs)

    def post_process(self, preds):

        # This model returns all classification outputs first,
        # followed by all bounding-box outputs.

        cls_scores = preds[:3]
        bbox_preds = preds[3:6]

        bboxes_mlvl = []
        scores_mlvl = []

        for stride, cls_score, bbox_pred, anchors in zip(
            self.strides,
            cls_scores,
            bbox_preds,
            self.anchors_mlvl
        ):

            if cls_score.ndim == 3:
                cls_score = cls_score.squeeze(axis=0)

            if bbox_pred.ndim == 3:
                bbox_pred = bbox_pred.squeeze(axis=0)

            # Check output dimensions before decoding.
            if cls_score.shape[0] != anchors.shape[0]:
                raise ValueError(
                    "Classification output and anchor dimensions do not match"
                )

            if bbox_pred.shape[0] != anchors.shape[0]:
                raise ValueError(
                    "Bounding-box output and anchor dimensions do not match"
                )

            x_exp = np.exp(
                bbox_pred.reshape(-1, self.reg_max + 1)
            )

            x_sum = np.sum(
                x_exp,
                axis=1,
                keepdims=True
            )

            bbox_pred = x_exp / x_sum

            bbox_pred = np.dot(
                bbox_pred,
                self.project
            ).reshape(-1, 4)

            bbox_pred *= stride

            # Keep the best 1000 predictions per level.
            nms_pre = 1000

            if cls_score.shape[0] > nms_pre:

                max_scores = cls_score.max(axis=1)

                topk_inds = max_scores.argsort()[::-1][:nms_pre]

                anchors = anchors[topk_inds]
                bbox_pred = bbox_pred[topk_inds]
                cls_score = cls_score[topk_inds]

            x1 = anchors[:, 0] - bbox_pred[:, 0]
            y1 = anchors[:, 1] - bbox_pred[:, 1]

            x2 = anchors[:, 0] + bbox_pred[:, 2]
            y2 = anchors[:, 1] + bbox_pred[:, 3]

            x1 = np.clip(x1, 0, self.image_shape[1])
            y1 = np.clip(y1, 0, self.image_shape[0])

            x2 = np.clip(x2, 0, self.image_shape[1])
            y2 = np.clip(y2, 0, self.image_shape[0])

            boxes = np.column_stack([
                x1, y1, x2, y2
            ])

            bboxes_mlvl.append(boxes)
            scores_mlvl.append(cls_score)

        bboxes = np.concatenate(
            bboxes_mlvl,
            axis=0
        )

        scores = np.concatenate(
            scores_mlvl,
            axis=0
        )

        boxes_wh = bboxes.copy()

        boxes_wh[:, 2:4] -= boxes_wh[:, 0:2]

        class_ids = np.argmax(scores, axis=1)

        confidences = np.max(scores, axis=1)

        indices = cv2.dnn.NMSBoxes(
            boxes_wh.tolist(),
            confidences.tolist(),
            self.prob_threshold,
            self.iou_threshold
        )

        if len(indices) == 0:
            return np.empty((0, 6), dtype=np.float32)

        indices = np.array(indices).flatten()

        return np.column_stack([
            bboxes[indices],
            confidences[indices],
            class_ids[indices]
        ]).astype(np.float32)