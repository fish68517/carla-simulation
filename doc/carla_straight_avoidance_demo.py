#!/usr/bin/env python3
"""
Minimal CARLA 0.9.13 straight-line longitudinal avoidance demo.

Run CARLA first, for example:
    CarlaUE4.exe -quality-level=Low -carla-rpc-port=2000

Then run this script with a Python version supported by CARLA 0.9.13:
    python doc/carla_straight_avoidance_demo.py --carla-root D:\\CARLA_0.9.13\\WindowsNoEditor
"""

from __future__ import print_function

import argparse
import csv
import glob
import math
import os
import random
import sys
from pathlib import Path


SCRIPT_DIR = Path(__file__).resolve().parent
DEFAULT_OUTPUT_DIR = SCRIPT_DIR / "output"
carla = None


def parse_args():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--host", default="127.0.0.1", help="CARLA server host.")
    parser.add_argument("--port", type=int, default=2000, help="CARLA RPC port.")
    parser.add_argument(
        "--carla-root",
        default=os.environ.get("CARLA_ROOT"),
        help="Directory containing CarlaUE4.exe. Can also be set by CARLA_ROOT.",
    )
    parser.add_argument("--map", default="Town03", help="Map name, e.g. Town01 or Town03.")
    parser.add_argument("--duration", type=float, default=30.0, help="Simulation seconds.")
    parser.add_argument("--fixed-delta", type=float, default=0.05, help="Simulation step seconds.")
    parser.add_argument("--target-speed-kmh", type=float, default=40.0, help="Cruise speed.")
    parser.add_argument("--lead-distance", type=float, default=35.0, help="Obstacle distance ahead.")
    parser.add_argument("--min-gap", type=float, default=8.0, help="Minimum standstill gap in meters.")
    parser.add_argument("--time-gap", type=float, default=1.4, help="Time gap in seconds.")
    parser.add_argument("--seed", type=int, default=7, help="Random seed.")
    parser.add_argument(
        "--csv",
        default=str(DEFAULT_OUTPUT_DIR / "straight_avoidance_log.csv"),
        help="CSV output path.",
    )
    parser.add_argument(
        "--plot",
        default=str(DEFAULT_OUTPUT_DIR / "straight_avoidance_curve.png"),
        help="PNG plot output path.",
    )
    return parser.parse_args()


def configure_carla_import(carla_root):
    """Add CARLA's matching .egg to sys.path when --carla-root is provided."""
    if not carla_root:
        return

    root = Path(carla_root).expanduser()
    candidate_roots = [root]
    if (root / "WindowsNoEditor").exists():
        candidate_roots.append(root / "WindowsNoEditor")

    platform_tag = "win-amd64" if os.name == "nt" else "linux-x86_64"
    py_tag = "{}.{}".format(sys.version_info.major, sys.version_info.minor)

    for base in candidate_roots:
        dist_dir = base / "PythonAPI" / "carla" / "dist"
        pattern = str(dist_dir / "carla-*{}-{}.egg".format(py_tag, platform_tag))
        matches = sorted(glob.glob(pattern))
        if matches:
            sys.path.insert(0, matches[0])
            return


def import_carla_or_exit(args):
    global carla
    configure_carla_import(args.carla_root)
    try:
        import carla as carla_module
    except ImportError:
        message = (
            "Cannot import the 'carla' module.\n"
            "Use Python 3.7/3.8 for CARLA 0.9.13, or install the matching CARLA wheel.\n"
            "If using the packaged .egg, pass --carla-root pointing to the directory "
            "that contains CarlaUE4.exe."
        )
        raise SystemExit(message)
    carla = carla_module


def clamp(value, low, high):
    return max(low, min(high, value))


def vector_length(vector):
    return math.sqrt(vector.x * vector.x + vector.y * vector.y + vector.z * vector.z)


def speed_mps(actor):
    return vector_length(actor.get_velocity())


def dot2(a, b):
    return a.x * b.x + a.y * b.y


def signed_acceleration_mps2(actor):
    transform = actor.get_transform()
    forward = transform.get_forward_vector()
    acceleration = actor.get_acceleration()
    return dot2(acceleration, forward)


def yaw_delta_deg(a, b):
    return (a - b + 180.0) % 360.0 - 180.0


def best_next_waypoint(current_wp, distance, reference_yaw):
    candidates = current_wp.next(distance)
    if not candidates:
        return None
    return min(candidates, key=lambda wp: abs(yaw_delta_deg(wp.transform.rotation.yaw, reference_yaw)))


