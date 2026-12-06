#!/usr/bin/env python3
"""Turn a motion-capture clip into a Cantinero dance clip (#120): the VRM humanoid's own
bone rotations, so the avatar page plays it on any model with no retargeting of its own.

    python scripts/dance/convert.py SRC.glb --name "Macarena" \\
        --source "CMU mocap, subject 143 trial 35" --license "CMU-Mocap" --credit "..."
    python scripts/dance/convert.py "Hip Hop Dancing.fbx" --name "Hip Hop" --source "Mixamo"

Input: a CMU GLB (below), or a Mixamo FBX downloaded "without skin" (fbx.py reads it; #121).

Input: a glTF/GLB whose skeleton is in a T-pose at rest, facing +Z with its left on +X (the
VRM 1.0 normalized rig's own convention). The CMU database as converted by
codepawl/cmu-mocap-glb (its ``skeleton/`` files) is exactly that: every rest rotation is
zero, the arms lie along +-X. Other rigs (Mixamo, #121) need only their own bone map.

How a bone is moved: each source joint's world rotation change from its rest (``D``) is the
same change for the VRM bone, whose normalized rest is the identity with the same T-pose. A
VRM bone's local rotation is then its parent bone's ``D`` undone, times its own: joints the
VRM has no bone for (CMU's ``upperneck``, ``lhipjoint``) simply fold into the next one.

Also, per clip:
- **Heading.** The slow turning is taken out (a moving average of the hips' heading over
  ``HEADING_WINDOW_S``), so she keeps facing the viewer; a twist of the hips stays. The
  Macarena turns a quarter at the end of each verse.
- **Hips.** Height as a change from the clip's median, in leg lengths (the page scales it by
  the model's); side to side and back and forth only as sway about a moving centre, so she
  dances in place.
- **Tempo.** One beat per move: the moves are counted where the arms come to a stop (a hit),
  and the tempo is the median gap between hits. The whole body's motion repeats only every two
  moves (right arm, then left), so autocorrelating it read the Macarena at 81 when its arms hit
  every 0.37 s (~164); played at 1.13x under a 92 BPM song, she moved in double time (user:
  "still too fast for proper dancing", 2026-11-25). Autocorrelation is the fallback for a clip
  with too few hits; or the tempo is given.
- **Beat.** ``beat_frame``: where in each beat the body moves least, i.e. where a pose lands;
  the page keeps that on the song's beats (#124).
- **Loop.** Whole bars (8 or 16 beats) whose last pose is closest to the first.

Output: ``<out>/<id>.json``, ``{"format": "cantinero-dance/1", ...}``; see ``write``.
Plain numpy, no Blender: tests/test_dance_convert.py.
"""
from __future__ import annotations

import argparse
import json
import re
import struct
import sys
from pathlib import Path

import numpy as np

FORMAT = "cantinero-dance/1"
FPS = 30
HEADING_WINDOW_S = 2.0
SWAY_WINDOW_S = 2.0
LOW, HIGH = 60.0, 200.0          # as the songs' tempos (services/skills/music_tempo.py, #124)
PRIOR_BPM, PRIOR_OCTAVES = 100.0, 1.0

