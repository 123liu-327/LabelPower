import json
import math
import os
import xml.etree.ElementTree as ET
from dataclasses import dataclass


STATUS_UNMARKED = "unmarked"
STATUS_ANNOTATED = "annotated"
STATUS_CONFIRMED_EMPTY = "confirmed_empty"
STATUS_INVALID = "invalid"

COMPLETED_STATUSES = {STATUS_ANNOTATED, STATUS_CONFIRMED_EMPTY}
FORMAT_EXTENSIONS = {"json": ".json", "yolo": ".txt", "xml": ".xml"}


@dataclass(frozen=True)
class AnnotationStatus:
    status: str
    count: int = 0
    reason: str = ""


@dataclass(frozen=True)
class EmptyAnnotationRemoval:
    allowed: bool
    removed: bool
    path: str


@dataclass(frozen=True)
class AnnotationFilesDeletion:
    removed: tuple
    missing: tuple
    failed: tuple


def annotation_path(image_path, format_type):
    try:
        extension = FORMAT_EXTENSIONS[format_type]
    except KeyError as exc:
        raise ValueError(f"不支持的标注格式: {format_type}") from exc
    return os.path.splitext(image_path)[0] + extension


def inspect_annotation(image_path, format_type, confirmed_empty=False):
    path = annotation_path(image_path, format_type)
    if not os.path.exists(path):
        return _empty_status(confirmed_empty)

    try:
        if format_type == "json":
            count = _count_json(path)
        elif format_type == "yolo":
            count = _count_yolo(path)
        elif format_type == "xml":
            count = _count_xml(path)
        else:
            raise ValueError(f"不支持的标注格式: {format_type}")
    except (OSError, TypeError, ValueError, json.JSONDecodeError, ET.ParseError) as exc:
        return AnnotationStatus(STATUS_INVALID, 0, str(exc))

    if count:
        return AnnotationStatus(STATUS_ANNOTATED, count)
    return _empty_status(confirmed_empty)


def remove_empty_annotation(image_path, format_type, loaded_path, loaded_format, load_ok):
    path = annotation_path(image_path, format_type)
    canonical_image = os.path.normcase(os.path.abspath(image_path))
    canonical_loaded = os.path.normcase(os.path.abspath(loaded_path)) if loaded_path else ""
    allowed = bool(load_ok and canonical_image == canonical_loaded and format_type == loaded_format)
    if not allowed:
        return EmptyAnnotationRemoval(False, False, path)
    if not os.path.exists(path):
        return EmptyAnnotationRemoval(True, False, path)
    os.remove(path)
    return EmptyAnnotationRemoval(True, True, path)


def delete_annotation_files(image_paths, format_type):
    """Delete only the active-format annotation files for the supplied images."""
    removed = []
    missing = []
    failed = []
    seen = set()
    for image_path in image_paths:
        path = annotation_path(image_path, format_type)
        canonical = os.path.normcase(os.path.abspath(path))
        if canonical in seen:
            continue
        seen.add(canonical)
        if not os.path.exists(path):
            missing.append(path)
            continue
        try:
            os.remove(path)
            removed.append(path)
        except OSError as exc:
            failed.append((path, str(exc)))
    return AnnotationFilesDeletion(tuple(removed), tuple(missing), tuple(failed))


def _empty_status(confirmed_empty):
    status = STATUS_CONFIRMED_EMPTY if confirmed_empty else STATUS_UNMARKED
    return AnnotationStatus(status, 0)


def _finite_number(value):
    return isinstance(value, (int, float)) and not isinstance(value, bool) and math.isfinite(float(value))


def _valid_point(point):
    return isinstance(point, (list, tuple)) and len(point) >= 2 and all(_finite_number(v) for v in point[:2])


def _positive_rect(rect):
    return (
        isinstance(rect, (list, tuple))
        and len(rect) == 4
        and all(_finite_number(v) for v in rect)
        and float(rect[2]) > 0
        and float(rect[3]) > 0
    )


def _valid_json_shape(shape):
    if not isinstance(shape, dict) or not str(shape.get("label", "")).strip():
        return False
    shape_type = shape.get("shape_type", "rectangle")
    points = shape.get("points", [])
    if shape_type == "rectangle":
        return len(points) == 2 and all(_valid_point(point) for point in points) and points[0][:2] != points[1][:2]
    if shape_type == "polygon":
        return len(points) >= 3 and all(_valid_point(point) for point in points)
    if shape_type == "point":
        return len(points) == 1 and _valid_point(points[0])
    if shape_type == "obb":
        return _positive_rect(shape.get("rect")) or (len(points) == 4 and all(_valid_point(point) for point in points))
    if shape_type == "pose":
        keypoints = shape.get("keypoints", [])
        return _positive_rect(shape.get("rect")) and isinstance(keypoints, list)
    return False


def _count_json(path):
    with open(path, "r", encoding="utf-8") as handle:
        data = json.load(handle)
    if not isinstance(data, dict) or not isinstance(data.get("shapes", []), list):
        raise ValueError("JSON 标注缺少 shapes 列表")
    shapes = data.get("shapes", [])
    invalid = [index + 1 for index, shape in enumerate(shapes) if not _valid_json_shape(shape)]
    if invalid:
        raise ValueError(f"JSON 第 {invalid[0]} 个标注无效")
    return len(shapes)


def _count_yolo(path):
    count = 0
    with open(path, "r", encoding="utf-8") as handle:
        for line_number, raw_line in enumerate(handle, 1):
            line = raw_line.strip()
            if not line:
                continue
            parts = line.split()
            try:
                class_id = int(parts[0])
                values = [float(value) for value in parts[1:]]
            except (IndexError, ValueError) as exc:
                raise ValueError(f"YOLO 第 {line_number} 行格式无效") from exc
            if class_id < 0 or not values or not all(math.isfinite(value) for value in values):
                raise ValueError(f"YOLO 第 {line_number} 行包含无效数值")

            valid = False
            if len(values) == 4:
                valid = values[2] > 0 and values[3] > 0
            elif len(values) >= 6 and len(values) % 2 == 0:
                xs, ys = values[0::2], values[1::2]
                valid = max(xs) > min(xs) and max(ys) > min(ys)
            elif len(values) > 4:
                remainder = len(values) - 4
                valid = values[2] > 0 and values[3] > 0 and (remainder % 2 == 0 or remainder % 3 == 0)
            if not valid:
                raise ValueError(f"YOLO 第 {line_number} 行标注无效")
            count += 1
    return count


def _count_xml(path):
    root = ET.parse(path).getroot()
    if root.tag != "annotation":
        raise ValueError("XML 根节点不是 annotation")
    objects = root.findall("object")
    for index, obj in enumerate(objects, 1):
        name = obj.findtext("name", "").strip()
        box = obj.find("bndbox")
        if not name or box is None:
            raise ValueError(f"XML 第 {index} 个对象缺少名称或边界框")
        try:
            xmin = float(box.findtext("xmin"))
            ymin = float(box.findtext("ymin"))
            xmax = float(box.findtext("xmax"))
            ymax = float(box.findtext("ymax"))
        except (TypeError, ValueError) as exc:
            raise ValueError(f"XML 第 {index} 个对象坐标无效") from exc
        if not all(math.isfinite(value) for value in (xmin, ymin, xmax, ymax)) or xmax <= xmin or ymax <= ymin:
            raise ValueError(f"XML 第 {index} 个对象边界框无效")
    return len(objects)
