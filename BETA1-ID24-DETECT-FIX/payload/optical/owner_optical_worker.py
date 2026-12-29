#!/usr/bin/env python3

import json
import math
import threading
import time
from pathlib import Path

import cv2
import numpy as np

import aruco_active_marker_selector_v8 as v8
from pose_transform_2d import camera_to_rover_pose


PORT = '/dev/serial/by-id/usb-Holybro_Pixhawk6C_260025000C51333336373039-if00'
BAUD = 115200
SEND_RATE_HZ = 10.0
QUALITY = 100
VISION_BIT = 128

REJECT_MARKER_ABSENT = 'MARKER_ABSENT'
REJECT_PNP_FAILED = 'PNP_FAILED'
REJECT_GEOMETRY = 'GEOMETRY_REJECTED'
REJECT_TIMESTAMP = 'TIMESTAMP_INVALID'
REJECT_OTHER = 'OTHER_REJECTED'
ACCEPT_POSE = 'ACCEPTED'


class OpticalDiagnostics:
    """Thread-safe counters for the existing camera worker. Does not change accept/reject."""

    def __init__(self, clock=time.monotonic):
        self._clock = clock
        self._lock = threading.Lock()
        self.started_at = clock()
        self.frames_processed = 0
        self.id24_detected = 0
        self.marker_absent = 0
        self.pnp_failed = 0
        self.geometry_rejected = 0
        self.timestamp_invalid = 0
        self.other_rejected = 0
        self.poses_accepted = 0
        self.last_reject_reason = None
        self.last_valid_pose_at = None
        self.valid_pose_intervals_s = []
        self.last_frame_diagnostics = None
        self.rejected_candidates_last = None
        self.rejected_candidates_total = 0
        self.frames_with_rejected_candidates = 0

    def record_frame(self, *, id24_detected, published, reject_reason=None, now=None,
                     frame_diagnostics=None):
        now = self._clock() if now is None else now
        with self._lock:
            self.frames_processed += 1
            if frame_diagnostics is not None:
                self.last_frame_diagnostics = dict(frame_diagnostics)
                rejected = frame_diagnostics.get("rejected_candidates")
                if type(rejected) is int and rejected >= 0:
                    self.rejected_candidates_last = rejected
                    self.rejected_candidates_total += rejected
                    if rejected:
                        self.frames_with_rejected_candidates += 1
            if id24_detected:
                self.id24_detected += 1
            if published:
                if self.last_valid_pose_at is not None:
                    interval = now - self.last_valid_pose_at
                    if interval >= 0:
                        self.valid_pose_intervals_s.append(interval)
                        if len(self.valid_pose_intervals_s) > 64:
                            self.valid_pose_intervals_s = self.valid_pose_intervals_s[-64:]
                self.last_valid_pose_at = now
                self.poses_accepted += 1
                self.last_reject_reason = None
                return
            reason = reject_reason or REJECT_OTHER
            self.last_reject_reason = reason
            if reason == REJECT_MARKER_ABSENT:
                self.marker_absent += 1
            elif reason == REJECT_PNP_FAILED:
                self.pnp_failed += 1
            elif reason == REJECT_GEOMETRY:
                self.geometry_rejected += 1
            elif reason == REJECT_TIMESTAMP:
                self.timestamp_invalid += 1
            else:
                self.other_rejected += 1

    def snapshot(self, now=None):
        now = self._clock() if now is None else now
        with self._lock:
            elapsed = now - self.started_at
            intervals = list(self.valid_pose_intervals_s)
            fps = (self.frames_processed / elapsed) if elapsed > 0 else None
            pose_hz = (self.poses_accepted / elapsed) if elapsed > 0 else None
            interval_last = intervals[-1] if intervals else None
            interval_mean = (sum(intervals) / len(intervals)) if intervals else None
            interval_min = min(intervals) if intervals else None
            interval_max = max(intervals) if intervals else None
            return dict(
                frames_processed=self.frames_processed,
                id24_detected=self.id24_detected,
                marker_absent=self.marker_absent,
                pnp_failed=self.pnp_failed,
                geometry_rejected=self.geometry_rejected,
                timestamp_invalid=self.timestamp_invalid,
                other_rejected=self.other_rejected,
                poses_accepted=self.poses_accepted,
                processing_fps=fps,
                valid_pose_hz=pose_hz,
                valid_pose_interval_s_last=interval_last,
                valid_pose_interval_s_mean=interval_mean,
                valid_pose_interval_s_min=interval_min,
                valid_pose_interval_s_max=interval_max,
                valid_pose_interval_count=len(intervals),
                last_reject_reason=self.last_reject_reason,
                elapsed_s=elapsed,
                rejected_candidates_last=self.rejected_candidates_last,
                rejected_candidates_total=self.rejected_candidates_total,
                frames_with_rejected_candidates=self.frames_with_rejected_candidates,
                last_frame_diagnostics=None if self.last_frame_diagnostics is None
                else dict(self.last_frame_diagnostics),
            )