# CMU joint -> VRM humanoid bone. Root first; every other bone's parent is the nearest mapped
# ancestor (VRM_PARENT), which is how unmapped joints fold in.
CMU_MAP = {
    "root": "hips",
    "lowerback": "spine", "upperback": "chest", "thorax": "upperChest",
    "lowerneck": "neck", "head": "head",
    "lclavicle": "leftShoulder", "lhumerus": "leftUpperArm", "lradius": "leftLowerArm", "lwrist": "leftHand",
    "rclavicle": "rightShoulder", "rhumerus": "rightUpperArm", "rradius": "rightLowerArm", "rwrist": "rightHand",
    "lfemur": "leftUpperLeg", "ltibia": "leftLowerLeg", "lfoot": "leftFoot", "ltoes": "leftToes",
    "rfemur": "rightUpperLeg", "rtibia": "rightLowerLeg", "rfoot": "rightFoot", "rtoes": "rightToes",
}
# Mixamo (#121): its bones are "mixamorig:Hips" ..., the prefix varies ("mixamorig1:", none),
# so names are matched without it. Its rest is the same T-pose as CMU's, rotations zero.
MIXAMO_MAP = {
    "Hips": "hips", "Spine": "spine", "Spine1": "chest", "Spine2": "upperChest",
    "Neck": "neck", "Head": "head",
    "LeftShoulder": "leftShoulder", "LeftArm": "leftUpperArm", "LeftForeArm": "leftLowerArm",
    "LeftHand": "leftHand",
    "RightShoulder": "rightShoulder", "RightArm": "rightUpperArm", "RightForeArm": "rightLowerArm",
    "RightHand": "rightHand",
    "LeftUpLeg": "leftUpperLeg", "LeftLeg": "leftLowerLeg", "LeftFoot": "leftFoot", "LeftToeBase": "leftToes",
    "RightUpLeg": "rightUpperLeg", "RightLeg": "rightLowerLeg", "RightFoot": "rightFoot",
    "RightToeBase": "rightToes",
}
SKELETONS = {"CMU": CMU_MAP, "Mixamo": MIXAMO_MAP}
# Without these a clip can't be danced; the rest (toes, shoulders, neck) are kept when there.
REQUIRED = ("hips", "spine", "head", "leftUpperArm", "leftLowerArm", "rightUpperArm", "rightLowerArm",
            "leftUpperLeg", "leftLowerLeg", "leftFoot", "rightUpperLeg", "rightLowerLeg", "rightFoot")

VRM_PARENT = {
    "hips": None, "spine": "hips", "chest": "spine", "upperChest": "chest", "neck": "upperChest",
    "head": "neck",
    "leftShoulder": "upperChest", "leftUpperArm": "leftShoulder", "leftLowerArm": "leftUpperArm",
    "leftHand": "leftLowerArm",
    "rightShoulder": "upperChest", "rightUpperArm": "rightShoulder", "rightLowerArm": "rightUpperArm",
    "rightHand": "rightLowerArm",
    "leftUpperLeg": "hips", "leftLowerLeg": "leftUpperLeg", "leftFoot": "leftLowerLeg", "leftToes": "leftFoot",
    "rightUpperLeg": "hips", "rightLowerLeg": "rightUpperLeg", "rightFoot": "rightLowerLeg",
    "rightToes": "rightFoot",
}


# --- quaternions, [x, y, z, w], any leading shape ----------------------------------------------

def qmul(a, b):
    ax, ay, az, aw = np.moveaxis(a, -1, 0)
    bx, by, bz, bw = np.moveaxis(b, -1, 0)
    return np.stack([aw * bx + ax * bw + ay * bz - az * by,
                     aw * by - ax * bz + ay * bw + az * bx,
                     aw * bz + ax * by - ay * bx + az * bw,
                     aw * bw - ax * bx - ay * by - az * bz], axis=-1)


def qinv(q):
    return q * np.array([-1.0, -1.0, -1.0, 1.0])


def qrot(q, v):
    """Rotate vectors v by q."""
    qv = np.concatenate([v, np.zeros(v.shape[:-1] + (1,))], axis=-1)
    return qmul(qmul(q, qv), qinv(q))[..., :3]


def qyaw(angle):
    a = np.asarray(angle, dtype=float) / 2
    return np.stack([np.zeros_like(a), np.sin(a), np.zeros_like(a), np.cos(a)], axis=-1)


def qangle(a, b):
    """The angle between two rotations (radians)."""
    d = np.abs(np.sum(a * b, axis=-1)).clip(0, 1)
    return 2 * np.arccos(d)


def qcontinuous(q):
    """Flip signs so consecutive keys take the short way (q and -q are one rotation)."""
    q = q.copy()
    for i in range(1, len(q)):
        if np.dot(q[i - 1], q[i]) < 0:
            q[i] = -q[i]
    return q


def nlerp(a, b, t):
    b = np.where((np.sum(a * b, axis=-1) < 0)[..., None], -b, b)
    q = a * (1 - t)[..., None] + b * t[..., None]
    return q / np.linalg.norm(q, axis=-1, keepdims=True)


# --- reading a glTF clip -----------------------------------------------------------------------