def advance_waypoint(start_wp, total_distance, step=2.0):
    current = start_wp
    reference_yaw = start_wp.transform.rotation.yaw
    remaining = total_distance
    while remaining > 0.0:
        distance = min(step, remaining)
        current = best_next_waypoint(current, distance, reference_yaw)
        if current is None:
            return None
        remaining -= distance
    return current


def is_straight_segment(start_wp, length, step=5.0, max_yaw_change=6.0):
    current = start_wp
    reference_yaw = start_wp.transform.rotation.yaw
    remaining = length
    while remaining > 0.0:
        current = best_next_waypoint(current, min(step, remaining), reference_yaw)
        if current is None:
            return False
        if current.is_junction:
            return False
        if abs(yaw_delta_deg(current.transform.rotation.yaw, reference_yaw)) > max_yaw_change:
            return False
        remaining -= step
    return True


def choose_scenario_transforms(world_map, lead_distance):
    spawn_points = list(world_map.get_spawn_points())
    random.shuffle(spawn_points)

    for spawn_transform in spawn_points:
        start_wp = world_map.get_waypoint(
            spawn_transform.location,
            project_to_road=True,
            lane_type=carla.LaneType.Driving,
        )
        if start_wp is None or start_wp.is_junction:
            continue
        if not is_straight_segment(start_wp, lead_distance + 30.0):
            continue

        lead_wp = advance_waypoint(start_wp, lead_distance)
        if lead_wp is None or lead_wp.is_junction:
            continue

        ego_transform = carla.Transform(spawn_transform.location, spawn_transform.rotation)
        lead_transform = carla.Transform(lead_wp.transform.location, lead_wp.transform.rotation)
        return ego_transform, lead_transform

    raise RuntimeError("Could not find a straight spawn segment. Try --map Town01.")


def pick_blueprint(blueprints, preferred_pattern, fallback_pattern):
    preferred = list(blueprints.filter(preferred_pattern))
    if preferred:
        return preferred[0]
    fallback = list(blueprints.filter(fallback_pattern))
    if not fallback:
        raise RuntimeError("No vehicle blueprints found.")
    return random.choice(fallback)


def spawn_vehicle(world, blueprint, transform, role_name):
    if blueprint.has_attribute("role_name"):
        blueprint.set_attribute("role_name", role_name)
    if blueprint.has_attribute("color"):
        values = blueprint.get_attribute("color").recommended_values
        if values:
            blueprint.set_attribute("color", random.choice(values))
    actor = world.try_spawn_actor(blueprint, transform)
    if actor is None:
        raise RuntimeError("Failed to spawn {} vehicle.".format(role_name))
    return actor


def nearest_front_vehicle(ego_vehicle, vehicles, max_distance=80.0, lateral_window=2.4):
    ego_transform = ego_vehicle.get_transform()
    ego_location = ego_transform.location
    forward = ego_transform.get_forward_vector()
    right = ego_transform.get_right_vector()

    nearest = None
    nearest_gap = max_distance

    for actor in vehicles:
        if actor.id == ego_vehicle.id:
            continue
        location = actor.get_location()
        delta = carla.Vector3D(
            location.x - ego_location.x,
            location.y - ego_location.y,
            location.z - ego_location.z,
        )
        longitudinal = dot2(delta, forward)
        lateral = abs(dot2(delta, right))
        if 0.0 < longitudinal < nearest_gap and lateral < lateral_window:
            nearest = actor
            nearest_gap = longitudinal

    return nearest, nearest_gap if nearest is not None else None


class SpeedController(object):
    def __init__(self, kp=0.45, ki=0.04, kd=0.08):
        self.kp = kp
        self.ki = ki
        self.kd = kd
        self.integral = 0.0
        self.previous_error = 0.0

    def run_step(self, target_speed_mps, current_speed_mps, dt):
        error = target_speed_mps - current_speed_mps
        self.integral = clamp(self.integral + error * dt, -20.0, 20.0)
        derivative = (error - self.previous_error) / dt if dt > 0.0 else 0.0
        self.previous_error = error

        accel_command = self.kp * error + self.ki * self.integral + self.kd * derivative
        if accel_command >= 0.0:
            return clamp(accel_command / 3.0, 0.0, 0.65), 0.0
        return 0.0, clamp(-accel_command / 6.0, 0.0, 1.0)


