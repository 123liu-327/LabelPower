import json
import os
import re
import tempfile
import xml.etree.ElementTree as ET
from collections import Counter
from dataclasses import dataclass

from labelpaw.data.annotation_status import (
    STATUS_INVALID,
    annotation_path,
    inspect_annotation,
)


IMAGE_EXTENSIONS = (".png", ".jpg", ".jpeg", ".bmp")


class CategoryMigrationError(ValueError):
    def __init__(self, message, *, path="", missing_counts=None):
        super().__init__(message)
        self.path = path
        self.missing_counts = dict(missing_counts or {})


@dataclass(frozen=True)
class FileUpdate:
    path: str
    content: bytes


@dataclass(frozen=True)
class CategoryMigrationPlan:
    directory: str
    format_type: str
    old_classes: tuple
    new_classes: tuple
    usage_counts: dict
    annotation_updates: tuple


def decode_class_groups(raw):
    try:
        payload = json.loads(raw) if isinstance(raw, str) else raw
    except (TypeError, ValueError, json.JSONDecodeError):
        payload = {}
    if not isinstance(payload, dict):
        return {}
    groups = payload.get("groups", {}) if payload.get("version") == 2 else payload
    if not isinstance(groups, dict):
        return {}

    decoded = {}
    for raw_name, value in groups.items():
        name = str(raw_name).strip()
        if not name:
            continue
        if isinstance(value, list):
            classes, colors = value, {}
        elif isinstance(value, dict):
            classes = value.get("classes", [])
            colors = value.get("colors", {})
        else:
            continue
        if not isinstance(classes, list):
            continue
        clean_classes = []
        for raw_class in classes:
            class_name = str(raw_class).strip()
            if class_name and class_name not in clean_classes:
                clean_classes.append(class_name)
        colors = colors if isinstance(colors, dict) else {}
        decoded[name] = {
            "classes": clean_classes,
            "colors": {
                class_name: str(colors[class_name])
                for class_name in clean_classes
                if class_name in colors
            },
        }
    return decoded


def encode_class_groups(groups):
    return json.dumps({"version": 2, "groups": groups}, ensure_ascii=False)


def _clean_classes(classes):
    result = []
    for value in classes:
        name = str(value).strip()
        if not name:
            raise CategoryMigrationError("类别名称不能为空")
        if name in result:
            raise CategoryMigrationError(f"类别“{name}”重复")
        result.append(name)
    return result


def _project_images(directory):
    try:
        names = os.listdir(directory)
    except OSError as exc:
        raise CategoryMigrationError(f"无法读取项目目录：{exc}", path=directory) from exc
    return [
        os.path.join(directory, name)
        for name in sorted(names)
        if name.lower().endswith(IMAGE_EXTENSIONS)
    ]


def _invalid_annotation_error(path, reason):
    detail = reason or "格式无效"
    return CategoryMigrationError(
        f"标注文件损坏，已取消类别修改：{os.path.basename(path)}（{detail}）",
        path=path,
    )


def _read_json_labels(path):
    try:
        with open(path, "r", encoding="utf-8") as handle:
            data = json.load(handle)
    except (OSError, TypeError, ValueError, json.JSONDecodeError) as exc:
        raise _invalid_annotation_error(path, str(exc)) from exc
    return [str(shape.get("label", "")).strip() for shape in data.get("shapes", [])]


def _read_xml_labels(path):
    try:
        root = ET.parse(path).getroot()
    except (OSError, ET.ParseError) as exc:
        raise _invalid_annotation_error(path, str(exc)) from exc
    return [obj.findtext("name", "").strip() for obj in root.findall("object")]


_YOLO_LINE = re.compile(r"^(\s*)(\S+)(.*?)(\r?\n)?$")