_COMP = {5126: np.float32, 5123: np.uint16, 5125: np.uint32, 5121: np.uint8, 5122: np.int16, 5120: np.int8}
_N = {"SCALAR": 1, "VEC2": 2, "VEC3": 3, "VEC4": 4, "MAT4": 16}


def read_glb(path: Path) -> tuple[dict, bytes]:
    b = Path(path).read_bytes()
    if b[:4] != b"glTF":
        raise ValueError("not a GLB file")
    jlen, = struct.unpack("<I", b[12:16])
    gltf = json.loads(b[20:20 + jlen])
    off = 20 + jlen
    binc = b""
    if off + 8 <= len(b):
        blen, = struct.unpack("<I", b[off:off + 4])
        binc = b[off + 8: off + 8 + blen]
    return gltf, binc


def _accessor(gltf: dict, binc: bytes, i: int) -> np.ndarray:
    acc = gltf["accessors"][i]
    view = gltf["bufferViews"][acc["bufferView"]]
    dt, n = _COMP[acc["componentType"]], _N[acc["type"]]
    start = view.get("byteOffset", 0) + acc.get("byteOffset", 0)
    stride = view.get("byteStride") or np.dtype(dt).itemsize * n
    count = acc["count"]
    raw = np.frombuffer(binc, dtype=np.uint8, count=stride * (count - 1) + np.dtype(dt).itemsize * n, offset=start)
    rows = np.lib.stride_tricks.as_strided(raw, shape=(count, np.dtype(dt).itemsize * n), strides=(stride, 1))
    out = rows.copy().view(dt).reshape(count, n).astype(np.float64)
    if acc.get("normalized") and dt is not np.float32:
        out /= np.iinfo(dt).max
    return out if n > 1 else out[:, 0]


def load_clip(path: Path, fps: int = FPS) -> dict:
    """Nodes (name, parent, rest translation and rotation) and, resampled to ``fps``, every
    node's rotation and the root's translation. A ``.fbx`` (Mixamo, #121) is read by fbx.py."""
    if Path(path).suffix.lower() == ".fbx":
        sys.path.insert(0, str(Path(__file__).resolve().parent))
        import fbx
        return fbx.load(path, fps)
    gltf, binc = read_glb(path)
    nodes = gltf["nodes"]
    parent = [-1] * len(nodes)
    for i, n in enumerate(nodes):
        for c in n.get("children", []):
            parent[c] = i
    names = [n.get("name") or f"node{i}" for i, n in enumerate(nodes)]
    rest_t = np.array([n.get("translation", [0, 0, 0]) for n in nodes], dtype=float)
    rest_r = np.array([n.get("rotation", [0, 0, 0, 1]) for n in nodes], dtype=float)
    anim = gltf["animations"][0]
    tracks, t_end = {}, 0.0
    for ch in anim["channels"]:
        s = anim["samplers"][ch["sampler"]]
        times = _accessor(gltf, binc, s["input"])
        vals = _accessor(gltf, binc, s["output"])
        if s.get("interpolation") == "CUBICSPLINE":
            vals = vals[1::3]
        tracks[(ch["target"]["node"], ch["target"]["path"])] = (times, vals)
        t_end = max(t_end, float(times[-1]))
    frames = int(np.floor(t_end * fps)) + 1
    grid = np.arange(frames) / fps
    rot = np.repeat(rest_r[None], frames, axis=0)                # (F, N, 4)
    pos = np.repeat(rest_t[None], frames, axis=0)                # (F, N, 3)
    for (node, path_), (times, vals) in tracks.items():
        idx = np.clip(np.searchsorted(times, grid, side="right") - 1, 0, len(times) - 1)
        nxt = np.minimum(idx + 1, len(times) - 1)
        span = np.where(nxt > idx, times[nxt] - times[idx], 1.0)
        f = np.clip((grid - times[idx]) / span, 0, 1)
        if path_ == "rotation":
            rot[:, node] = nlerp(vals[idx], vals[nxt], f)
        elif path_ == "translation":
            pos[:, node] = vals[idx] + (vals[nxt] - vals[idx]) * f[:, None]
    return {"names": names, "parent": parent, "rest_t": rest_t, "rest_r": rest_r,
            "rot": rot, "pos": pos, "fps": fps}


# --- retargeting -------------------------------------------------------------------------------

