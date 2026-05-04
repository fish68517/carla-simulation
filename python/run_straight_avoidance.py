#!/usr/bin/env python3
"""Run a CARLA 0.9.13 straight-line longitudinal avoidance experiment.

The script creates one ego vehicle and one stopped lead vehicle in the same
lane. The ego vehicle drives straight, reduces target speed when the front gap
shrinks, brakes before the obstacle, and writes speed/acceleration data.
"""

from __future__ import annotations

import argparse
import csv
import glob
import json
import math
import os
import random
import subprocess
import sys
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Iterable


PROJECT_ROOT = Path(__file__).resolve().parents[1]
OUTPUT_DIR = PROJECT_ROOT / "python" / "output"
DEFAULT_CSV = OUTPUT_DIR / "straight_avoidance_log.csv"
DEFAULT_PLOT = OUTPUT_DIR / "straight_avoidance_curve.png"
DEFAULT_SUMMARY = OUTPUT_DIR / "straight_avoidance_summary.json"
DEFAULT_CARLA_ROOT = Path(r"D:\Software\CARLA_0.9.13\WindowsNoEditor")
DEFAULT_AVOIDANCE_COUNT = 3

carla: Any = None


@dataclass
class ScenarioActors:
    ego_vehicle: Any
    lead_vehicle: Any | None
    collision_sensor: Any | None
    home_lane_id: int
    avoid_lane_id: int
    avoid_direction: str


@dataclass
class FrontVehicleState:
    actor: Any | None
    gap_m: float | None
    desired_gap_m: float | None
    ttc_s: float | None


@dataclass(frozen=True)
class ScenarioSearchProfile:
    lead_distance_m: float
    extra_distance_m: float
    max_yaw_change_deg: float
    require_straight_segment: bool
    label: str


@dataclass(frozen=True)
class AdjacentLaneOption:
    direction: str
    start_waypoint: Any
    lead_waypoint: Any


@dataclass(frozen=True)
class AvoidanceSetup:
    home_lane_id: int
    avoid_lane_id: int
    avoid_direction: str
    lead_transform: Any
    lead_distance_m: float
    profile_label: str


class SpeedPidController:
    """Small PID controller that converts target speed into throttle/brake."""

    def __init__(self, kp: float = 0.45, ki: float = 0.04, kd: float = 0.08) -> None:
        self.kp = kp
        self.ki = ki
        self.kd = kd
        self.integral = 0.0
        self.previous_error = 0.0

    def run_step(self, target_speed_mps: float, current_speed_mps: float, dt: float) -> tuple[float, float]:
        error = target_speed_mps - current_speed_mps
        self.integral = clamp(self.integral + error * dt, -20.0, 20.0)
        derivative = (error - self.previous_error) / dt if dt > 0.0 else 0.0
        self.previous_error = error

        command = self.kp * error + self.ki * self.integral + self.kd * derivative
        if command >= 0.0:
            return clamp(command / 3.0, 0.0, 0.65), 0.0
        return 0.0, clamp(-command / 6.0, 0.0, 1.0)


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--host", default="127.0.0.1", help="CARLA server host.")
    parser.add_argument("--port", type=int, default=2000, help="CARLA RPC port.")
    parser.add_argument(
        "--carla-root",
        default=os.environ.get("CARLA_ROOT"),
        help="Directory containing CarlaUE4.exe. If omitted, the script tries to auto-detect it.",
    )
    parser.add_argument("--map", default="Town03", help="CARLA map name, for example Town01 or Town03.")
    parser.add_argument(
        "--no-load-map",
        action="store_true",
        help="Use the currently loaded world instead of calling client.load_world().",
    )
    parser.add_argument("--duration", type=float, default=30.0, help="Simulation duration in seconds.")
    parser.add_argument("--fixed-delta", type=float, default=0.05, help="Fixed simulation time step.")
    parser.add_argument("--target-speed-kmh", type=float, default=40.0, help="Cruise speed without obstacle.")
    parser.add_argument("--lead-distance", type=float, default=35.0, help="Initial lead vehicle distance in meters.")
    parser.add_argument(
        "--avoid-count",
        type=int,
        default=DEFAULT_AVOIDANCE_COUNT,
        help="How many obstacle-avoidance cycles to perform.",
    )
    parser.add_argument("--min-gap", type=float, default=8.0, help="Minimum allowed front gap in meters.")
    parser.add_argument("--time-gap", type=float, default=1.4, help="Time headway for safe gap calculation.")
    parser.add_argument("--seed", type=int, default=7, help="Random seed for scenario placement.")
    parser.add_argument("--csv", default=str(DEFAULT_CSV), help="CSV output path.")
    parser.add_argument("--plot", default=str(DEFAULT_PLOT), help="PNG curve output path.")
    parser.add_argument("--summary", default=str(DEFAULT_SUMMARY), help="JSON summary output path.")
    parser.add_argument("--no-plot", action="store_true", help="Skip matplotlib plotting.")
    parser.add_argument("--live-plot", action="store_true", help="Show speed/acceleration curves while the simulation is running.")
    parser.add_argument(
        "--live-plot-interval",
        type=int,
        default=5,
        help="Refresh interval in frames for the live plot window.",
    )
    return parser.parse_args()


def clamp(value: float, low: float, high: float) -> float:
    return max(low, min(high, value))


