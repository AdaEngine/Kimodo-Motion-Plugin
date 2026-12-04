"""Transfer Kimodo's SOMA motion to the target rig and write standard Studio clip tracks."""

from math import isfinite, sqrt
from uuid import uuid4


JOINTS = (
    ("Hips", "Root", None), ("Chest", "Spine", 0), ("Head", "Head", 1),
    ("LeftArm", "ArmL", 1), ("LeftForeArm", "ForeArmL", 3), ("RightArm", "ArmR", 1),
    ("RightForeArm", "ForeArmR", 5), ("LeftLeg", "LegL", 0), ("LeftShin", "LowerLegL", 7),
    ("RightLeg", "LegR", 0), ("RightShin", "LowerLegR", 9),
)
IDENTITY = ((1, 0, 0, 0), (0, 1, 0, 0), (0, 0, 1, 0), (0, 0, 0, 1))


class UnsupportedRig(ValueError):
    pass


def components(values, names="xyz"):
    return tuple(values[name] for name in names)


def dot(left, right):
    return sum(a * b for a, b in zip(left, right, strict=True))


def normalize(rotation):
    length = sqrt(dot(rotation, rotation))
    return tuple(value / length for value in rotation)


def multiply(left, right):
    x, y, z, w = left
    a, b, c, d = right
    return normalize((w*a + x*d + y*c - z*b, w*b - x*c + y*d + z*a,
                      w*c + x*b - y*a + z*d, w*d - x*a - y*b - z*c))


def conjugate(rotation):
    x, y, z, w = rotation
    return -x, -y, -z, w


def local_matrix(node):
    if not all(name in node for name in ("restTranslation", "restRotation", "restScale")):
        return tuple(components(node["restMatrix"][axis], "xyzw") for axis in "xyzw")
    x, y, z, w = normalize(components(node["restRotation"], "xyzw"))
    sx, sy, sz = components(node["restScale"])
    return (
        ((1 - 2*(y*y + z*z))*sx, 2*(x*y + z*w)*sx, 2*(x*z - y*w)*sx, 0),
        (2*(x*y - z*w)*sy, (1 - 2*(x*x + z*z))*sy, 2*(y*z + x*w)*sy, 0),
        (2*(x*z + y*w)*sz, 2*(y*z - x*w)*sz, (1 - 2*(x*x + y*y))*sz, 0),
        (*components(node["restTranslation"]), 1),
    )


def basis(matrix):
    columns = tuple(column[:3] for column in matrix[:3])
    lengths = tuple(sqrt(dot(column, column)) for column in columns)
    scale = lengths[0]
    if not isfinite(scale) or scale < 1e-8:
        raise UnsupportedRig("Singular rig transform")
    x, y, z = (tuple(value / scale for value in column) for column in columns)
    determinant = (x[0]*(y[1]*z[2] - y[2]*z[1]) + x[1]*(y[2]*z[0] - y[0]*z[2]) + x[2]*(y[0]*z[1] - y[1]*z[0]))
    if (not all(isfinite(value) for column in matrix for value in column)
            or any(abs(column[3]) >= 0.0001 for column in matrix[:3]) or abs(matrix[3][3] - 1) >= 0.0001
            or any(abs(length / scale - 1) >= 0.0001 for length in lengths)
            or any(abs(dot(a, b)) >= 0.0001 for a, b in ((x, y), (x, z), (y, z))) or determinant <= 0.9999):
        raise UnsupportedRig("Unsupported rig transform")
    return x, y, z


def orientation(matrix):
    x, y, z = basis(matrix)
    trace = x[0] + y[1] + z[2]
    if trace > 0:
        value = sqrt(1 + trace) * 2
        return normalize(((y[2] - z[1]) / value, (z[0] - x[2]) / value, (x[1] - y[0]) / value, value / 4))
    pivot = max(range(3), key=lambda index: (x, y, z)[index][index])
    side, up = (pivot + 1) % 3, (pivot + 2) % 3
    columns = (x, y, z)
    value = sqrt(1 + columns[pivot][pivot] - columns[side][side] - columns[up][up]) * 2
    result = [0.0, 0.0, 0.0, (columns[side][up] - columns[up][side]) / value]
    result[pivot] = value / 4
    result[side] = (columns[pivot][side] + columns[side][pivot]) / value
    result[up] = (columns[pivot][up] + columns[up][pivot]) / value
    return normalize(result)


