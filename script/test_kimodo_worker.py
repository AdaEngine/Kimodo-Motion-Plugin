import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest


WORKER = Path(__file__).resolve().parents[1] / "Tools" / "Kimodo" / "worker.py"


class KimodoWorkerTests(unittest.TestCase):
    def run_request(self, request):
        with tempfile.TemporaryDirectory() as working_directory:
            working_path = Path(working_directory)
            request_path = working_path / "request.json"
            request_path.write_text(json.dumps(request), encoding="utf-8")
            result = subprocess.run(
                [sys.executable, str(WORKER), str(request_path)],
                cwd=working_path, capture_output=True, text=True, timeout=10,
            )
            events = result.stdout.splitlines()
            self.assertTrue(events, "The worker should return a structured event for every request")
            return result.returncode, [json.loads(event) for event in events], (working_path / "motion.json").exists()

    def test_invalid_duration_cannot_start_inference(self):
        status, events, has_result = self.run_request({
            "protocolVersion": 1, "jobID": "e4525d34-7710-412a-8218-c06f39123307",
            "prompt": "Wave with the right hand", "duration": 11,
        })
        self.assertNotEqual(status, 0)
        self.assertEqual([event["status"] for event in events], ["invalidRequest"])
        self.assertFalse(has_result)


if __name__ == "__main__":
    unittest.main()
