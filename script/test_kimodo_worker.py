import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from importlib.util import find_spec
from math import sqrt


WORKER = Path(__file__).resolve().parents[1] / "Tools" / "Kimodo" / "worker.py"
sys.path.insert(0, str(WORKER.parent))


def reference_rig():
    parents = (None, 0, 1, 1, 3, 1, 5, 0, 7, 0, 9)
    names = ("Root", "Spine", "Head", "ArmL", "ForeArmL", "ArmR", "ForeArmR", "LegL", "LowerLegL", "LegR", "LowerLegR")
    return {"nodes": [{
        "id": str(index), "name": name, "parentID": str(parent) if parent is not None else None,
        "restTranslation": {"x": 0, "y": 2 if parent is None else 0, "z": 0},
        "restRotation": {"x": 0, "y": 0, "z": 0, "w": 1},
        "restScale": {"x": 1, "y": 1, "z": 1},
    } for index, (name, parent) in enumerate(zip(names, parents, strict=True))]}


class KimodoWorkerTests(unittest.TestCase):
    def test_retargets_motion_to_portable_track_data(self):
        self.assertIsNotNone(find_spec("retarget"), "The plugin must own the SOMA adapter")
        from retarget import make_clip, rig_transforms

        source_joints = ("Hips", "Chest", "Head", "LeftArm", "LeftForeArm", "RightArm", "RightForeArm", "LeftLeg",
                         "LeftShin", "RightLeg", "RightShin")
        rotations = [[0, 0, 0, 1] for _ in source_joints]
        rotations[5] = [sqrt(0.5), 0, 0, sqrt(0.5)]
        clip = make_clip(rig_transforms(reference_rig()), {
            "framesPerSecond": 30, "jointNames": source_joints, "referenceHeight": 1,
            "rootPositions": [[1, 1, 0], [1, 1, 1]], "globalRotations": [rotations, rotations],
        })
        self.assertEqual(len(clip["tracks"]), 12)
        self.assertEqual(clip["duration"], 2 / 30)
        self.assertEqual(clip["tracks"][0]["keys"][1]["value"], [0, 2, 2])
        self.assertAlmostEqual(clip["tracks"][6]["keys"][0]["value"][0], sqrt(0.5))
        self.assertAlmostEqual(clip["tracks"][7]["keys"][0]["value"][0], -sqrt(0.5))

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
            return result.returncode, [json.loads(event) for event in events], (working_path / "clip.json").exists()

    def test_invalid_duration_cannot_start_inference(self):
        status, events, has_result = self.run_request({
            "protocolVersion": 3, "jobID": "e4525d34-7710-412a-8218-c06f39123307",
            "parameters": {"prompt": "Wave with the right hand", "duration": "11"}, "binding": reference_rig(),
        })
        self.assertNotEqual(status, 0)
        self.assertEqual([event["status"] for event in events], ["invalidRequest"])
        self.assertFalse(has_result)

    def test_incompatible_target_is_reported_before_loading_the_model(self):
        binding = reference_rig()
        binding["nodes"].pop()
        status, events, has_result = self.run_request({
            "protocolVersion": 3, "jobID": "e4525d34-7710-412a-8218-c06f39123307",
            "parameters": {"prompt": "Wave with the right hand", "duration": "4,5"}, "binding": binding,
        })
        self.assertNotEqual(status, 0)
        self.assertEqual([event["status"] for event in events], ["unsupportedRig"])
        self.assertFalse(has_result)


if __name__ == "__main__":
    unittest.main()
