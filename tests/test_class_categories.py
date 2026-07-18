import json
import os
import tempfile
import unittest
from unittest import mock

from labelpaw.data.class_categories import (
    CategoryMigrationError,
    build_category_migration,
    commit_category_migration,
    decode_class_groups,
    encode_class_groups,
)


class ClassCategoryMigrationTests(unittest.TestCase):
    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        self.directory = self.temp_dir.name
        self.class_file = os.path.join(self.directory, "classes.txt")
        self.color_file = os.path.join(self.directory, "class_colors.json")

    def tearDown(self):
        self.temp_dir.cleanup()

    def _image(self, name="sample.jpg"):
        path = os.path.join(self.directory, name)
        with open(path, "wb") as handle:
            handle.write(b"image")
        return path

    def _write(self, path, content, mode="w"):
        kwargs = {} if "b" in mode else {"encoding": "utf-8"}
        with open(path, mode, **kwargs) as handle:
            handle.write(content)

    def test_yolo_delete_unused_middle_class_remaps_later_ids(self):
        image_path = self._image()
        label_path = os.path.splitext(image_path)[0] + ".txt"
        self._write(label_path, "0 0.5 0.5 0.2 0.2\n2 0.5 0.5 0.2 0.2\n")
        self._write(self.class_file, "cat\nunused\ndog")

        plan = build_category_migration(
            self.directory, "yolo", ["cat", "unused", "dog"], ["cat", "dog"]
        )
        commit_category_migration(
            plan,
            self.class_file,
            self.color_file,
            {"cat": "#111111", "dog": "#222222"},
        )

        with open(label_path, "r", encoding="utf-8") as handle:
            self.assertEqual(handle.read(), "0 0.5 0.5 0.2 0.2\n1 0.5 0.5 0.2 0.2\n")
        with open(self.class_file, "r", encoding="utf-8") as handle:
            self.assertEqual(handle.read(), "cat\ndog")

    def test_overwrite_reorders_yolo_ids_and_exactly_replaces_classes(self):
        image_path = self._image()
        label_path = os.path.splitext(image_path)[0] + ".txt"
        self._write(label_path, "0 0.5 0.5 0.2 0.2\n1 0.5 0.5 0.2 0.2\n")
        self._write(self.class_file, "cat\ndog\nunused")

        plan = build_category_migration(
            self.directory, "yolo", ["cat", "dog", "unused"], ["dog", "cat"]
        )
        commit_category_migration(
            plan,
            self.class_file,
            self.color_file,
            {"dog": "#222222", "cat": "#111111"},
        )

        with open(label_path, "r", encoding="utf-8") as handle:
            self.assertEqual(handle.read().splitlines(), [
                "1 0.5 0.5 0.2 0.2",
                "0 0.5 0.5 0.2 0.2",
            ])
        with open(self.class_file, "r", encoding="utf-8") as handle:
            self.assertEqual(handle.read(), "dog\ncat")

    def test_used_class_cannot_be_removed(self):
        image_path = self._image()
        self._write(os.path.splitext(image_path)[0] + ".txt", "1 0.5 0.5 0.2 0.2\n")

        with self.assertRaises(CategoryMigrationError) as raised:
            build_category_migration(self.directory, "yolo", ["cat", "dog"], ["cat"])

        self.assertEqual(raised.exception.missing_counts, {"dog": 1})

    def test_json_used_class_cannot_be_removed(self):
        image_path = self._image()
        annotation = {
            "shapes": [{
                "label": "dog",
                "shape_type": "rectangle",
                "points": [[1, 2], [10, 12]],
            }]
        }
        self._write(os.path.splitext(image_path)[0] + ".json", json.dumps(annotation))

        with self.assertRaises(CategoryMigrationError) as raised:
            build_category_migration(self.directory, "json", ["cat", "dog"], ["cat"])

        self.assertEqual(raised.exception.missing_counts, {"dog": 1})

    def test_xml_used_class_cannot_be_removed(self):
        image_path = self._image()
        annotation = """<annotation><object><name>dog</name><bndbox>
        <xmin>1</xmin><ymin>2</ymin><xmax>20</xmax><ymax>30</ymax>
        </bndbox></object></annotation>"""
        self._write(os.path.splitext(image_path)[0] + ".xml", annotation)

        with self.assertRaises(CategoryMigrationError) as raised:
            build_category_migration(self.directory, "xml", ["cat", "dog"], ["cat"])

        self.assertEqual(raised.exception.missing_counts, {"dog": 1})

    def test_legacy_group_data_migrates_to_versioned_name_and_color_schema(self):
        legacy = json.dumps({"animals": ["cat", "dog", "cat", ""]})
        decoded = decode_class_groups(legacy)
        self.assertEqual(decoded["animals"]["classes"], ["cat", "dog"])
        self.assertEqual(decoded["animals"]["colors"], {})

        decoded["animals"]["colors"] = {"cat": "#112233", "dog": "#445566"}
        encoded = encode_class_groups(decoded)
        self.assertEqual(decode_class_groups(encoded), decoded)

    def test_versioned_group_data_preserves_blank_groups(self):
        groups = {"blank": {"classes": [], "colors": {}}}
        self.assertEqual(decode_class_groups(encode_class_groups(groups)), groups)

    def test_invalid_annotation_preserves_project_files(self):
        image_path = self._image()
        label_path = os.path.splitext(image_path)[0] + ".txt"
        self._write(label_path, "bad annotation\n")
        self._write(self.class_file, "cat\ndog")

        with self.assertRaises(CategoryMigrationError):
            build_category_migration(self.directory, "yolo", ["cat", "dog"], ["dog", "cat"])

        with open(label_path, "r", encoding="utf-8") as handle:
            self.assertEqual(handle.read(), "bad annotation\n")
        with open(self.class_file, "r", encoding="utf-8") as handle:
            self.assertEqual(handle.read(), "cat\ndog")

    def test_commit_failure_rolls_back_replaced_files(self):
        image_path = self._image()
        label_path = os.path.splitext(image_path)[0] + ".txt"
        original_label = "1 0.5 0.5 0.2 0.2\n"
        self._write(label_path, original_label)
        self._write(self.class_file, "cat\ndog")
        self._write(self.color_file, "{}")
        plan = build_category_migration(
            self.directory, "yolo", ["cat", "dog"], ["dog", "cat"]
        )

        real_replace = os.replace
        calls = 0

        def fail_second_replace(source, target):
            nonlocal calls
            calls += 1
            if calls == 2:
                raise OSError("simulated failure")
            return real_replace(source, target)

        with mock.patch("labelpaw.data.class_categories.os.replace", side_effect=fail_second_replace):
            with self.assertRaises(CategoryMigrationError):
                commit_category_migration(
                    plan,
                    self.class_file,
                    self.color_file,
                    {"dog": "#222222", "cat": "#111111"},
                )

        with open(label_path, "r", encoding="utf-8") as handle:
            self.assertEqual(handle.read(), original_label)
        with open(self.class_file, "r", encoding="utf-8") as handle:
            self.assertEqual(handle.read(), "cat\ndog")
        with open(self.color_file, "r", encoding="utf-8") as handle:
            self.assertEqual(handle.read(), "{}")


if __name__ == "__main__":
    unittest.main()