def classify_unpublished_frame(*, chain_marker_detected, any_legacy_pose, any_shadow_pose,
                               camera_current_present, rover_flu_finite, acquired_at_present,
                               pnp_failed, geometry_failed):
    """Map an unpublished frame onto one diagnostic bucket. Does not decide accept/reject."""
    if camera_current_present and rover_flu_finite and not acquired_at_present:
        return REJECT_TIMESTAMP
    if not chain_marker_detected:
        return REJECT_MARKER_ABSENT
    if camera_current_present and not rover_flu_finite:
        return REJECT_GEOMETRY
    if pnp_failed and not any_shadow_pose:
        return REJECT_PNP_FAILED
    if geometry_failed and not any_shadow_pose:
        return REJECT_GEOMETRY
    if not any_legacy_pose and pnp_failed:
        return REJECT_PNP_FAILED
    if any_legacy_pose and not any_shadow_pose:
        return REJECT_PNP_FAILED if pnp_failed else (
            REJECT_GEOMETRY if geometry_failed else REJECT_OTHER)
    return REJECT_OTHER


def wrap_deg(angle):
    return (angle + 180.0) % 360.0 - 180.0


def flu_to_local_frd(x_flu, y_flu, yaw_flu_deg):
    return (
        x_flu,
        -y_flu,
        wrap_deg(-yaw_flu_deg),
    )


def yaw_quaternion_frd(yaw_deg):
    half = math.radians(yaw_deg) * 0.5
    return [
        math.cos(half),
        0.0,
        0.0,
        math.sin(half),
    ]


def optical_measurement(camera_marker, source_marker, acquired_at, marker_side_m):
    """Direct camera-frame PnP evidence; no world alignment/pose qualification."""
    return dict(nominal_marker_side_m=float(marker_side_m), source_marker=int(source_marker),
                T_Coptical_M=camera_marker.tolist(), acquired_at=acquired_at,
                frame='C_OPTICAL_RIGHT_DOWN_FORWARD', physical_alignment_verified=False,
                model='REFINED_IPPE_SQUARE_SINGLE_SOLUTION_UNQUALIFIED')


def _submit_pose(on_pose, pose):
    on_pose(pose)


def _submit_reject(on_pose, reason):
    try:
        on_pose(None, reason)
    except TypeError:
        on_pose(None)


DUMP_REQUEST = Path("/var/tmp/ugv-beta1-id24-dump.request")
DUMP_DIR = Path("/var/tmp/ugv-beta1-id24-frames")
DUMP_MAX_FRAMES = 16


def gray_image_stats(gray):
    array = np.asarray(gray)
    laplacian = cv2.Laplacian(array, cv2.CV_64F)
    return dict(
        gray_mean=float(array.mean()),
        gray_std=float(array.std()),
        sharpness_laplacian_var=float(laplacian.var()),
        width=int(array.shape[1]),
        height=int(array.shape[0]),
    )


def marker_side_px(corners):
    points = np.asarray(corners, dtype=float).reshape(4, 2)
    sides = [float(np.linalg.norm(points[(i + 1) % 4] - points[i])) for i in range(4)]
    return dict(
        sides_px=sides,
        mean_side_px=float(sum(sides) / 4.0),
        min_side_px=float(min(sides)),
        max_side_px=float(max(sides)),
    )


def camera_metadata_fields(metadata):
    if not isinstance(metadata, dict):
        return {}
    fields = {}
    for key in ("ExposureTime", "AnalogueGain", "FrameDuration", "Lux", "SensorTimestamp"):
        value = metadata.get(key)
        if type(value) in (int, float) and math.isfinite(value):
            fields[key] = value
    return fields