def rig_transforms(binding):
    nodes = binding["nodes"]
    ordered = []
    for _, name, parent_index in JOINTS:
        matches = [node for node in nodes if node.get("name") == name]
        if (len(matches) != 1 or matches[0].get("restTranslation") is None
                or parent_index is not None and matches[0].get("parentID") != ordered[parent_index]["id"]):
            raise UnsupportedRig(name)
        ordered.append(matches[0])

    ids = {node["id"]: node for node in nodes}
    world = {None: IDENTITY}
    for node in ordered:
        pending = []
        visited = set()
        current = node["id"]
        while current not in world:
            if current in visited or current not in ids:
                raise UnsupportedRig("Invalid rig hierarchy")
            pending.append(current)
            visited.add(current)
            current = ids[current].get("parentID")
        for node_id in reversed(pending):
            entry = ids[node_id]
            rows = tuple(zip(*world[entry.get("parentID")], strict=True))
            world[node_id] = tuple(tuple(dot(row, column) for row in rows) for column in local_matrix(entry))
    hips = ordered[0]
    parent = world[hips.get("parentID")]
    height = world[hips["id"]][3][1] - parent[3][1]
    if not isfinite(height) or height <= 0.01:
        raise UnsupportedRig("Root")
    return ordered, parent, height, [orientation(world[node["id"]]) for node in ordered]


def track(node, channel, values):
    return {"id": str(uuid4()), "nodeID": node["id"], "channel": channel, "interpolation": "linear",
            "keys": [{"id": str(uuid4()), "time": index / 30, "value": list(value)} for index, value in enumerate(values)]}


def make_clip(rig, motion):
    nodes, parent, height, rest_rotations = rig
    root_positions = motion["rootPositions"]
    rotations = motion["globalRotations"]
    names = motion["jointNames"]
    reference_height = motion["referenceHeight"]
    if (motion["framesPerSecond"] != 30 or not 1 <= len(rotations) == len(root_positions) <= 300
            or not isfinite(reference_height) or reference_height <= 0.01 or not 1 <= len(names) <= 77
            or len(set(names)) != len(names) or any(len(frame) != len(names) for frame in rotations)
            or any(len(row) != 3 or not all(map(isfinite, row)) for row in root_positions)):
        raise ValueError("Invalid SOMA motion")
    source = [names.index(name) for name, _, _ in JOINTS]
    inverse_basis = [tuple(value / dot(column[:3], column[:3]) for value in column[:3]) for column in parent[:3]]
    parent_orientation = orientation(parent)
    translation = components(nodes[0]["restTranslation"])
    positions = []
    for row in root_positions:
        delta = [(value - initial) * height / reference_height for value, initial in zip(row, root_positions[0], strict=True)]
        positions.append(tuple(value + dot(axis, delta) for value, axis in zip(translation, inverse_basis, strict=True)))
    tracks = [track(nodes[0], "translation", positions)]
    world_frames = []
    for frame in rotations:
        selected = [frame[index] for index in source]
        if any(len(rotation) != 4 or not abs(dot(rotation, rotation) - 1) < 0.01 for rotation in selected):
            raise ValueError("Invalid SOMA quaternion")
        world_frames.append([multiply(generated, rest) for generated, rest in zip(selected, rest_rotations, strict=True)])
    for index, (_, _, parent_index) in enumerate(JOINTS):
        values = [multiply(conjugate(parent_orientation if parent_index is None else frame[parent_index]), frame[index])
                  for frame in world_frames]
        tracks.append(track(nodes[index], "rotation", values))
    return {"id": str(uuid4()), "name": "Motion", "duration": len(rotations) / 30, "repeats": True, "tracks": tracks}