def detect_running_carla_root() -> Path | None:
    if os.name != "nt":
        return None

    command = (
        "Get-Process -Name CarlaUE4 -ErrorAction SilentlyContinue | "
        "Select-Object -First 1 -ExpandProperty Path"
    )
    try:
        output = subprocess.check_output(
            ["powershell", "-NoProfile", "-Command", command],
            text=True,
            stderr=subprocess.DEVNULL,
        ).strip()
    except Exception:
        return None

    if not output:
        return None
    exe_path = Path(output)
    if exe_path.name.lower() == "carlaue4.exe":
        return exe_path.parent
    return None


def normalize_carla_root(path_value: str | os.PathLike[str] | None) -> Path | None:
    if not path_value:
        return None

    path = Path(path_value).expanduser()
    if path.is_file() and path.name.lower() == "carlaue4.exe":
        return path.parent
    if (path / "CarlaUE4.exe").exists():
        return path
    if (path / "WindowsNoEditor" / "CarlaUE4.exe").exists():
        return path / "WindowsNoEditor"
    return path


def candidate_carla_roots(user_root: str | None) -> list[Path]:
    candidates: list[Path] = []
    for value in (user_root, os.environ.get("CARLA_ROOT")):
        root = normalize_carla_root(value)
        if root is not None:
            candidates.append(root)

    running_root = detect_running_carla_root()
    if running_root is not None:
        candidates.append(running_root)

    candidates.extend(
        [
            DEFAULT_CARLA_ROOT,
            Path(r"D:\CARLA_0.9.13\WindowsNoEditor"),
            Path(r"C:\CARLA_0.9.13\WindowsNoEditor"),
        ]
    )

    unique: list[Path] = []
    seen: set[str] = set()
    for root in candidates:
        resolved = str(root)
        if resolved.lower() not in seen:
            seen.add(resolved.lower())
            unique.append(root)
    return unique


def matching_carla_egg(carla_root: Path) -> Path | None:
    py_tag = f"{sys.version_info.major}.{sys.version_info.minor}"
    platform_tag = "win-amd64" if os.name == "nt" else "linux-x86_64"
    dist_dir = carla_root / "PythonAPI" / "carla" / "dist"
    pattern = str(dist_dir / f"carla-*py{py_tag}-{platform_tag}.egg")
    matches = sorted(glob.glob(pattern))
    if matches:
        return Path(matches[0])
    return None


def available_carla_packages(carla_root: Path) -> list[str]:
    dist_dir = carla_root / "PythonAPI" / "carla" / "dist"
    if not dist_dir.exists():
        return []
    return [item.name for item in sorted(dist_dir.glob("carla-*"))]


def import_carla(args: argparse.Namespace) -> Path | None:
    global carla

    roots = candidate_carla_roots(args.carla_root)
    import_errors: list[str] = []

    for root in roots:
        egg = matching_carla_egg(root)
        if egg is None:
            packages = available_carla_packages(root)
            if packages:
                import_errors.append(f"{root}: found {packages}, but no egg for Python {sys.version_info.major}.{sys.version_info.minor}")
            continue

        sys.path.insert(0, str(egg))
        try:
            import carla as carla_module
        except ImportError as exc:
            import_errors.append(f"{egg}: {exc}")
            continue

        carla = carla_module
        print(f"Using CARLA Python API: {egg}")
        return root

    try:
        import carla as carla_module
    except ImportError:
        details = "\n".join(import_errors) if import_errors else "No CARLA Python API package was found."
        message = (
            "Cannot import the CARLA Python API.\n"
            f"Current Python: {sys.version.split()[0]} at {sys.executable}\n"
            f"{details}\n"
            "For CARLA 0.9.13 on Windows, use Python 3.7 or install the matching "
            "carla-0.9.13-cp37 wheel from PythonAPI\\carla\\dist."
        )
        raise SystemExit(message)

    carla = carla_module
    print("Using CARLA Python API installed in the active Python environment.")
    return None


def vector_length(vector: Any) -> float:
    return math.sqrt(vector.x * vector.x + vector.y * vector.y + vector.z * vector.z)


def speed_mps(actor: Any) -> float:
    return vector_length(actor.get_velocity())


def dot2(a: Any, b: Any) -> float:
    return a.x * b.x + a.y * b.y


def yaw_delta_deg(a: float, b: float) -> float:
    return (a - b + 180.0) % 360.0 - 180.0


def signed_acceleration_mps2(actor: Any) -> float:
    forward = actor.get_transform().get_forward_vector()
    acceleration = actor.get_acceleration()
    return dot2(acceleration, forward)


def choose_next_waypoint(current_wp: Any, distance: float, reference_yaw: float) -> Any | None:
    candidates = current_wp.next(distance)
    if not candidates:
        return None
    return min(candidates, key=lambda wp: abs(yaw_delta_deg(wp.transform.rotation.yaw, reference_yaw)))


def advance_waypoint(start_wp: Any, total_distance: float, step: float = 2.0) -> Any | None:
    current = start_wp
    reference_yaw = start_wp.transform.rotation.yaw
    remaining = total_distance
    while remaining > 0.0:
        current = choose_next_waypoint(current, min(step, remaining), reference_yaw)
        if current is None:
            return None
        remaining -= step
    return current


def is_straight_segment(start_wp: Any, length: float, step: float = 5.0, max_yaw_change: float = 6.0) -> bool:
    current = start_wp
    reference_yaw = start_wp.transform.rotation.yaw
    remaining = length
    while remaining > 0.0:
        current = choose_next_waypoint(current, min(step, remaining), reference_yaw)
        if current is None or current.is_junction:
            return False
        if abs(yaw_delta_deg(current.transform.rotation.yaw, reference_yaw)) > max_yaw_change:
            return False
        remaining -= step
    return True


