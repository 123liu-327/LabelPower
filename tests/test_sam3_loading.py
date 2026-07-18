import os
import sys
import tempfile
import unittest
from unittest.mock import patch

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import torch
import numpy as np

from labelpaw.models import sam_client


class _FakeModel:
    def __init__(self):
        self.eval_called = False
        self.to_device = None

    def eval(self):
        self.eval_called = True
        return self

    def to(self, device):
        self.to_device = device
        return self


class Sam3LoadingTests(unittest.TestCase):
    def test_opencv_edt_fallback_matches_expected_distances(self):
        mask = torch.tensor(
            [[[False, False, False], [False, True, True], [False, True, True]]]
        )
        result = sam_client._edt_opencv_fallback(mask)
        expected = np.array([[[0.0, 0.0, 0.0], [0.0, 1.0, 1.0], [0.0, 1.0, 2.0]]])
        np.testing.assert_allclose(result.numpy(), expected, rtol=1e-5, atol=1e-5)

    def test_windows_fallback_supplies_sam3_edt_module(self):
        module_name = "sam3.model.edt"
        previous = sys.modules.get(module_name)
        try:
            with patch.object(sam_client.sys, "platform", "win32"):
                self.assertTrue(sam_client._install_sam3_windows_edt_fallback())
            self.assertIs(sys.modules[module_name].edt_triton, sam_client._edt_opencv_fallback)
        finally:
            if previous is None:
                sys.modules.pop(module_name, None)
            else:
                sys.modules[module_name] = previous

    def test_builder_kwargs_disable_huggingface_download(self):
        def builder(checkpoint_path=None, device="cuda", load_from_HF=True, eval_mode=False):
            return None

        kwargs = sam_client._sam3_builder_kwargs(builder, "official.pt", "cuda")
        self.assertEqual(kwargs["checkpoint_path"], "official.pt")
        self.assertEqual(kwargs["device"], "cuda")
        self.assertFalse(kwargs["load_from_HF"])
        self.assertTrue(kwargs["eval_mode"])

    def test_worker_loads_local_official_checkpoint(self):
        calls = {}
        model = _FakeModel()

        def builder(checkpoint_path=None, device="cuda", load_from_HF=True):
            calls.update(
                checkpoint_path=checkpoint_path,
                device=device,
                load_from_HF=load_from_HF,
            )
            return model

        class Processor:
            def __init__(self, loaded_model):
                self.model = loaded_model

        with tempfile.NamedTemporaryFile(suffix=".pt") as checkpoint:
            worker = sam_client.Sam3ModelLoadWorker(checkpoint.name)
            results = []
            worker.loaded.connect(lambda *args: results.append(args))
            with (
                patch.object(torch.cuda, "is_available", return_value=True),
                patch.object(torch.cuda, "empty_cache"),
                patch.object(sam_client, "_load_sam3_components", return_value=(builder, Processor)),
            ):
                worker.run()

        self.assertEqual(len(results), 1)
        self.assertTrue(results[0][2])
        self.assertIs(results[0][0], model)
        self.assertTrue(model.eval_called)
        self.assertEqual(calls["checkpoint_path"], checkpoint.name)
        self.assertEqual(calls["device"], "cuda")
        self.assertFalse(calls["load_from_HF"])

    def test_out_of_memory_error_is_actionable(self):
        message = sam_client._format_sam3_load_error(
            torch.cuda.OutOfMemoryError("CUDA out of memory")
        )
        self.assertIn("显存不足", message)
        self.assertIn("6GB", message)


if __name__ == "__main__":
    unittest.main()
