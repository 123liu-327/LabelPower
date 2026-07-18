import os
import tempfile
import unittest

from labelpaw.data.annotation_status import remove_empty_annotation


class SafeEmptySaveTests(unittest.TestCase):
    def test_parse_failure_preserves_all_formats(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            image_path = os.path.join(temp_dir, "image.jpg")
            paths = [os.path.splitext(image_path)[0] + ext for ext in (".json", ".txt", ".xml")]
            for path in paths:
                with open(path, "w", encoding="utf-8") as handle:
                    handle.write("original")
            result = remove_empty_annotation(image_path, "json", image_path, "json", False)
            self.assertFalse(result.allowed)
            self.assertTrue(all(os.path.exists(path) for path in paths))

    def test_empty_save_removes_only_current_format(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            image_path = os.path.join(temp_dir, "image.jpg")
            paths = [os.path.splitext(image_path)[0] + ext for ext in (".json", ".txt", ".xml")]
            for path in paths:
                with open(path, "w", encoding="utf-8") as handle:
                    handle.write("original")
            result = remove_empty_annotation(image_path, "json", image_path, "json", True)
            self.assertTrue(result.allowed)
            self.assertTrue(result.removed)
            self.assertFalse(os.path.exists(paths[0]))
            self.assertTrue(os.path.exists(paths[1]))
            self.assertTrue(os.path.exists(paths[2]))


if __name__ == "__main__":
    unittest.main()