def _world(parent: list, local: np.ndarray) -> np.ndarray:
    """World rotations from local ones, (..., N, 4)."""
    world = np.empty_like(local)
    for i in range(local.shape[-2]):                  # glTF lists parents before children
        p = parent[i]
        world[..., i, :] = local[..., i, :] if p < 0 else qmul(world[..., p, :], local[..., i, :])
    return world


def _order(parent: list) -> list:
    seen, out = set(), []

    def visit(i):
        if i in seen:
            return
        if parent[i] >= 0:
            visit(parent[i])
        seen.add(i)
        out.append(i)
    for i in range(len(parent)):
        visit(i)
    return out


def _moving_average(x: np.ndarray, n: int) -> np.ndarray:
    n = max(1, int(n)) | 1                              # odd, centred
    pad = n // 2
    xp = np.concatenate([np.repeat(x[:1], pad, axis=0), x, np.repeat(x[-1:], pad, axis=0)])
    c = np.cumsum(np.concatenate([np.zeros((1,) + x.shape[1:]), xp]), axis=0)
    return (c[n:] - c[:-n]) / n


def bare(name: str) -> str:
    """A joint's name without its rig's namespace: "mixamorig:Hips" -> "Hips"."""
    return name.rsplit(":", 1)[-1]


def skeleton_of(names: list) -> tuple[str, dict]:
    """Which rig this is, by its joint names: the map that finds every required bone."""
    have = {bare(n) for n in names}
    for kind, m in SKELETONS.items():
        found = {v for j, v in m.items() if j in have}
        if all(b in found for b in REQUIRED):
            return kind, m
    best = max(SKELETONS.items(), key=lambda kv: sum(j in have for j in kv[1]))
    missing = [j for j, v in best[1].items() if v in REQUIRED and j not in have]
    raise ValueError(f"not a CMU or Mixamo skeleton: no {', '.join(missing)}")


def retarget(clip: dict, bone_map: dict | None = None, keep_heading: bool = False) -> dict:
    names, parent = [bare(n) for n in clip["names"]], clip["parent"]
    if bone_map is None:
        bone_map = skeleton_of(names)[1]
    order = _order(parent)
    if order != list(range(len(parent))):                # make parents come first
        raise ValueError("node order with children before parents is not supported")
    world = _world(parent, clip["rot"])                  # (F, N, 4)
    world0 = _world(parent, clip["rest_r"][None])[0]     # (N, 4)
    delta = qmul(world, qinv(world0)[None])              # each joint's turn from its rest
    by_name = {n: i for i, n in enumerate(names)}
    joint_of = {v: by_name[j] for j, v in bone_map.items() if j in by_name}
    root = joint_of["hips"]
    fps = clip["fps"]

    # Heading: the hips' facing, its slow part taken out.
    fwd = qrot(delta[:, root], np.array([0.0, 0.0, 1.0])[None].repeat(len(delta), 0))
    heading = np.unwrap(np.arctan2(fwd[:, 0], fwd[:, 2]))
    slow = np.zeros_like(heading) if keep_heading else _moving_average(heading, HEADING_WINDOW_S * fps)
    unturn = qyaw(-slow)                                  # (F, 4)

    bones = {}
    for bone, j in joint_of.items():
        p = VRM_PARENT.get(bone)
        while p is not None and p not in joint_of:
            p = VRM_PARENT.get(p)
        if p is None:                                     # the hips: their world turn, unturned
            q = qmul(unturn, delta[:, j])
        else:
            q = qmul(qinv(delta[:, joint_of[p]]), delta[:, j])
        bones[bone] = qcontinuous(q / np.linalg.norm(q, axis=-1, keepdims=True))

    # Hips: in leg lengths, about the clip's median height and a moving centre.
    # The leg's length in the clip's own unit (CMU metres, Mixamo centimetres).
    lt = [joint_of[b] for b in ("leftUpperLeg", "leftLowerLeg", "leftFoot", "leftToes") if b in joint_of]
    leg = float(-sum(clip["rest_t"][i][1] for i in lt)) if lt else 0.0
    if leg <= 0:
        raise ValueError("no leg length: is the skeleton standing (Y up)?")
    p = clip["pos"][:, root].copy()
    centre = _moving_average(p[:, [0, 2]], SWAY_WINDOW_S * fps)
    sway = np.zeros_like(p)
    sway[:, [0, 2]] = p[:, [0, 2]] - centre
    sway = qrot(unturn, sway)
    sway[:, 1] = p[:, 1] - np.median(p[:, 1])
    # Each bone's rest direction (toward its first child joint), in the rest world frame: the
    # page turns its model's bones by the difference, since CMU stands with its legs ~20 deg
    # apart and a VRM with them straight (uncorrected, her legs crossed).
    world_pos = np.zeros((len(names), 3))
    for i in range(len(names)):
        pi = parent[i]
        world_pos[i] = clip["rest_t"][i] if pi < 0 else world_pos[pi] + qrot(world0[pi], clip["rest_t"][i])
    children = {i: [c for c in range(len(names)) if parent[c] == i] for i in range(len(names))}
    rest_dirs = {}
    for bone, j in joint_of.items():
        if bone == "hips" or not children[j]:
            continue
        d = world_pos[children[j][0]] - world_pos[j]
        if np.linalg.norm(d) > 1e-6:
            rest_dirs[bone] = d / np.linalg.norm(d)
    return {"bones": bones, "hips": sway / leg, "fps": fps, "frames": len(p), "leg_m": leg,
            "rest_dirs": rest_dirs}


