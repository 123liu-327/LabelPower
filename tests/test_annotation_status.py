import json
import os
import tempfile
import unittest

from labelpaw.data.annotation_status import (
    STATUS_ANNOTATED,
    STATUS_CONFIRMED_EMPTY,
    STATUS_INVALID,
    STATUS_UNMARKED,
    annotation_path,
    delete_annotation_files,
    inspect_annotation,
)


class AnnotationStatusTests(unittest.TestCase):
    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        self.image_path = os.path.join(self.temp_dir.name, "sample.jpg")

    def tearDown(self):
        self.temp_dir.cleanup()

    def _write(self, extension, content):
        path = os.path.splitext(self.image_path)[0] + extension
        with open(path, "w", encoding="utf-8") as handle:
            handle.write(content)
        return path

    def test_json_valid_empty_and_invalid(self):
        self._write(".json", json.dumps({"shapes": [{
            "label": "cat",
            "shape_type": "rectangle",
            "points": [[1, 2], [10, 12]],
        }]}))
        self.assertEqual(inspect_annotation(self.image_path, "json").status, STATUS_ANNOTATED)
        self.assertEqual(inspect_annotation(self.image_path, "json").count, 1)

        self._write(".json", json.dumps({"shapes": []}))
        self.assertEqual(inspect_annotation(self.image_path, "json").status, STATUS_UNMARKED)
        self.assertEqual(inspect_annotation(self.image_path, "json", True).status, STATUS_CONFIRMED_EMPTY)

        self._write(".json", "{not-json")
        self.assertEqual(inspect_annotation(self.image_path, "json").status, STATUS_INVALID)

    def test_yolo_valid_empty_and_invalid(self):
        self._write(".txt", "0 0.5 0.5 0.2 0.4\n1 0.1 0.1 0.8 0.1 0.8 0.8\n")
        result = inspect_annotation(self.image_path, "yolo")
        self.assertEqual((result.status, result.count), (STATUS_ANNOTATED, 2))

        self._write(".txt", "\n")
        self.assertEqual(inspect_annotation(self.image_path, "yolo").status, STATUS_UNMARKED)

        self._write(".txt", "class 0.5 0.5 0.2 0.2\n")
        self.assertEqual(inspect_annotation(self.image_path, "yolo").status, STATUS_INVALID)

    def test_xml_valid_empty_and_invalid(self):
        valid = """<annotation><object><name>dog</name><bndbox>
        <xmin>1</xmin><ymin>2</ymin><xmax>20</xmax><ymax>30</ymax>
        </bndbox></object></annotation>"""
        self._write(".xml", valid)
        result = inspect_annotation(self.image_path, "xml")
        self.assertEqual((result.status, result.count), (STATUS_ANNOTATED, 1))

        self._write(".xml", "<annotation />")
        self.assertEqual(inspect_annotation(self.image_path, "xml").status, STATUS_UNMARKED)

        self._write(".xml", "<annotation><object>")
        self.assertEqual(inspect_annotation(self.image_path, "xml").status, STATUS_INVALID)

    def test_missing_file_can_be_confirmed_empty(self):
        self.assertEqual(inspect_annotation(self.image_path, "json").status, STATUS_UNMARKED)
        self.assertEqual(inspect_annotation(self.image_path, "json", True).status, STATUS_CONFIRMED_EMPTY)

    def test_55_images_with_41_yolo_labels(self):
        results = []
        for index in range(55):
            image_path = os.path.join(self.temp_dir.name, f"image_{index:02d}.jpg")
            if index < 41:
                with open(annotation_path(image_path, "yolo"), "w", encoding="utf-8") as handle:
                    handle.write("0 0.5 0.5 0.2 0.2\n")
            results.append(inspect_annotation(image_path, "yolo"))
        self.assertEqual(sum(result.status == STATUS_ANNOTATED for result in results), 41)
        self.assertEqual(sum(result.status == STATUS_UNMARKED for result in results), 14)

    def test_delete_annotation_files_removes_only_active_format(self):
        with open(self.image_path, "wb") as handle:
            handle.write(b"image")
        json_path = self._write(".json", json.dumps({"shapes": []}))
        yolo_path = self._write(".txt", "0 0.5 0.5 0.2 0.2\n")
        xml_path = self._write(".xml", "<annotation />")

        result = delete_annotation_files([self.image_path], "yolo")

        self.assertEqual(result.removed, (yolo_path,))
        self.assertEqual(result.failed, ())
        self.assertTrue(os.path.exists(self.image_path))
        self.assertTrue(os.path.exists(json_path))
        self.assertTrue(os.path.exists(xml_path))
        self.assertFalse(os.path.exists(yolo_path))

    def test_delete_annotation_files_deduplicates_and_reports_missing(self):
        result = delete_annotation_files([self.image_path, self.image_path], "json")
        self.assertEqual(result.removed, ())
        self.assertEqual(result.failed, ())
        self.assertEqual(result.missing, (annotation_path(self.image_path, "json"),))


if __name__ == "__main__":
    unittest.main()
