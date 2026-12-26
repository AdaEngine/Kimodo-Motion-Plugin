"""Run one Studio generation request using the installed Kimodo environment."""

import contextlib
import json
import math
import os
from pathlib import Path
import sys
from uuid import UUID

from retarget import make_clip, rig_transforms


PROTOCOL_VERSION = 3
MODEL_REFERENCE = "nvidia/Kimodo-SOMA-RP-v1.2@0e3c89024d896064b6851201373f7834784a386b"
FRAMES_PER_SECOND = 30
MAXIMUM_REQUEST_BYTES = 8 * 1024 * 1024


def emit(status, job_id=None):
    print(json.dumps({"protocolVersion": PROTOCOL_VERSION, "jobID": job_id, "status": status}), flush=True)


def read_request(path):
    with path.open("rb") as request_file:
        data = request_file.read(MAXIMUM_REQUEST_BYTES + 1)
    if len(data) > MAXIMUM_REQUEST_BYTES:
        raise ValueError("Request is too large")
    request = json.loads(data)
    if not isinstance(request, dict) or type(request.get("protocolVersion")) is not int:
        raise ValueError("Invalid request")
    if request["protocolVersion"] != PROTOCOL_VERSION:
        raise ValueError("Unsupported protocol")
    job_id = request.get("jobID")
    parameters = request.get("parameters")
    if not isinstance(parameters, dict):
        raise ValueError("Invalid parameters")
    prompt = parameters.get("prompt")
    duration = parameters.get("duration")
    binding = request.get("binding")
    if not isinstance(job_id, str) or str(UUID(job_id)) != job_id:
        raise ValueError("Invalid job ID")
    if not isinstance(prompt, str) or not prompt.strip() or "\0" in prompt or len(prompt.encode("utf-8")) > 4096:
        raise ValueError("Invalid description")
    if isinstance(duration, str) and len(duration) <= 16:
        duration = float(duration.replace(",", "."))
    if type(duration) not in (int, float) or not 1 <= duration <= 10 or not math.isfinite(duration):
        raise ValueError("Invalid duration")
    if not isinstance(binding, dict) or not isinstance(binding.get("nodes"), list) or not 1 <= len(binding["nodes"]) <= 16384:
        raise ValueError("Invalid clip binding")
    return job_id, prompt.strip(), duration, binding


def generate(prompt, duration, output):
    from huggingface_hub import constants, snapshot_download
    from kimodo.scripts.generate import main as kimodo_generate

    repository, revision = MODEL_REFERENCE.split("@")
    model = repository.split("/")[-1]
    models = Path(constants.HF_HOME) / "ada-studio-kimodo" / revision
    snapshot_download(repo_id=repository, revision=revision, local_dir=models / model)
    os.environ["CHECKPOINT_DIR"] = str(models)
    # The CLI's positional text splits on periods. Metadata keeps one prompt at the requested duration.
    (output.parent / "meta.json").write_text(json.dumps({"text": prompt, "duration": duration}), encoding="utf-8")
    arguments = sys.argv
    sys.argv = ["kimodo_gen", "--model", model, "--input_folder", str(output.parent), "--output", str(output)]
    try:
        kimodo_generate()
    finally:
        sys.argv = arguments


def motion_result(job_id, path):
    import numpy as np
    import torch
    from kimodo.geometry import matrix_to_quaternion
    from kimodo.skeleton import build_skeleton

    with np.load(path, allow_pickle=False) as archive:
        rotations = archive["global_rot_mats"]
        if rotations.ndim != 4 or rotations.shape[2:] != (3, 3) or rotations.shape[1] not in (30, 77):
            raise ValueError("Invalid SOMA rotations")
        skeleton = build_skeleton(rotations.shape[1])
        # Earlier official SOMA clips store the pelvis position in the posed joint array.
        roots = archive["root_positions"] if "root_positions" in archive else archive["posed_joints"][:, skeleton.root_idx, :]
    if not 1 <= rotations.shape[0] <= 300 or roots.shape != (rotations.shape[0], 3):
        raise ValueError("Invalid frame count")
    joints = list(skeleton.bone_order_names)
    neutral = skeleton.neutral_joints
    ankle = (neutral[joints.index("LeftFoot"), 1] + neutral[joints.index("RightFoot"), 1]) / 2
    height = float(neutral[skeleton.root_idx, 1] - ankle)
    quaternions = matrix_to_quaternion(torch.from_numpy(rotations))[..., [1, 2, 3, 0]]
    return {
        "protocolVersion": PROTOCOL_VERSION, "jobID": job_id, "framesPerSecond": FRAMES_PER_SECOND,
        "jointNames": joints, "referenceHeight": height, "rootPositions": roots.tolist(),
        "globalRotations": quaternions.tolist(),
    }


def run(path):
    try:
        job_id, prompt, duration, binding = read_request(path)
    except (OSError, ValueError):
        try:
            job_id = str(UUID(path.parent.name))
        except ValueError:
            job_id = None
        emit("invalidRequest", job_id)
        return 2
    try:
        rig = rig_transforms(binding)
    except (KeyError, TypeError, ValueError, OverflowError):
        emit("unsupportedRig", job_id)
        return 2

    os.environ.setdefault("TEXT_ENCODER_DEVICE", "cpu")
    os.environ["TEXT_ENCODER_MODE"] = "local"
    try:
        from huggingface_hub import get_token
        from huggingface_hub.errors import GatedRepoError, HfHubHTTPError
    except ImportError:
        emit("runtimeMissing", job_id)
        return 3
    if not get_token():
        emit("modelAccessRequired", job_id)
        return 4
    try:
        import torch
    except (ImportError, OSError):
        emit("runtimeMissing", job_id)
        return 3
    if not torch.cuda.is_available():
        emit("cudaUnavailable", job_id)
        return 3
    print(f"Motion inference CUDA device: {torch.cuda.get_device_name(0)}", file=sys.stderr, flush=True)

    output = path.parent / "kimodo"
    staged = path.parent / "clip.json.tmp"
    emit("generating", job_id)
    try:
        with contextlib.redirect_stdout(sys.stderr):
            generate(prompt, duration, output)
            motion = motion_result(job_id, output.with_suffix(".npz"))
            result = {"protocolVersion": PROTOCOL_VERSION, "jobID": job_id, "clip": make_clip(rig, motion)}
        with staged.open("x", encoding="utf-8") as motion_file:
            json.dump(result, motion_file, allow_nan=False, separators=(",", ":"))
        staged.replace(path.parent / "clip.json")
    except (Exception, SystemExit) as error:
        failure = error
        seen = set()
        while failure is not None and id(failure) not in seen:
            if isinstance(failure, GatedRepoError) or (
                isinstance(failure, HfHubHTTPError) and getattr(failure.response, "status_code", None) in (401, 403)
            ):
                emit("modelAccessRequired", job_id)
                return 4
            seen.add(id(failure))
            failure = failure.__cause__ or failure.__context__
        emit("generationFailed", job_id)
        print(type(error).__name__, file=sys.stderr)
        return 5
    emit("completed", job_id)
    return 0


if __name__ == "__main__":
    if len(sys.argv) != 2:
        emit("invalidRequest")
        sys.exit(2)
    sys.exit(run(Path(sys.argv[1]).resolve()))