# --- tempo and loop ----------------------------------------------------------------------------

def fold(bpm: float) -> float:
    while bpm < LOW:
        bpm *= 2
    while bpm >= HIGH * 1.0001 and bpm / 2 >= LOW:
        bpm /= 2
    return round(bpm, 1)


def motion_speed(bones: dict) -> np.ndarray:
    """How fast the body turns, frame to frame (radians per frame, summed over bones)."""
    tot = None
    for q in bones.values():
        s = qangle(q[1:], q[:-1])
        tot = s if tot is None else tot + s
    return np.concatenate([[0.0], tot])


def estimate_bpm(bones: dict, fps: int) -> float | None:
    x = motion_speed(bones)
    x = x - _moving_average(x, fps)                      # the moves, not the drift
    if len(x) < fps * 3 or not np.any(x):
        return None
    f = np.fft.rfft(x, 2 * len(x))                       # autocorrelation by FFT (#130):
    ac = np.fft.irfft(f * np.conj(f))[:len(x)]           # np.correlate stalls on long inputs
    lags = np.arange(len(ac), dtype=float)
    bpm = np.where(lags > 0, 60 * fps / np.maximum(lags, 1e-9), 0)
    ok = np.where((bpm >= 50) & (bpm <= 220))[0]
    if not len(ok):
        return None
    prior = np.exp(-0.5 * (np.log2(bpm[ok] / PRIOR_BPM) / PRIOR_OCTAVES) ** 2)
    i = int(ok[np.argmax(ac[ok] * prior)])
    lag = float(i)
    if 0 < i < len(ac) - 1:
        a, b, c = ac[i - 1], ac[i], ac[i + 1]
        if a - 2 * b + c:
            lag = i + 0.5 * (a - c) / (a - 2 * b + c)
    return fold(60 * fps / lag)


ARM_BONES = ("leftUpperArm", "leftLowerArm", "leftHand", "rightUpperArm", "rightLowerArm", "rightHand")


def hits(bones: dict, fps: int) -> list[int]:
    """Frames where the arms come to a stop after moving: a dance move's hit."""
    arms = [bones[b] for b in ARM_BONES if b in bones]
    if not arms:
        return []
    s = sum(qangle(q[1:], q[:-1]) for q in arms) * fps
    s = _moving_average(np.concatenate([[s[0]], s])[:, None], 3)[:, 0]
    fast = np.percentile(s, 60)
    out: list[int] = []
    for i in range(2, len(s) - 2):
        if (s[i] <= s[i - 1] and s[i] < s[i + 1] and s[max(0, i - 8):i].max() > fast
                and (not out or i - out[-1] >= 0.25 * fps)):
            out.append(i)
    return out


def tempo_from_hits(bones: dict, fps: int) -> float | None:
    """One beat per move: the median gap between hits, or None (too few to tell)."""
    h = hits(bones, fps)
    if len(h) < 6:
        return None
    gaps = np.diff(h) / fps
    gaps = gaps[gaps < 1.5 * np.median(gaps)]        # a pause between figures isn't a beat
    return fold(60 / float(np.median(gaps))) if len(gaps) >= 4 else None


