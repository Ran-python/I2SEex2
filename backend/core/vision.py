"""Local YOLOv8 Classroom Person Detection & Visual Bounding-Box Annotation."""
from __future__ import annotations

import base64
import io
import threading
from dataclasses import dataclass
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont, ImageOps

from core import config

_MODEL_LOCK = threading.Lock()
_YOLO_MODEL = None
PERSON_CLASS_ID = 0  # COCO class 0 == 'person'


@dataclass
class PersonDetectionResult:
    headcount: int
    avg_confidence: float
    detections: list[dict]
    annotated_jpeg_bytes: bytes
    annotated_data_url: str
    summary: str


def _get_yolo_model():
    global _YOLO_MODEL
    if _YOLO_MODEL is not None:
        return _YOLO_MODEL
    with _MODEL_LOCK:
        if _YOLO_MODEL is None:
            from ultralytics import YOLO

            weights_path = config.BASE_DIR / "yolov8n.pt"
            model_ref = str(weights_path) if weights_path.is_file() else "yolov8n.pt"
            _YOLO_MODEL = YOLO(model_ref)
    return _YOLO_MODEL


def _load_label_font(size: int) -> ImageFont.FreeTypeFont | ImageFont.ImageFont:
    candidates = [
        Path(r"C:\Windows\Fonts\arialbd.ttf"),
        Path(r"C:\Windows\Fonts\arial.ttf"),
        Path("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"),
        Path("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"),
    ]
    for p in candidates:
        if p.is_file():
            try:
                return ImageFont.truetype(str(p), size)
            except Exception:
                continue
    return ImageFont.load_default()


def detect_people_in_photo(
    image_bytes: bytes,
    *,
    conf_threshold: float = 0.25,
    iou_threshold: float = 0.45,
) -> PersonDetectionResult:
    """Detect and count people in a classroom photo using YOLOv8 and draw numbered bounding boxes."""
    if not image_bytes:
        raise ValueError("Uploaded image file is empty.")

    try:
        pil_img = Image.open(io.BytesIO(image_bytes))
        pil_img = ImageOps.exif_transpose(pil_img).convert("RGB")
    except Exception as exc:
        raise ValueError(f"Invalid or unsupported image file: {exc}") from exc

    import numpy as np

    # Convert RGB PIL image to BGR numpy array expected by Ultralytics YOLO
    rgb_arr = np.asarray(pil_img)
    bgr_arr = rgb_arr[:, :, ::-1].copy()

    model = _get_yolo_model()
    with _MODEL_LOCK:
        results = model.predict(
            source=bgr_arr,
            classes=[PERSON_CLASS_ID],
            conf=conf_threshold,
            iou=iou_threshold,
            imgsz=1280,
            verbose=False,
        )

    raw_boxes: list[tuple[float, float, float, float, float]] = []
    if results and results[0].boxes is not None and len(results[0].boxes) > 0:
        xyxy_list = results[0].boxes.xyxy.cpu().tolist()
        conf_list = results[0].boxes.conf.cpu().tolist()
        for coords, conf in zip(xyxy_list, conf_list):
            x1, y1, x2, y2 = [float(v) for v in coords]
            raw_boxes.append((x1, y1, x2, y2, float(conf)))

    # Sort detections top-to-bottom (by row band) then left-to-right for natural #1..#N numbering
    img_w, img_h = pil_img.size
    row_band = max(40.0, img_h * 0.12)
    raw_boxes.sort(key=lambda b: (int(((b[1] + b[3]) * 0.5) // row_band), b[0]))

    # Annotate a copy of the image
    annotated = pil_img.copy()
    draw = ImageDraw.Draw(annotated)
    stroke_w = max(2, round(min(img_w, img_h) / 260))
    label_font_size = max(13, round(min(img_w, img_h) / 42))
    banner_font_size = max(16, round(min(img_w, img_h) / 30))
    label_font = _load_label_font(label_font_size)
    banner_font = _load_label_font(banner_font_size)

    detections: list[dict] = []
    for idx, (x1, y1, x2, y2, conf) in enumerate(raw_boxes, start=1):
        ix1, iy1 = max(0, round(x1)), max(0, round(y1))
        ix2, iy2 = min(img_w - 1, round(x2)), min(img_h - 1, round(y2))

        # Bright emerald bounding box
        box_color = (16, 185, 129)
        draw.rectangle([ix1, iy1, ix2, iy2], outline=box_color, width=stroke_w)

        tag_text = f"#{idx} ({round(conf * 100)}%)"
        tb = draw.textbbox((0, 0), tag_text, font=label_font)
        tw = tb[2] - tb[0]
        th = tb[3] - tb[1]
        pad_x, pad_y = 5, 3
        tag_y1 = iy1 - th - pad_y * 2 if iy1 - th - pad_y * 2 >= 0 else iy1
        tag_x2 = min(img_w, ix1 + tw + pad_x * 2)
        tag_y2 = min(img_h, tag_y1 + th + pad_y * 2)

        draw.rectangle([ix1, tag_y1, tag_x2, tag_y2], fill=box_color)
        draw.text((ix1 + pad_x, tag_y1 + pad_y - 1), tag_text, fill=(255, 255, 255), font=label_font)

        detections.append(
            {
                "index": idx,
                "confidence": round(conf, 3),
                "bbox": [ix1, iy1, ix2, iy2],
            }
        )

    headcount = len(detections)
    avg_conf = (sum(d["confidence"] for d in detections) / headcount) if headcount > 0 else 0.0

    # Top-left summary badge on the image itself
    header_text = (
        f"YOLOv8 Count: {headcount} {'Person' if headcount == 1 else 'People'} Detected"
        + (f" (Avg Conf: {round(avg_conf * 100)}%)" if headcount > 0 else "")
    )
    hb = draw.textbbox((0, 0), header_text, font=banner_font)
    hw = hb[2] - hb[0]
    hh = hb[3] - hb[1]
    margin = max(10, round(min(img_w, img_h) * 0.02))
    draw.rectangle(
        [margin, margin, min(img_w - margin, margin + hw + 20), margin + hh + 16],
        fill=(15, 23, 42),
        outline=(16, 185, 129),
        width=max(2, stroke_w),
    )
    draw.text((margin + 10, margin + 7), header_text, fill=(255, 255, 255), font=banner_font)

    # Resize large 4K phone photos down to max 1600px width so storage & UI rendering are fast and crisp
    max_dim = 1600
    if max(annotated.size) > max_dim:
        annotated.thumbnail((max_dim, max_dim), Image.Resampling.LANCZOS)

    out_buf = io.BytesIO()
    annotated.save(out_buf, format="JPEG", quality=85, optimize=True)
    jpeg_bytes = out_buf.getvalue()
    b64_str = base64.b64encode(jpeg_bytes).decode("ascii")

    if headcount > 0:
        summary = (
            f"YOLOv8 detected {headcount} {'person' if headcount == 1 else 'people'} "
            f"(average confidence: {round(avg_conf * 100)}%)."
        )
    else:
        summary = "YOLOv8 detected 0 people in the uploaded photo."

    return PersonDetectionResult(
        headcount=headcount,
        avg_confidence=round(avg_conf, 3),
        detections=detections,
        annotated_jpeg_bytes=jpeg_bytes,
        annotated_data_url=f"data:image/jpeg;base64,{b64_str}",
        summary=summary,
    )