def candidate_detector_hits(gray, dictionary):
    """Diagnostic-only detector comparison. Does not feed pose acceptance."""
    results = {}
    variants = {
        "default": cv2.aruco.DetectorParameters(),
        "adaptive_win_53": cv2.aruco.DetectorParameters(),
        "clahe_default": cv2.aruco.DetectorParameters(),
    }
    variants["adaptive_win_53"].adaptiveThreshWinSizeMax = 53
    images = {
        "default": gray,
        "adaptive_win_53": gray,
        "clahe_default": cv2.createCLAHE(clipLimit=2.0, tileGridSize=(8, 8)).apply(gray),
    }
    for name, parameters in variants.items():
        detector = cv2.aruco.ArucoDetector(dictionary, parameters)
        _corners, ids, rejected = detector.detectMarkers(images[name])
        found = [] if ids is None else [int(v) for v in ids.flatten()]
        results[name] = dict(
            ids=found,
            id24=24 in found,
            rejected_candidates=0 if rejected is None else int(len(rejected)),
        )
    return results


class FrameDump:
    """Bounded dump from the existing camera worker. Does not open a second stream."""

    def __init__(self, request_path=DUMP_REQUEST, output_dir=DUMP_DIR, max_frames=DUMP_MAX_FRAMES,
                 poll_interval_s=1.0, clock=time.monotonic):
        self.request_path = Path(request_path)
        self.output_dir = Path(output_dir)
        self.max_frames = int(max_frames)
        self.poll_interval_s = float(poll_interval_s)
        self._clock = clock
        self._last_poll = 0.0
        self.remaining = 0
        self.saved = 0
        self.records = []

    def poll_request(self):
        try:
            if self.request_path.is_symlink() or not self.request_path.is_file():
                return
            text = self.request_path.read_text(encoding="utf-8").strip() or str(self.max_frames)
            count = int(text.split()[0])
            self.request_path.unlink()
            if self.output_dir.exists() and self.output_dir.is_symlink():
                return
            self.output_dir.mkdir(parents=True, exist_ok=True)
            self.remaining = max(1, min(count, self.max_frames))
            self.saved = 0
            self.records = []
        except (OSError, ValueError):
            self.remaining = 0

    def poll_idle(self):
        now = self._clock()
        if now - self._last_poll < self.poll_interval_s:
            return
        self.poll_request()
        self._last_poll = now

    def maybe_save(self, gray, record, dictionary):
        if self.remaining <= 0:
            self.poll_request()
        if self.remaining <= 0:
            return None
        index = self.saved + 1
        image_name = "frame_%02d_%s.png" % (
            index, "id24" if record.get("id24_detected") else "absent")
        image_path = self.output_dir / image_name
        if not cv2.imwrite(str(image_path), gray):
            self.remaining = 0
            return None
        payload = dict(record)
        payload["candidates"] = candidate_detector_hits(gray, dictionary)
        payload["image"] = image_name
        self.records.append(payload)
        self.saved += 1
        self.remaining -= 1
        summary = dict(saved=self.saved, remaining=self.remaining, records=self.records)
        (self.output_dir / "dump.json").write_text(
            json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8")
        if self.remaining <= 0:
            (self.output_dir / "DONE").write_text("DUMP_OK %d\n" % self.saved, encoding="utf-8")
        return payload


def run(on_pose, stop_event, diagnostics=None):

    if v8.MARKER_IDS != (23, 24, 25):
        raise ValueError("Requires marker chain ID23 -> ID24 -> ID25")

    if (
        v8.DIM != (1280, 720)
        or v8.MARKER_SIZE != 0.283
        or v8.rover_config["fisheye_balance"] != 0.9
    ):
        raise ValueError(
            "Requires 1280x720, marker_size=0.283 and balance=0.9"
        )

    world_markers = {
        mid: v8.marker_map_entry_to_world_transform(
            v8.MARKER_BY_ID[mid]
        )
        for mid in v8.MARKER_IDS
    }

    dictionary = cv2.aruco.getPredefinedDictionary(
        cv2.aruco.DICT_5X5_50
    )

    detector_parameters = cv2.aruco.DetectorParameters()
    # Physical dump of 16 undistorted frames: default constant 7 found ID24 in 1/16
    # frames while the marker remained visible. Constant 4 found 16/16 with no
    # extra IDs; after the existing SUBPIX step the pose stayed within 2 mm.
    detector_parameters.adaptiveThreshConstant = 4
    detector = cv2.aruco.ArucoDetector(
        dictionary,
        detector_parameters
    )

    active = v8.MARKER_IDS[0]
    streaks = {mid: 0 for mid in v8.MARKER_IDS}
    below = streaks.copy()
    above = streaks.copy()

    pose_covariance = [float("nan")] + [0.0] * 20
    velocity_covariance = [float("nan")] + [0.0] * 20

    picam2 = None
    started = False

    total_frames = 0
    valid_frames = 0
    sent = 0

    vision_healthy = None

    send_period = 1.0 / SEND_RATE_HZ
    next_send = time.monotonic()
    last_print = time.monotonic()

    last_flu = None
    last_frd = None
    last_source = None
    if diagnostics is None:
        diagnostics = OpticalDiagnostics()
    frame_dump = FrameDump()

    try:

        picam2 = v8.Picamera2()

        config = picam2.create_preview_configuration(
            main={
                "size": v8.DIM,
                "format": "RGB888"
            }
        )

        picam2.configure(config)
        picam2.start()
        started = True

        new_K = cv2.fisheye.estimateNewCameraMatrixForUndistortRectify(
            v8.K,
            v8.D,
            v8.DIM,
            np.eye(3),
            balance=v8.rover_config["fisheye_balance"]
        )

        map1, map2 = cv2.fisheye.initUndistortRectifyMap(
            v8.K,
            v8.D,
            np.eye(3),
            new_K,
            v8.DIM,
            cv2.CV_16SC2
        )

        zero_dist = np.zeros((5, 1))

        # Required by V8 estimate_pose()
        v8.new_K = new_K
        v8.zero_dist = zero_dist

        print()
        print("OWNER-INTEGRATED OPTICAL WORKER STARTED")
        print("No transport or motor control in camera worker.")
        print("No EKF source switching.")
        print("Ctrl+C to stop.")
        print()

        while not stop_event.is_set():

            request = picam2.capture_request()
            metadata = request.get_metadata()
            sensor_ns = metadata.get("SensorTimestamp")
            # libcamera SensorTimestamp is nanoseconds in CLOCK_BOOTTIME.
            acquired_at = None
            if type(sensor_ns) is int and sensor_ns > 0:
                age = time.clock_gettime(time.CLOCK_BOOTTIME) - sensor_ns / 1e9
                if 0 <= age <= 0.2:
                    acquired_at = time.monotonic() - age
            published = False
            pnp_failed = False
            geometry_failed = False
            rover_flu_finite = False

            try:
                frame = request.make_array("main").copy()
            finally:
                request.release()

            total_frames += 1

            frame = cv2.remap(
                frame,
                map1,
                map2,
                cv2.INTER_LINEAR
            )

            gray = cv2.cvtColor(
                frame,
                cv2.COLOR_RGB2GRAY
            )

            corners, ids, rejected = detector.detectMarkers(gray)

            flat_ids = (
                np.array([], dtype=int)
                if ids is None
                else ids.flatten()
            )

            frame_ids = set(map(int, flat_ids))
            id24_detected = 24 in frame_ids
            chain_marker_detected = any(mid in frame_ids for mid in v8.MARKER_IDS)
            rejected_candidates = 0 if rejected is None else int(len(rejected))
            if frame_dump.remaining <= 0:
                frame_dump.poll_idle()
            if frame_dump.remaining > 0:
                id24_sides = None
                if id24_detected:
                    id24_index = int(np.flatnonzero(flat_ids == 24)[0])
                    id24_sides = marker_side_px(corners[id24_index][0])
                frame_diagnostics = dict(
                    gray_image_stats(gray),
                    **camera_metadata_fields(metadata),
                    rejected_candidates=rejected_candidates,
                    detected_ids=sorted(frame_ids),
                    id24_detected=id24_detected,
                    id24_sides=id24_sides,
                )
                frame_dump.maybe_save(gray, frame_diagnostics, dictionary)

            legacy = {}
            shadow = {}
            raw_optical_measurements = {}

            for mid in v8.MARKER_IDS:

                indices = np.flatnonzero(flat_ids == mid)

                if not indices.size:
                    continue

                raw = corners[int(indices[0])][0].astype(np.float32)

                success, rvec, tvec = v8.estimate_pose(raw)

                if not success:
                    pnp_failed = True
                    continue

                pose = v8.navigation_from_pose(rvec, tvec)

                if not all(
                    math.isfinite(pose[key])
                    for key in v8.POSE_KEYS
                ):
                    geometry_failed = True
                    continue

                legacy[mid] = pose

                try:

                    refined = v8.refine_shadow_corners(
                        gray,
                        raw,
                        dictionary
                    )

                    ok, srvec, stvec = cv2.solvePnP(
                        v8.object_points,
                        refined,
                        new_K,
                        zero_dist,
                        flags=cv2.SOLVEPNP_IPPE_SQUARE
                    )

                    if not ok:
                        pnp_failed = True
                        continue

                    camera_marker = v8.rvec_tvec_to_transform(
                        srvec,
                        stvec
                    )

                    world_camera = v8.compose_transform(
                        world_markers[mid],
                        v8.invert_transform(camera_marker)
                    )

                    forward = world_camera[:3, 2]

                    if np.linalg.norm(forward[:2]) <= 1e-10:
                        geometry_failed = True
                        continue

                    camera_pose = [
                        float(world_camera[0, 3]),
                        float(world_camera[1, 3]),
                        math.degrees(
                            math.atan2(
                                forward[1],
                                forward[0]
                            )
                        )
                    ]

                    if not np.isfinite(camera_pose).all():
                        geometry_failed = True
                        continue

                    shadow[mid] = camera_pose
                    raw_optical_measurements[mid] = camera_marker.copy()

                except (ValueError, TypeError, cv2.error):
                    pnp_failed = True

            active, event, _ = v8.update_selector(
                active,
                frame_ids,
                legacy,
                streaks,
                below,
                above
            )

            source = v8.select_pose_source(
                active,
                legacy
            )

            camera_current = shadow.get(source)

            if camera_current is not None:

                rover_flu = camera_to_rover_pose(
                    *camera_current
                )

                rover_flu_finite = all(math.isfinite(v) for v in rover_flu)
                if not rover_flu_finite:
                    geometry_failed = True

                if rover_flu_finite:

                    valid_frames += 1

                    x_flu, y_flu, yaw_flu = rover_flu

                    x_frd, y_frd, yaw_frd = flu_to_local_frd(
                        x_flu,
                        y_flu,
                        yaw_flu
                    )

                    last_flu = rover_flu
                    last_frd = (
                        x_frd,
                        y_frd,
                        yaw_frd
                    )
                    last_source = source

                    now = time.monotonic()


                    q = yaw_quaternion_frd(
                        yaw_frd
                    )

                    if acquired_at is not None:
                        _submit_pose(on_pose, dict(acquired_at=acquired_at, source_marker=int(source),
                                     x=x_frd, y=y_frd, z=0.0, q=q,
                                     optical_measurement=optical_measurement(
                                         raw_optical_measurements[source], source, acquired_at, v8.MARKER_SIZE)))
                        published = True

                    sent += 1
                    next_send = now + send_period

            if not published:
                reject_reason = classify_unpublished_frame(
                    chain_marker_detected=chain_marker_detected,
                    any_legacy_pose=bool(legacy),
                    any_shadow_pose=bool(shadow),
                    camera_current_present=camera_current is not None,
                    rover_flu_finite=rover_flu_finite,
                    acquired_at_present=acquired_at is not None,
                    pnp_failed=pnp_failed,
                    geometry_failed=geometry_failed,
                )
                diagnostics.record_frame(
                    id24_detected=id24_detected,
                    published=False,
                    reject_reason=reject_reason,
                    frame_diagnostics={"rejected_candidates": rejected_candidates},
                )
                _submit_reject(on_pose, reject_reason)
            else:
                diagnostics.record_frame(
                    id24_detected=id24_detected,
                    published=True,
                    frame_diagnostics={"rejected_candidates": rejected_candidates},
                )

            now = time.monotonic()

            if now - last_print >= 1.0:

                if last_flu is None:

                    print(
                        f"frames={total_frames} "
                        f"valid={valid_frames} "
                        f"callbacks={sent} "
                        f"VISION={vision_healthy} "
                        f"POSE=NONE"
                    )

                else:

                    print(
                        f"source={last_source} | "
                        f"FLU "
                        f"x={last_flu[0]:+.3f} "
                        f"y={last_flu[1]:+.3f} "
                        f"yaw={last_flu[2]:+.2f}° | "
                        f"FRD "
                        f"x={last_frd[0]:+.3f} "
                        f"y={last_frd[1]:+.3f} "
                        f"yaw={last_frd[2]:+.2f}° | "
                        f"callbacks={sent} "
                        f"VISION={vision_healthy}"
                    )

                last_print = now

    finally:

        if picam2 is not None:
            if started:
                picam2.stop()
            picam2.close()

        print()
        print("STOPPED")
        print("frames:", total_frames)
        print("valid:", valid_frames)
        print("Optical callbacks:", sent)
        print("No EKF source switch was performed.")