def is_same_direction_lane(reference_wp: Any, candidate_wp: Any, max_yaw_change: float = 25.0) -> bool:
    return (
        candidate_wp is not None
        and candidate_wp.lane_type == carla.LaneType.Driving
        and not candidate_wp.is_junction
        and abs(yaw_delta_deg(candidate_wp.transform.rotation.yaw, reference_wp.transform.rotation.yaw)) <= max_yaw_change
    )


def adjacent_lane_options(start_wp: Any, lead_distance: float, max_yaw_change: float) -> list[AdjacentLaneOption]:
    options: list[AdjacentLaneOption] = []
    for direction, candidate_wp in (("left", start_wp.get_left_lane()), ("right", start_wp.get_right_lane())):
        if not is_same_direction_lane(start_wp, candidate_wp, max_yaw_change=max_yaw_change):
            continue

        candidate_lead_wp = advance_waypoint(candidate_wp, lead_distance)
        if candidate_lead_wp is None or not is_same_direction_lane(start_wp, candidate_lead_wp, max_yaw_change=max_yaw_change):
            continue

        options.append(
            AdjacentLaneOption(
                direction=direction,
                start_waypoint=candidate_wp,
                lead_waypoint=candidate_lead_wp,
            )
        )
    return options


def unique_float_values(values: Iterable[float], digits: int = 3) -> list[float]:
    unique: list[float] = []
    seen: set[float] = set()
    for value in values:
        normalized = round(float(value), digits)
        if normalized <= 0.0 or normalized in seen:
            continue
        seen.add(normalized)
        unique.append(normalized)
    return unique


def build_scenario_search_profiles(requested_lead_distance: float) -> list[ScenarioSearchProfile]:
    profiles: list[ScenarioSearchProfile] = []
    candidate_distances = unique_float_values(
        [
            requested_lead_distance,
            min(requested_lead_distance, 30.0),
            min(requested_lead_distance, 25.0),
            20.0,
        ]
    )

    for distance in candidate_distances:
        profiles.append(
            ScenarioSearchProfile(
                lead_distance_m=distance,
                extra_distance_m=30.0,
                max_yaw_change_deg=6.0,
                require_straight_segment=True,
                label=f"strict-straight gap={distance:.1f}m",
            )
        )
        profiles.append(
            ScenarioSearchProfile(
                lead_distance_m=distance,
                extra_distance_m=15.0,
                max_yaw_change_deg=12.0,
                require_straight_segment=True,
                label=f"relaxed-straight gap={distance:.1f}m",
            )
        )

    for distance in candidate_distances:
        profiles.append(
            ScenarioSearchProfile(
                lead_distance_m=distance,
                extra_distance_m=0.0,
                max_yaw_change_deg=25.0,
                require_straight_segment=False,
                label=f"same-lane fallback gap={distance:.1f}m",
            )
        )

    return profiles


def iter_scenario_transforms(
    world_map: Any,
    lead_distance: float,
    extra_distance: float,
    max_yaw_change: float,
    require_straight_segment: bool,
) -> Iterable[tuple[Any, Any, AdjacentLaneOption]]:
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
        if require_straight_segment and not is_straight_segment(
            start_wp,
            lead_distance + extra_distance,
            max_yaw_change=max_yaw_change,
        ):
            continue

        lead_wp = advance_waypoint(start_wp, lead_distance)
        if lead_wp is None or lead_wp.is_junction:
            continue
        if abs(yaw_delta_deg(lead_wp.transform.rotation.yaw, start_wp.transform.rotation.yaw)) > max_yaw_change:
            continue

        lane_options = adjacent_lane_options(start_wp, lead_distance, max_yaw_change=max_yaw_change)
        if not lane_options:
            continue

        ego_transform = carla.Transform(spawn_transform.location, spawn_transform.rotation)
        lead_transform = carla.Transform(lead_wp.transform.location, lead_wp.transform.rotation)
        for option in lane_options:
            yield ego_transform, lead_transform, option


def iter_forward_waypoints(start_wp: Any, max_distance: float, step: float = 5.0) -> Iterable[Any]:
    yield start_wp
    current = start_wp
    travelled = 0.0
    while travelled < max_distance:
        current = choose_next_waypoint(current, step, current.transform.rotation.yaw)
        if current is None:
            return
        yield current
        travelled += step


def pick_blueprint(blueprints: Any, preferred_pattern: str, fallback_pattern: str) -> Any:
    preferred = list(blueprints.filter(preferred_pattern))
    if preferred:
        return preferred[0]
    fallback = list(blueprints.filter(fallback_pattern))
    if not fallback:
        raise RuntimeError("No vehicle blueprint found.")
    return random.choice(fallback)


def pick_random_four_wheel_vehicle_blueprint(blueprints: Any) -> Any:
    candidates = []
    for blueprint in blueprints.filter("vehicle.*"):
        if blueprint.has_attribute("number_of_wheels"):
            try:
                if int(blueprint.get_attribute("number_of_wheels").as_int()) != 4:
                    continue
            except Exception:
                continue
        candidates.append(blueprint)

    if not candidates:
        return pick_blueprint(blueprints, "vehicle.audi.tt", "vehicle.*")
    return random.choice(candidates)


def configure_vehicle_blueprint(blueprint: Any, role_name: str) -> None:
    if blueprint.has_attribute("role_name"):
        blueprint.set_attribute("role_name", role_name)
    if blueprint.has_attribute("color"):
        values = blueprint.get_attribute("color").recommended_values
        if values:
            blueprint.set_attribute("color", random.choice(values))