def compute_target_speed(args, ego_vehicle, front_vehicle, front_gap):
    cruise_mps = args.target_speed_kmh / 3.6
    ego_speed = speed_mps(ego_vehicle)
    if front_vehicle is None or front_gap is None:
        return cruise_mps, None, None

    front_speed = speed_mps(front_vehicle)
    desired_gap = args.min_gap + args.time_gap * ego_speed
    closing_speed = max(ego_speed - front_speed, 0.0)
    ttc = front_gap / closing_speed if closing_speed > 0.1 else float("inf")

    if front_gap < args.min_gap or ttc < 1.0:
        return 0.0, desired_gap, ttc
    if front_gap < desired_gap or ttc < 3.0:
        gap_ratio = clamp((front_gap - args.min_gap) / max(desired_gap - args.min_gap, 1.0), 0.0, 1.0)
        return min(cruise_mps, front_speed + cruise_mps * gap_ratio * 0.55), desired_gap, ttc
    return cruise_mps, desired_gap, ttc


def lane_keep_steer(world_map, ego_vehicle):
    transform = ego_vehicle.get_transform()
    waypoint = world_map.get_waypoint(
        transform.location,
        project_to_road=True,
        lane_type=carla.LaneType.Driving,
    )
    if waypoint is None:
        return 0.0

    next_points = waypoint.next(8.0)
    target_wp = next_points[0] if next_points else waypoint

    heading_error = math.radians(yaw_delta_deg(target_wp.transform.rotation.yaw, transform.rotation.yaw))
    right = transform.get_right_vector()
    center_delta = carla.Vector3D(
        waypoint.transform.location.x - transform.location.x,
        waypoint.transform.location.y - transform.location.y,
        waypoint.transform.location.z - transform.location.z,
    )
    lateral_error = dot2(center_delta, right)

    return clamp(0.8 * heading_error + 0.08 * lateral_error, -0.25, 0.25)


def set_spectator(world, ego_vehicle):
    transform = ego_vehicle.get_transform()
    forward = transform.get_forward_vector()
    location = transform.location
    spectator_location = carla.Location(
        x=location.x - forward.x * 24.0,
        y=location.y - forward.y * 24.0,
        z=location.z + 14.0,
    )
    spectator_rotation = carla.Rotation(pitch=-25.0, yaw=transform.rotation.yaw, roll=0.0)
    world.get_spectator().set_transform(carla.Transform(spectator_location, spectator_rotation))


def write_csv(rows, output_path):
    path = Path(output_path)
    path.parent.mkdir(parents=True, exist_ok=True)
    fieldnames = [
        "time_s",
        "speed_kmh",
        "target_speed_kmh",
        "signed_accel_mps2",
        "throttle",
        "brake",
        "steer",
        "front_gap_m",
        "desired_gap_m",
        "ttc_s",
    ]
    with path.open("w", newline="", encoding="utf-8") as file:
        writer = csv.DictWriter(file, fieldnames=fieldnames)
        writer.writeheader()
        for row in rows:
            writer.writerow(row)
    return path


def plot_rows(rows, output_path):
    try:
        import matplotlib.pyplot as plt
    except ImportError:
        print("matplotlib is not installed; skipped PNG plot.")
        return None

    path = Path(output_path)
    path.parent.mkdir(parents=True, exist_ok=True)

    time_s = [row["time_s"] for row in rows]
    speed = [row["speed_kmh"] for row in rows]
    target = [row["target_speed_kmh"] for row in rows]
    accel = [row["signed_accel_mps2"] for row in rows]
    throttle = [row["throttle"] for row in rows]
    brake = [row["brake"] for row in rows]
    gap = [row["front_gap_m"] if row["front_gap_m"] != "" else float("nan") for row in rows]

    fig, axes = plt.subplots(4, 1, figsize=(10, 10), sharex=True)

    axes[0].plot(time_s, speed, label="ego speed")
    axes[0].plot(time_s, target, "--", label="target speed")
    axes[0].set_ylabel("km/h")
    axes[0].legend(loc="best")
    axes[0].grid(True)

    axes[1].plot(time_s, accel, color="tab:orange", label="signed acceleration")
    axes[1].axhline(0.0, color="black", linewidth=0.8)
    axes[1].set_ylabel("m/s^2")
    axes[1].legend(loc="best")
    axes[1].grid(True)

    axes[2].plot(time_s, throttle, label="throttle")
    axes[2].plot(time_s, brake, label="brake")
    axes[2].set_ylabel("control")
    axes[2].legend(loc="best")
    axes[2].grid(True)

    axes[3].plot(time_s, gap, color="tab:green", label="front gap")
    axes[3].set_ylabel("m")
    axes[3].set_xlabel("time (s)")
    axes[3].legend(loc="best")
    axes[3].grid(True)

    fig.suptitle("CARLA straight longitudinal avoidance")
    fig.tight_layout()
    fig.savefig(str(path), dpi=160)
    plt.close(fig)
    return path