def beat_frame(bones: dict, fps: int, bpm: float) -> int:
    """A frame where the clip's moves land on a beat (#124). Dancers hit a pose on the beat:
    the moment the motion stops, so the phase of the beat where the body slows down most, over
    the whole clip. (Not where it moves least: a pose held after the hit is stillest in its
    middle, half a hold late.)"""
    speed = _moving_average(motion_speed(bones)[:, None], 3)[:, 0]
    x = -np.maximum(0.0, -np.diff(speed, prepend=speed[0]))     # deceleration, as a minimum
    period = 60 * fps / bpm
    k = np.arange(int((len(x) - 1) / period))
    if len(k) < 2:
        return int(np.argmin(x))
    phases = np.arange(max(1, int(round(period))))
    idx = np.minimum(np.rint(phases[:, None] + k[None, :] * period).astype(int), len(x) - 1)
    return int(phases[int(np.argmin(x[idx].mean(axis=1)))])


def pick_loop(bones: dict, hips: np.ndarray, fps: int, bpm: float) -> tuple[int, int]:
    """Start and end frames of a loop of whole bars whose two ends look most alike."""
    frames = len(hips)
    beat = 60 * fps / bpm
    for beats in (16, 8, 4):
        n = int(round(beats * beat))
        if n < frames - 2:
            break
    else:
        return 0, frames - 1
    best, where = None, (0, n)
    first = int(0.3 * fps) if frames - n > int(0.3 * fps) else 0
    for s in range(first, frames - n):
        e = s + n
        d = sum(float(qangle(q[s], q[e])) for q in bones.values()) + 5 * float(np.linalg.norm(hips[s] - hips[e]))
        if best is None or d < best:
            best, where = d, (s, e)
    return where


# --- writing -----------------------------------------------------------------------------------