def attach_collision_sensor(world: Any, ego_vehicle: Any, collision_events: list[dict[str, Any]]) -> Any | None:
    blueprint = world.get_blueprint_library().find("sensor.other.collision")
    if blueprint is None:
        return None
    sensor = world.spawn_actor(blueprint, carla.Transform(), attach_to=ego_vehicle)

    def on_collision(event: Any) -> None:
        impulse = event.normal_impulse
        intensity = vector_length(impulse)
        other = event.other_actor
        collision_events.append(
            {
                "frame": int(event.frame),
                "other_actor_id": int(other.id) if other is not None else None,
                "other_actor_type": other.type_id if other is not None else None,
                "intensity": intensity,
            }
        )

    sensor.listen(on_collision)
    return sensor


def find_avoidance_setup_from_waypoint(start_wp: Any, requested_lead_distance: float) -> AvoidanceSetup | None:
    profiles = build_scenario_search_profiles(requested_lead_distance)
    for candidate_start_wp in iter_forward_waypoints(start_wp, max_distance=40.0, step=5.0):
        if candidate_start_wp is None or candidate_start_wp.is_junction:
            continue
        for profile in profiles:
            if profile.require_straight_segment and not is_straight_segment(
                candidate_start_wp,
                profile.lead_distance_m + profile.extra_distance_m,
                max_yaw_change=profile.max_yaw_change_deg,
            ):
                continue

            lead_wp = advance_waypoint(candidate_start_wp, profile.lead_distance_m)
            if lead_wp is None or lead_wp.is_junction:
                continue
            if abs(yaw_delta_deg(lead_wp.transform.rotation.yaw, candidate_start_wp.transform.rotation.yaw)) > profile.max_yaw_change_deg:
                continue

            lane_options = adjacent_lane_options(
                candidate_start_wp,
                profile.lead_distance_m,
                max_yaw_change=profile.max_yaw_change_deg,
            )
            if not lane_options:
                continue

            lane_option = random.choice(lane_options)
            return AvoidanceSetup(
                home_lane_id=int(candidate_start_wp.lane_id),
                avoid_lane_id=int(lane_option.start_waypoint.lane_id),
                avoid_direction=lane_option.direction,
                lead_transform=carla.Transform(lead_wp.transform.location, lead_wp.transform.rotation),
                lead_distance_m=profile.lead_distance_m,
                profile_label=profile.label,
            )
    return None


def iter_global_avoidance_setups(world_map: Any, requested_lead_distance: float) -> Iterable[tuple[Any, AvoidanceSetup]]:
    profiles = build_scenario_search_profiles(requested_lead_distance)
    for profile in profiles:
        for spawn_transform, lead_transform, lane_option in iter_scenario_transforms(
            world_map,
            profile.lead_distance_m,
            profile.extra_distance_m,
            profile.max_yaw_change_deg,
            profile.require_straight_segment,
        ):
            home_wp = waypoint_for_location(world_map, spawn_transform.location)
            if home_wp is None:
                continue
            setup = AvoidanceSetup(
                home_lane_id=int(home_wp.lane_id),
                avoid_lane_id=int(lane_option.start_waypoint.lane_id),
                avoid_direction=lane_option.direction,
                lead_transform=lead_transform,
                lead_distance_m=profile.lead_distance_m,
                profile_label=profile.label,
            )
            yield spawn_transform, setup


def find_global_avoidance_setup(world_map: Any, requested_lead_distance: float) -> tuple[Any, AvoidanceSetup] | None:
    for result in iter_global_avoidance_setups(world_map, requested_lead_distance):
        return result
    return None


def spawn_lead_vehicle(world: Any, blueprints: Any, transform: Any, role_name: str = "obstacle") -> Any:
    lead_bp = pick_random_four_wheel_vehicle_blueprint(blueprints)
    configure_vehicle_blueprint(lead_bp, role_name)
    lead_vehicle = world.try_spawn_actor(lead_bp, transform)
    if lead_vehicle is None:
        raise RuntimeError("Failed to spawn obstacle vehicle.")
    lead_vehicle.apply_control(carla.VehicleControl(throttle=0.0, brake=1.0, hand_brake=True))
    return lead_vehicle


def destroy_actor_if_alive(actor: Any | None) -> None:
    if actor is not None and actor.is_alive:
        actor.destroy()


def spawn_scenario(world: Any, lead_distance: float, collision_events: list[dict[str, Any]]) -> ScenarioActors:
    world_map = world.get_map()
    blueprints = world.get_blueprint_library()
    ego_bp = pick_blueprint(blueprints, "vehicle.tesla.model3", "vehicle.*")
    configure_vehicle_blueprint(ego_bp, "hero")
    profiles = build_scenario_search_profiles(lead_distance)

    for profile in profiles:
        print(f"Trying scenario search profile: {profile.label}")
        for ego_transform, lead_transform, lane_option in iter_scenario_transforms(
            world_map,
            profile.lead_distance_m,
            profile.extra_distance_m,
            profile.max_yaw_change_deg,
            profile.require_straight_segment,
        ):
            ego_vehicle = world.try_spawn_actor(ego_bp, ego_transform)
            if ego_vehicle is None:
                continue

            try:
                lead_vehicle = spawn_lead_vehicle(world, blueprints, lead_transform)
            except RuntimeError:
                ego_vehicle.destroy()
                continue

            ego_vehicle.apply_control(carla.VehicleControl(throttle=0.0, brake=1.0))
            collision_sensor = attach_collision_sensor(world, ego_vehicle, collision_events)
            home_wp = waypoint_for_location(world_map, ego_transform.location)
            if home_wp is None:
                destroy_actor_if_alive(collision_sensor)
                destroy_actor_if_alive(ego_vehicle)
                destroy_actor_if_alive(lead_vehicle)
                continue
            print(
                "Spawned scenario with profile:"
                f" {profile.label}, ego=({ego_transform.location.x:.1f}, {ego_transform.location.y:.1f}),"
                f" lead_gap={profile.lead_distance_m:.1f}m, avoid={lane_option.direction}"
            )
            return ScenarioActors(
                ego_vehicle=ego_vehicle,
                lead_vehicle=lead_vehicle,
                collision_sensor=collision_sensor,
                home_lane_id=int(home_wp.lane_id),
                avoid_lane_id=int(lane_option.start_waypoint.lane_id),
                avoid_direction=lane_option.direction,
            )

    raise RuntimeError(
        "Could not spawn a suitable same-lane scenario on this map. "
        "Try --map Town01, reduce --lead-distance, or keep the current map with --no-load-map."
    )