def run(args):
    random.seed(args.seed)
    client = carla.Client(args.host, args.port)
    client.set_timeout(20.0)

    print("Connected to CARLA server at {}:{}.".format(args.host, args.port))
    if args.map:
        print("Loading map {} ...".format(args.map))
        world = client.load_world(args.map)
    else:
        world = client.get_world()

    original_settings = world.get_settings()
    actors_to_destroy = []
    rows = []

    try:
        settings = world.get_settings()
        settings.synchronous_mode = True
        settings.fixed_delta_seconds = args.fixed_delta
        world.apply_settings(settings)
        world.tick()

        world_map = world.get_map()
        blueprints = world.get_blueprint_library()
        ego_bp = pick_blueprint(blueprints, "vehicle.tesla.model3", "vehicle.*")
        lead_bp = pick_blueprint(blueprints, "vehicle.audi.tt", "vehicle.*")

        ego_transform, lead_transform = choose_scenario_transforms(world_map, args.lead_distance)
        ego_vehicle = spawn_vehicle(world, ego_bp, ego_transform, "hero")
        lead_vehicle = spawn_vehicle(world, lead_bp, lead_transform, "obstacle")
        actors_to_destroy.extend([ego_vehicle, lead_vehicle])

        lead_vehicle.set_simulate_physics(False)
        ego_vehicle.apply_control(carla.VehicleControl(throttle=0.0, brake=1.0))
        world.tick()
        set_spectator(world, ego_vehicle)

        controller = SpeedController()
        total_frames = int(args.duration / args.fixed_delta)
        print("Running simulation for {:.1f}s ({} frames).".format(args.duration, total_frames))

        for frame in range(total_frames):
            vehicles = world.get_actors().filter("vehicle.*")
            front_vehicle, front_gap = nearest_front_vehicle(ego_vehicle, vehicles)
            target_speed_mps, desired_gap, ttc = compute_target_speed(args, ego_vehicle, front_vehicle, front_gap)
            current_speed_mps = speed_mps(ego_vehicle)
            throttle, brake = controller.run_step(target_speed_mps, current_speed_mps, args.fixed_delta)
            steer = lane_keep_steer(world_map, ego_vehicle)

            ego_vehicle.apply_control(
                carla.VehicleControl(throttle=throttle, brake=brake, steer=steer, hand_brake=False)
            )
            world.tick()

            if frame % 20 == 0:
                set_spectator(world, ego_vehicle)

            rows.append(
                {
                    "time_s": round((frame + 1) * args.fixed_delta, 3),
                    "speed_kmh": round(speed_mps(ego_vehicle) * 3.6, 3),
                    "target_speed_kmh": round(target_speed_mps * 3.6, 3),
                    "signed_accel_mps2": round(signed_acceleration_mps2(ego_vehicle), 4),
                    "throttle": round(throttle, 4),
                    "brake": round(brake, 4),
                    "steer": round(steer, 4),
                    "front_gap_m": round(front_gap, 3) if front_gap is not None else "",
                    "desired_gap_m": round(desired_gap, 3) if desired_gap is not None else "",
                    "ttc_s": round(ttc, 3) if ttc is not None and ttc != float("inf") else "",
                }
            )

    finally:
        if rows:
            csv_path = write_csv(rows, args.csv)
            plot_path = plot_rows(rows, args.plot)
            print("CSV saved to: {}".format(csv_path))
            if plot_path is not None:
                print("Plot saved to: {}".format(plot_path))

        for actor in actors_to_destroy:
            if actor is not None and actor.is_alive:
                actor.destroy()

        try:
            world.apply_settings(original_settings)
        except Exception:
            pass


def main():
    args = parse_args()
    import_carla_or_exit(args)
    run(args)


if __name__ == "__main__":
    main()