def slug(text: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", text.lower()).strip("-") or "clip"


# A clip's parts (#138). "lower": only the hips, legs and feet, and the spine and chest softened
# by ``torso`` (0-1), so her torso moves with the hips; the arms, shoulders, neck and head are
# left out, and the page's simple bounce drives them (arms low, swaying on the beat, the nod).
# The Lambada's hips with her own arms was the user's ask, 2026-11-25.
LOWER = ("hips", "leftUpperLeg", "leftLowerLeg", "leftFoot", "leftToes",
         "rightUpperLeg", "rightLowerLeg", "rightFoot", "rightToes")
TORSO = ("spine", "chest", "upperChest")


def soften(q: np.ndarray, k: float) -> np.ndarray:
    """The same turns, k of the way (0 = none, 1 = all)."""
    q = np.where((q[..., 3:4] < 0), -q, q)                 # the short way
    angle = 2 * np.arccos(np.clip(q[..., 3], -1, 1))
    s = np.sin(angle / 2)
    axis = np.where(s[..., None] > 1e-9, q[..., :3] / np.maximum(s, 1e-9)[..., None], [[1.0, 0, 0]])
    half = angle * k / 2
    return np.concatenate([axis * np.sin(half)[..., None], np.cos(half)[..., None]], axis=-1)


def only_parts(bones: dict, parts: str, torso: float) -> dict:
    if parts == "all":
        return bones
    if parts != "lower":
        raise ValueError(f"unknown parts: {parts}")
    out = {b: q for b, q in bones.items() if b in LOWER}
    out.update({b: soften(bones[b], torso) for b in TORSO if b in bones})
    return out


def trim(clip: dict, start_s: float | None, end_s: float | None) -> dict:
    """Only the stretch from ``start_s`` to ``end_s`` (seconds; None = the clip's own start or
    end): a dance cut out of a longer take (CMU 15/04 has the Cabbage Patch between window
    washing and boxing, #142)."""
    if start_s is None and end_s is None:
        return clip
    fps, n = clip["fps"], len(clip["rot"])
    a = max(0, int(round((start_s or 0) * fps)))
    b = min(n, int(round(end_s * fps)) if end_s is not None else n)
    if b - a < fps * 2:
        raise ValueError("a stretch under 2 s is too short to dance")
    return {**clip, "rot": clip["rot"][a:b], "pos": clip["pos"][a:b]}


def build(src: Path, name: str, source: str, license_: str, credit: str = "", bpm: float | None = None,
          keep_heading: bool = False, style: str = "", parts: str = "all", torso: float = 0.5,
          start_s: float | None = None, end_s: float | None = None) -> dict:
    clip = trim(load_clip(src), start_s, end_s)
    r = retarget(clip, keep_heading=keep_heading)
    # Tempo, loop and beat from the whole dance, so the parts kept keep its timing.
    tempo = fold(bpm) if bpm else (tempo_from_hits(r["bones"], r["fps"]) or estimate_bpm(r["bones"], r["fps"]))
    if not tempo:
        raise ValueError("no steady beat in this clip: give --bpm")
    start, end = pick_loop(r["bones"], r["hips"], r["fps"], tempo)
    speed = float(np.mean(motion_speed(r["bones"])[start:end])) * r["fps"]     # radians per second
    rnd = lambda a: [round(float(v), 4) for v in np.asarray(a).reshape(-1)]   # noqa: E731
    return {
        "format": FORMAT, "id": slug(name), "name": name, "style": style,
        "bpm": tempo, "energy": round(min(1.0, speed / 60.0), 2),    # the Twist ~0.96, the Macarena ~0.32
        "fps": r["fps"], "frames": r["frames"], "loop": [int(start), int(end)],
        "beat_frame": beat_frame(r["bones"], r["fps"], tempo),
        "source": source, "license": license_, "credit": credit,
        "parts": parts if parts == "all" else f"{parts}, torso {torso}",
        "bones": {b: rnd(q) for b, q in only_parts(r["bones"], parts, torso).items()},
        "rest_dirs": {b: rnd(d) for b, d in r["rest_dirs"].items() if b in only_parts(r["bones"], parts, torso)},
        "hips": rnd(r["hips"]),
    }


def write(out_dir: Path, data: dict) -> Path:
    out_dir.mkdir(parents=True, exist_ok=True)
    p = out_dir / f"{data['id']}.json"
    p.write_text(json.dumps(data, separators=(",", ":")), encoding="utf-8")
    return p


def _default_out() -> Path:
    """The user's dance folder (services/userdata.py), else data/dance as before."""
    import sys as _sys

    _sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
    try:
        from services import userdata
    except ImportError:
        return Path("data/dance")
    return userdata.dance_dir() or Path("data/dance")


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("src", type=Path)
    ap.add_argument("--out", type=Path, default=_default_out(),
                    help="where the clip goes (default: your folder, ~/jotunheimPress/companion-assistant/dance)")
    ap.add_argument("--name", required=True)
    ap.add_argument("--style", default="")
    ap.add_argument("--source", required=True)
    ap.add_argument("--license", default="local", help="CMU-Mocap for a CMU clip; local (the default) for "
                    "one you may not share, e.g. Mixamo's: it stays in your library")
    ap.add_argument("--credit", default="")
    ap.add_argument("--bpm", type=float, help="the clip's tempo, when measuring it goes wrong")
    ap.add_argument("--keep-heading", action="store_true", help="keep the clip's turns")
    ap.add_argument("--from", dest="start", type=float, help="start of the stretch to take (s)")
    ap.add_argument("--to", dest="end", type=float, help="end of the stretch to take (s)")
    ap.add_argument("--parts", choices=("all", "lower"), default="all",
                    help="lower: only hips and legs (+ a softened torso); her arms and head stay hers")
    ap.add_argument("--torso", type=float, default=0.5, help="with --parts lower: how much of the "
                    "clip's spine and chest to keep, 0-1")
    a = ap.parse_args(argv)
    data = build(a.src, a.name, a.source, a.license, a.credit, a.bpm, a.keep_heading, a.style,
                 a.parts, a.torso, a.start, a.end)
    p = write(a.out, data)
    print(f"{p}: {data['bpm']} BPM, loop {data['loop'][0]}-{data['loop'][1]} of {data['frames']} frames "
          f"at {data['fps']} fps, energy {data['energy']}, {p.stat().st_size // 1024} KB")
    return 0


if __name__ == "__main__":
    sys.exit(main())