def respawn_next_obstacle(world: Any, scenario: ScenarioActors, lead_distance: float) -> bool:
    world_map = world.get_map()
    blueprints = world.get_blueprint_library()
    ego_wp = waypoint_for_actor(world_map, scenario.ego_vehicle)
    if ego_wp is None:
        return False

    setup = find_avoidance_setup_from_waypoint(ego_wp, lead_distance)
    if setup is None:
        return False

    destroy_actor_if_alive(scenario.lead_vehicle)
    try:
        scenario.lead_vehicle = spawn_lead_vehicle(world, blueprints, setup.lead_transform)
    except RuntimeError:
        scenario.lead_vehicle = None
        return False
    scenario.home_lane_id = setup.home_lane_id
    scenario.avoid_lane_id = setup.avoid_lane_id
    scenario.avoid_direction = setup.avoid_direction
    print(
        "Respawned obstacle:"
        f" profile={setup.profile_label}, lead_gap={setup.lead_distance_m:.1f}m,"
        f" avoid={setup.avoid_direction}, home={setup.home_lane_id}, target={setup.avoid_lane_id}"
    )
    return True


def reset_scenario_for_next_cycle(world: Any, scenario: ScenarioActors, lead_distance: float) -> bool:
    world_map = world.get_map()
    blueprints = world.get_blueprint_library()
    destroy_actor_if_alive(scenario.lead_vehicle)
    scenario.lead_vehicle = None

    for ego_transform, setup in iter_global_avoidance_setups(world_map, lead_distance):
        try:
            lead_vehicle = spawn_lead_vehicle(world, blueprints, setup.lead_transform)
        except RuntimeError:
            continue

        scenario.ego_vehicle.set_transform(ego_transform)
        scenario.ego_vehicle.set_target_velocity(carla.Vector3D(0.0, 0.0, 0.0))
        scenario.ego_vehicle.set_target_angular_velocity(carla.Vector3D(0.0, 0.0, 0.0))
        scenario.ego_vehicle.apply_control(carla.VehicleControl(throttle=0.0, brake=1.0, steer=0.0, hand_brake=False))

        scenario.lead_vehicle = lead_vehicle
        scenario.home_lane_id = setup.home_lane_id
        scenario.avoid_lane_id = setup.avoid_lane_id
        scenario.avoid_direction = setup.avoid_direction
        print(
            "Reset scenario for next cycle:"
            f" profile={setup.profile_label}, lead_gap={setup.lead_distance_m:.1f}m,"
            f" avoid={setup.avoid_direction}, home={setup.home_lane_id}, target={setup.avoid_lane_id}"
        )
        return True

    return False


def waypoint_for_location(world_map: Any, location: Any) -> Any | None:
    return world_map.get_waypoint(
        location,
        project_to_road=True,
        lane_type=carla.LaneType.Driving,
    )


def waypoint_for_actor(world_map: Any, actor: Any) -> Any | None:
    return waypoint_for_location(world_map, actor.get_location())


def longitudinal_distance(reference_transform: Any, target_location: Any) -> float:
    location = reference_transform.location
    forward = reference_transform.get_forward_vector()
    delta = carla.Vector3D(
        target_location.x - location.x,
        target_location.y - location.y,
        target_location.z - location.z,
    )
    return dot2(delta, forward)


def nearest_front_vehicle_in_lane(
    world_map: Any,
    ego_vehicle: Any,
    vehicles: Iterable[Any],
    lane_id: int,
    max_distance: float = 80.0,
) -> FrontVehicleState:
    ego_transform = ego_vehicle.get_transform()
    nearest_actor = None
    nearest_gap = max_distance

    for actor in vehicles:
        if actor.id == ego_vehicle.id:
            continue
        actor_wp = waypoint_for_actor(world_map, actor)
        if actor_wp is None or int(actor_wp.lane_id) != int(lane_id):
            continue

        longitudinal = longitudinal_distance(ego_transform, actor.get_location())
        if 0.0 < longitudinal < nearest_gap:
            nearest_actor = actor
            nearest_gap = longitudinal

    if nearest_actor is None:
        return FrontVehicleState(None, None, None, None)
    return FrontVehicleState(nearest_actor, nearest_gap, None, None)


def lane_is_clear(
    world_map: Any,
    ego_vehicle: Any,
    vehicles: Iterable[Any],
    lane_id: int,
    front_buffer: float,
    rear_buffer: float,
) -> bool:
    ego_transform = ego_vehicle.get_transform()
    for actor in vehicles:
        if actor.id == ego_vehicle.id:
            continue
        actor_wp = waypoint_for_actor(world_map, actor)
        if actor_wp is None or int(actor_wp.lane_id) != int(lane_id):
            continue
        longitudinal = longitudinal_distance(ego_transform, actor.get_location())
        if -rear_buffer < longitudinal < front_buffer:
            return False
    return True