def _migrate_yolo(path, old_classes, new_index):
    try:
        with open(path, "r", encoding="utf-8", newline="") as handle:
            raw_lines = handle.readlines()
    except OSError as exc:
        raise _invalid_annotation_error(path, str(exc)) from exc

    usage = Counter()
    migrated = []
    for line_number, raw_line in enumerate(raw_lines, 1):
        if not raw_line.strip():
            migrated.append(raw_line)
            continue
        match = _YOLO_LINE.match(raw_line)
        if match is None:
            raise _invalid_annotation_error(path, f"第 {line_number} 行格式无效")
        try:
            class_id = int(match.group(2))
        except ValueError as exc:
            raise _invalid_annotation_error(path, f"第 {line_number} 行类别 ID 无效") from exc
        if class_id < 0 or class_id >= len(old_classes):
            raise _invalid_annotation_error(path, f"第 {line_number} 行类别 ID {class_id} 越界")

        class_name = old_classes[class_id]
        usage[class_name] += 1
        target_id = new_index.get(class_name)
        if target_id is None:
            migrated.append(raw_line)
        else:
            migrated.append(f"{match.group(1)}{target_id}{match.group(3)}{match.group(4) or ''}")

    content = "".join(migrated).encode("utf-8")
    with open(path, "rb") as handle:
        original = handle.read()
    return usage, content if content != original else None


def build_category_migration(directory, format_type, old_classes, new_classes):
    old_classes = _clean_classes(old_classes)
    new_classes = _clean_classes(new_classes)
    if format_type not in {"json", "yolo", "xml"}:
        raise CategoryMigrationError(f"不支持的标注格式：{format_type}")

    usage = Counter()
    updates = []
    new_index = {name: index for index, name in enumerate(new_classes)}

    for image_path in _project_images(directory):
        path = annotation_path(image_path, format_type)
        if not os.path.exists(path):
            continue
        status = inspect_annotation(image_path, format_type)
        if status.status == STATUS_INVALID:
            raise _invalid_annotation_error(path, status.reason)

        if format_type == "yolo":
            file_usage, content = _migrate_yolo(path, old_classes, new_index)
            usage.update(file_usage)
            if content is not None:
                updates.append(FileUpdate(path, content))
        else:
            labels = _read_json_labels(path) if format_type == "json" else _read_xml_labels(path)
            usage.update(label for label in labels if label)

    missing = {name: count for name, count in usage.items() if name not in new_index}
    if missing:
        summary = "、".join(f"{name}（{count} 个）" for name, count in sorted(missing.items()))
        raise CategoryMigrationError(
            f"以下类别仍被标注使用，不能删除或覆盖：{summary}",
            missing_counts=missing,
        )

    return CategoryMigrationPlan(
        directory=os.path.abspath(directory),
        format_type=format_type,
        old_classes=tuple(old_classes),
        new_classes=tuple(new_classes),
        usage_counts=dict(usage),
        annotation_updates=tuple(updates),
    )


def _stage_file(path, content):
    directory = os.path.dirname(os.path.abspath(path))
    os.makedirs(directory, exist_ok=True)
    fd, temp_path = tempfile.mkstemp(prefix=".labelpaw-", suffix=".tmp", dir=directory)
    try:
        with os.fdopen(fd, "wb") as handle:
            handle.write(content)
            handle.flush()
            os.fsync(handle.fileno())
    except Exception:
        try:
            os.remove(temp_path)
        except OSError:
            pass
        raise
    return temp_path


def _restore_file(path, original):
    if original is None:
        if os.path.exists(path):
            os.remove(path)
        return
    temp_path = _stage_file(path, original)
    os.replace(temp_path, path)


def commit_category_migration(plan, class_file, color_file, colors):
    class_content = "\n".join(plan.new_classes).encode("utf-8")
    color_content = json.dumps(colors, ensure_ascii=False, indent=2).encode("utf-8")
    targets = list(plan.annotation_updates) + [
        FileUpdate(class_file, class_content),
        FileUpdate(color_file, color_content),
    ]

    originals = {}
    staged = {}
    replaced = []
    try:
        for update in targets:
            originals[update.path] = None
            if os.path.exists(update.path):
                with open(update.path, "rb") as handle:
                    originals[update.path] = handle.read()
            staged[update.path] = _stage_file(update.path, update.content)

        for update in targets:
            os.replace(staged.pop(update.path), update.path)
            replaced.append(update.path)
    except Exception as exc:
        rollback_errors = []
        for path in reversed(replaced):
            try:
                _restore_file(path, originals[path])
            except OSError as rollback_exc:
                rollback_errors.append(f"{os.path.basename(path)}: {rollback_exc}")
        detail = f"；回滚失败：{'；'.join(rollback_errors)}" if rollback_errors else ""
        raise CategoryMigrationError(f"类别文件写入失败，已回滚：{exc}{detail}") from exc
    finally:
        for temp_path in staged.values():
            try:
                os.remove(temp_path)
            except OSError:
                pass