def adjacent_lane_with_id(current_wp: Any, lane_id: int) -> Any | None:
    candidates = [current_wp, current_wp.get_left_lane(), current_wp.get_right_lane()]
    for wp in candidates:
        if wp is None:
            continue
        if wp.lane_type != carla.LaneType.Driving:
            continue
        if int(wp.lane_id) == int(lane_id):
            return wp
    return None


def target_lane_waypoint(world_map: Any, ego_vehicle: Any, desired_lane_id: int, lookahead_m: float = 8.0) -> Any | None:
    current_wp = waypoint_for_actor(world_map, ego_vehicle)
    if current_wp is None:
        return None

    target_base_wp = adjacent_lane_with_id(current_wp, desired_lane_id)
    if target_base_wp is None:
        return current_wp

    next_points = target_base_wp.next(lookahead_m)
    if not next_points:
        return target_base_wp
    return min(next_points, key=lambda wp: abs(yaw_delta_deg(wp.transform.rotation.yaw, target_base_wp.transform.rotation.yaw)))


def compute_target_speed(args: argparse.Namespace, ego_vehicle: Any, front: FrontVehicleState) -> tuple[float, FrontVehicleState]:
    cruise_mps = args.target_speed_kmh / 3.6
    ego_speed = speed_mps(ego_vehicle)

    if front.actor is None or front.gap_m is None:
        return cruise_mps, front

    lead_speed = speed_mps(front.actor)
    desired_gap = args.min_gap + args.time_gap * ego_speed
    closing_speed = max(ego_speed - lead_speed, 0.0)
    ttc = front.gap_m / closing_speed if closing_speed > 0.1 else math.inf

    front.desired_gap_m = desired_gap
    front.ttc_s = ttc

    if front.gap_m < args.min_gap or ttc < 1.0:
        return 0.0, front

    if front.gap_m < desired_gap or ttc < 3.0:
        gap_ratio = clamp((front.gap_m - args.min_gap) / max(desired_gap - args.min_gap, 1.0), 0.0, 1.0)
        return min(cruise_mps, lead_speed + cruise_mps * gap_ratio * 0.55), front

    return cruise_mps, front


def lane_keep_steer(world_map: Any, ego_vehicle: Any) -> float:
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


def steer_to_target_waypoint(world_map: Any, ego_vehicle: Any, desired_lane_id: int) -> float:
    target_wp = target_lane_waypoint(world_map, ego_vehicle, desired_lane_id, lookahead_m=10.0)
    if target_wp is None:
        return lane_keep_steer(world_map, ego_vehicle)

    transform = ego_vehicle.get_transform()
    ego_location = transform.location
    target_location = target_wp.transform.location

    desired_yaw = math.atan2(target_location.y - ego_location.y, target_location.x - ego_location.x)
    vehicle_yaw = math.radians(transform.rotation.yaw)
    heading_error = math.atan2(math.sin(desired_yaw - vehicle_yaw), math.cos(desired_yaw - vehicle_yaw))

    right = transform.get_right_vector()
    delta = carla.Vector3D(
        target_location.x - ego_location.x,
        target_location.y - ego_location.y,
        target_location.z - ego_location.z,
    )
    lateral_error = dot2(delta, right)
    lane_heading_error = math.radians(yaw_delta_deg(target_wp.transform.rotation.yaw, transform.rotation.yaw))

    return clamp(1.2 * heading_error + 0.12 * lateral_error + 0.4 * lane_heading_error, -0.5, 0.5)


def set_spectator(world: Any, ego_vehicle: Any) -> None:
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


def obstacle_passed(ego_vehicle: Any, lead_vehicle: Any | None, margin_m: float) -> bool:
    if lead_vehicle is None:
        return True
    lead_transform = lead_vehicle.get_transform()
    ego_location = ego_vehicle.get_location()
    longitudinal = longitudinal_distance(lead_transform, ego_location)
    return longitudinal > margin_m


def compute_avoidance_target_speed(args: argparse.Namespace, state: str, ego_vehicle: Any, front: FrontVehicleState) -> tuple[float, FrontVehicleState]:
    cruise_mps = args.target_speed_kmh / 3.6

    if state == "follow_home":
        return compute_target_speed(args, ego_vehicle, front)

    maneuver_speed_kmh = min(args.target_speed_kmh, 28.0)
    maneuver_speed_mps = maneuver_speed_kmh / 3.6

    if state == "change_out":
        if front.actor is not None and front.gap_m is not None and front.gap_m < max(args.min_gap + 2.0, 8.0):
            return 0.0, front
        return maneuver_speed_mps, front

    if state == "pass_obstacle":
        return maneuver_speed_mps, front

    if state == "return_home":
        return min(cruise_mps, maneuver_speed_mps + 2.0), front

    return cruise_mps, front


def finite_or_blank(value: float | None, digits: int = 3) -> float | str:
    if value is None or not math.isfinite(value):
        return ""
    return round(value, digits)


def write_csv(rows: list[dict[str, Any]], output_path: Path) -> None:
    output_path.parent.mkdir(parents=True, exist_ok=True)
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
        "current_lane_id",
        "target_lane_id",
        "avoidance_state",
        "avoidance_cycle",
        "collision_count",
    ]
    with output_path.open("w", newline="", encoding="utf-8") as file:
        writer = csv.DictWriter(file, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(rows)


def write_summary(
    rows: list[dict[str, Any]],
    collision_events: list[dict[str, Any]],
    output_path: Path,
    requested_avoidance_count: int,
    completed_avoidance_count: int,
) -> None:
    output_path.parent.mkdir(parents=True, exist_ok=True)

    numeric_gaps = [float(row["front_gap_m"]) for row in rows if row["front_gap_m"] != ""]
    speeds = [float(row["speed_kmh"]) for row in rows]
    accelerations = [float(row["signed_accel_mps2"]) for row in rows]

    summary = {
        "frames": len(rows),
        "duration_s": rows[-1]["time_s"] if rows else 0.0,
        "max_speed_kmh": max(speeds) if speeds else 0.0,
        "min_front_gap_m": min(numeric_gaps) if numeric_gaps else None,
        "max_accel_mps2": max(accelerations) if accelerations else 0.0,
        "max_decel_mps2": min(accelerations) if accelerations else 0.0,
        "requested_avoidance_count": requested_avoidance_count,
        "completed_avoidance_count": completed_avoidance_count,
        "collision_count": len(collision_events),
        "collision_events": collision_events,
    }

    with output_path.open("w", encoding="utf-8") as file:
        json.dump(summary, file, indent=2, ensure_ascii=False)


def plot_rows(rows: list[dict[str, Any]], output_path: Path) -> bool:
    try:
        from plot_results import plot_rows as draw_rows
    except ImportError:
        return False

    draw_rows(numeric_rows_for_plot(rows), output_path)
    return True


def numeric_rows_for_plot(rows: list[dict[str, Any]]) -> list[dict[str, float]]:
    numeric_rows: list[dict[str, float]] = []
    for row in rows:
        numeric_rows.append(
            {
                key: (math.nan if value == "" else float(value))
                for key, value in row.items()
                if key
                not in {
                    "collision_count",
                    "current_lane_id",
                    "target_lane_id",
                    "avoidance_state",
                    "avoidance_cycle",
                }
            }
        )
    return numeric_rows


def run_experiment(args: argparse.Namespace) -> None:
    random.seed(args.seed)
    client = carla.Client(args.host, args.port)
    client.set_timeout(20.0)
    print(f"Connected to CARLA server at {args.host}:{args.port}")
    print(f"Client version: {client.get_client_version()}; server version: {client.get_server_version()}")

    if args.no_load_map:
        world = client.get_world()
        print(f"Using current world: {world.get_map().name}")
    else:
        print(f"Loading map: {args.map}")
        world = client.load_world(args.map)

    original_settings = world.get_settings()
    scenario: ScenarioActors | None = None
    collision_events: list[dict[str, Any]] = []
    rows: list[dict[str, Any]] = []
    completed_avoidances = 0
    live_plotter = None

    try:
        if args.live_plot:
            try:
                from plot_results import LivePlotter

                live_plotter = LivePlotter()
                print(f"Live plot enabled, refresh interval={max(args.live_plot_interval, 1)} frame(s)")
            except Exception as exc:
                print(f"Live plot initialization failed: {exc}")
                live_plotter = None

        settings = world.get_settings()
        settings.synchronous_mode = True
        settings.fixed_delta_seconds = args.fixed_delta
        world.apply_settings(settings)
        world.tick()

        scenario = spawn_scenario(world, args.lead_distance, collision_events)
        world.tick()
        set_spectator(world, scenario.ego_vehicle)

        controller = SpeedPidController()
        world_map = world.get_map()
        total_frames = int(args.duration / args.fixed_delta)
        avoidance_state = "follow_home"
        current_avoidance_cycle = 1
        lane_change_trigger_gap = max(args.min_gap + 8.0, min(args.lead_distance, 22.0))
        print(
            "Avoidance lanes:"
            f" home={scenario.home_lane_id}, avoid={scenario.avoid_lane_id},"
            f" direction={scenario.avoid_direction}, trigger_gap={lane_change_trigger_gap:.1f}m,"
            f" target_count={args.avoid_count}"
        )
        print(f"Running straight avoidance: {args.duration:.1f}s, {total_frames} frames")

        for frame in range(total_frames):
            if scenario.lead_vehicle is not None:
                scenario.lead_vehicle.apply_control(carla.VehicleControl(throttle=0.0, brake=1.0, hand_brake=True))

            vehicles = world.get_actors().filter("vehicle.*")
            current_wp = waypoint_for_actor(world_map, scenario.ego_vehicle)
            current_lane_id = int(current_wp.lane_id) if current_wp is not None else scenario.home_lane_id
            home_front = nearest_front_vehicle_in_lane(
                world_map,
                scenario.ego_vehicle,
                vehicles,
                scenario.home_lane_id,
            )

            if avoidance_state == "follow_home" and home_front.actor is not None and home_front.gap_m is not None:
                if home_front.gap_m <= lane_change_trigger_gap and lane_is_clear(
                    world_map,
                    scenario.ego_vehicle,
                    vehicles,
                    scenario.avoid_lane_id,
                    front_buffer=18.0,
                    rear_buffer=10.0,
                ):
                    avoidance_state = "change_out"
                    print(
                        f"Frame {frame}: lane change started, front_gap={home_front.gap_m:.2f}m,"
                        f" target_lane={scenario.avoid_lane_id}"
                    )

            if avoidance_state == "change_out" and current_lane_id == scenario.avoid_lane_id:
                avoidance_state = "pass_obstacle"
                print(f"Frame {frame}: entered avoidance lane {scenario.avoid_lane_id}")

            if avoidance_state == "pass_obstacle" and obstacle_passed(scenario.ego_vehicle, scenario.lead_vehicle, margin_m=10.0):
                if lane_is_clear(
                    world_map,
                    scenario.ego_vehicle,
                    vehicles,
                    scenario.home_lane_id,
                    front_buffer=15.0,
                    rear_buffer=8.0,
                ):
                    avoidance_state = "return_home"
                    print(f"Frame {frame}: passed obstacle, returning to lane {scenario.home_lane_id}")

            if avoidance_state == "return_home" and current_lane_id == scenario.home_lane_id:
                if obstacle_passed(scenario.ego_vehicle, scenario.lead_vehicle, margin_m=12.0):
                    completed_avoidances += 1
                    print(
                        f"Frame {frame}: returned to original lane {scenario.home_lane_id},"
                        f" completed={completed_avoidances}/{args.avoid_count}"
                    )
                    if completed_avoidances >= args.avoid_count:
                        avoidance_state = "finished"
                        destroy_actor_if_alive(scenario.lead_vehicle)
                        scenario.lead_vehicle = None
                    else:
                        if respawn_next_obstacle(world, scenario, args.lead_distance):
                            avoidance_state = "follow_home"
                            current_avoidance_cycle = completed_avoidances + 1
                            controller = SpeedPidController()
                        else:
                            if reset_scenario_for_next_cycle(world, scenario, args.lead_distance):
                                world.tick()
                                set_spectator(world, scenario.ego_vehicle)
                                avoidance_state = "follow_home"
                                current_avoidance_cycle = completed_avoidances + 1
                                controller = SpeedPidController()
                            else:
                                avoidance_state = "finished"
                                destroy_actor_if_alive(scenario.lead_vehicle)
                                scenario.lead_vehicle = None
                                print("No suitable location found for an additional obstacle. Finishing early.")

            desired_lane_id = scenario.home_lane_id if avoidance_state in ("follow_home", "return_home", "finished") else scenario.avoid_lane_id
            front_lane_id = scenario.home_lane_id if avoidance_state == "follow_home" else desired_lane_id
            front = nearest_front_vehicle_in_lane(
                world_map,
                scenario.ego_vehicle,
                vehicles,
                front_lane_id,
            )
            target_speed_mps, front = compute_avoidance_target_speed(args, avoidance_state, scenario.ego_vehicle, front)

            if (
                avoidance_state == "change_out"
                and current_lane_id == scenario.home_lane_id
                and home_front.actor is not None
                and home_front.gap_m is not None
                and home_front.gap_m < max(args.min_gap + 3.0, 10.0)
            ):
                target_speed_mps = min(target_speed_mps, 6.0 / 3.6)

            current_speed_mps = speed_mps(scenario.ego_vehicle)
            throttle, brake = controller.run_step(target_speed_mps, current_speed_mps, args.fixed_delta)
            steer = steer_to_target_waypoint(world_map, scenario.ego_vehicle, desired_lane_id)

            scenario.ego_vehicle.apply_control(
                carla.VehicleControl(throttle=throttle, brake=brake, steer=steer, hand_brake=False)
            )
            world.tick()

            if frame % 20 == 0:
                set_spectator(world, scenario.ego_vehicle)

            rows.append(
                {
                    "time_s": round((frame + 1) * args.fixed_delta, 3),
                    "speed_kmh": round(speed_mps(scenario.ego_vehicle) * 3.6, 3),
                    "target_speed_kmh": round(target_speed_mps * 3.6, 3),
                    "signed_accel_mps2": round(signed_acceleration_mps2(scenario.ego_vehicle), 4),
                    "throttle": round(throttle, 4),
                    "brake": round(brake, 4),
                    "steer": round(steer, 4),
                    "front_gap_m": finite_or_blank(front.gap_m, 3),
                    "desired_gap_m": finite_or_blank(front.desired_gap_m, 3),
                    "ttc_s": finite_or_blank(front.ttc_s, 3),
                    "current_lane_id": current_lane_id,
                    "target_lane_id": desired_lane_id,
                    "avoidance_state": avoidance_state,
                    "avoidance_cycle": current_avoidance_cycle,
                    "collision_count": len(collision_events),
                }
            )

            if live_plotter is not None and ((frame + 1) % max(args.live_plot_interval, 1) == 0 or frame == total_frames - 1):
                live_plotter.update(numeric_rows_for_plot(rows))

    finally:
        if rows:
            csv_path = Path(args.csv)
            summary_path = Path(args.summary)
            write_csv(rows, csv_path)
            write_summary(rows, collision_events, summary_path, args.avoid_count, completed_avoidances)
            print(f"CSV saved to: {csv_path}")
            print(f"Summary saved to: {summary_path}")

            plot_path = Path(args.plot)
            if live_plotter is not None:
                try:
                    live_plotter.save(plot_path)
                    print(f"Plot saved to: {plot_path}")
                except Exception as exc:
                    print(f"Live plot save failed: {exc}")
                finally:
                    live_plotter.close()
            elif not args.no_plot:
                if plot_rows(rows, plot_path):
                    print(f"Plot saved to: {plot_path}")
                else:
                    print("matplotlib is not available; CSV was saved, but PNG plotting was skipped.")

        if scenario is not None:
            for actor in (scenario.collision_sensor, scenario.ego_vehicle, scenario.lead_vehicle):
                if actor is not None and actor.is_alive:
                    actor.destroy()

        try:
            world.apply_settings(original_settings)
        except Exception:
            pass


def main() -> None:
    args = parse_args()
    carla_root = import_carla(args)
    if carla_root is not None:
        print(f"Detected CARLA root: {carla_root}")
    run_experiment(args)


if __name__ == "__main__":
    main()
