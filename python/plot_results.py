#!/usr/bin/env python3
"""Plot CARLA straight-avoidance CSV output."""

from __future__ import annotations

import argparse
import csv
import math
from pathlib import Path


PROJECT_ROOT = Path(__file__).resolve().parents[1]
DEFAULT_CSV = PROJECT_ROOT / "python" / "output" / "straight_avoidance_log.csv"
DEFAULT_PLOT = PROJECT_ROOT / "python" / "output" / "straight_avoidance_curve.png"


def series_from_rows(rows: list[dict[str, float]]) -> dict[str, list[float]]:
    return {
        "time_s": [row["time_s"] for row in rows],
        "speed_kmh": [row["speed_kmh"] for row in rows],
        "target_speed_kmh": [row["target_speed_kmh"] for row in rows],
        "signed_accel_mps2": [row["signed_accel_mps2"] for row in rows],
        "throttle": [row["throttle"] for row in rows],
        "brake": [row["brake"] for row in rows],
        "front_gap_m": [row["front_gap_m"] for row in rows],
    }


class LivePlotter:
    """Display speed/acceleration curves while the simulation is running."""

    def __init__(self, title: str = "CARLA straight avoidance live curves") -> None:
        import matplotlib.pyplot as plt

        self.plt = plt
        self.title = title
        self.plt.ion()
        self.fig, self.axes = self.plt.subplots(4, 1, figsize=(11, 10), sharex=True)

        speed_line, = self.axes[0].plot([], [], label="ego speed")
        target_line, = self.axes[0].plot([], [], "--", label="target speed")
        self.axes[0].set_ylabel("km/h")
        self.axes[0].legend(loc="best")
        self.axes[0].grid(True)

        accel_line, = self.axes[1].plot([], [], color="tab:orange", label="signed acceleration")
        self.axes[1].axhline(0.0, color="black", linewidth=0.8)
        self.axes[1].set_ylabel("m/s^2")
        self.axes[1].legend(loc="best")
        self.axes[1].grid(True)

        throttle_line, = self.axes[2].plot([], [], label="throttle")
        brake_line, = self.axes[2].plot([], [], label="brake")
        self.axes[2].set_ylabel("control")
        self.axes[2].legend(loc="best")
        self.axes[2].grid(True)

        gap_line, = self.axes[3].plot([], [], color="tab:green", label="front gap")
        self.axes[3].set_ylabel("m")
        self.axes[3].set_xlabel("time (s)")
        self.axes[3].legend(loc="best")
        self.axes[3].grid(True)

        self.lines = {
            "speed_kmh": speed_line,
            "target_speed_kmh": target_line,
            "signed_accel_mps2": accel_line,
            "throttle": throttle_line,
            "brake": brake_line,
            "front_gap_m": gap_line,
        }

        self.fig.suptitle(self.title)
        self.fig.tight_layout()
        self.fig.canvas.draw()
        self.fig.canvas.flush_events()

    def update(self, rows: list[dict[str, float]]) -> None:
        if not rows:
            return

        series = series_from_rows(rows)
        time_s = series["time_s"]

        self.lines["speed_kmh"].set_data(time_s, series["speed_kmh"])
        self.lines["target_speed_kmh"].set_data(time_s, series["target_speed_kmh"])
        self.lines["signed_accel_mps2"].set_data(time_s, series["signed_accel_mps2"])
        self.lines["throttle"].set_data(time_s, series["throttle"])
        self.lines["brake"].set_data(time_s, series["brake"])
        self.lines["front_gap_m"].set_data(time_s, series["front_gap_m"])

        for axis in self.axes:
            axis.relim()
            axis.autoscale_view()

        self.fig.canvas.draw_idle()
        self.fig.canvas.flush_events()
        self.plt.pause(0.001)

    def save(self, plot_path: Path) -> None:
        plot_path.parent.mkdir(parents=True, exist_ok=True)
        self.fig.savefig(str(plot_path), dpi=160)

    def close(self) -> None:
        self.plt.ioff()
        self.plt.close(self.fig)


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--csv", default=str(DEFAULT_CSV), help="Input CSV path.")
    parser.add_argument("--plot", default=str(DEFAULT_PLOT), help="Output PNG path.")
    return parser.parse_args()


def to_float(value: str) -> float:
    if value == "":
        return math.nan
    return float(value)


def read_rows(csv_path: Path) -> list[dict[str, float]]:
    rows: list[dict[str, float]] = []
    with csv_path.open("r", newline="", encoding="utf-8") as file:
        reader = csv.DictReader(file)
        for raw in reader:
            rows.append({key: to_float(value) for key, value in raw.items()})
    if not rows:
        raise RuntimeError(f"No data rows found in {csv_path}")
    return rows


def plot_rows(rows: list[dict[str, float]], plot_path: Path) -> None:
    import matplotlib.pyplot as plt

    series = series_from_rows(rows)
    time_s = series["time_s"]
    speed = series["speed_kmh"]
    target_speed = series["target_speed_kmh"]
    acceleration = series["signed_accel_mps2"]
    throttle = series["throttle"]
    brake = series["brake"]
    front_gap = series["front_gap_m"]

    plot_path.parent.mkdir(parents=True, exist_ok=True)

    fig, axes = plt.subplots(4, 1, figsize=(11, 10), sharex=True)

    axes[0].plot(time_s, speed, label="ego speed")
    axes[0].plot(time_s, target_speed, "--", label="target speed")
    axes[0].set_ylabel("km/h")
    axes[0].legend(loc="best")
    axes[0].grid(True)

    axes[1].plot(time_s, acceleration, color="tab:orange", label="signed acceleration")
    axes[1].axhline(0.0, color="black", linewidth=0.8)
    axes[1].set_ylabel("m/s^2")
    axes[1].legend(loc="best")
    axes[1].grid(True)

    axes[2].plot(time_s, throttle, label="throttle")
    axes[2].plot(time_s, brake, label="brake")
    axes[2].set_ylabel("control")
    axes[2].legend(loc="best")
    axes[2].grid(True)

    axes[3].plot(time_s, front_gap, color="tab:green", label="front gap")
    axes[3].set_ylabel("m")
    axes[3].set_xlabel("time (s)")
    axes[3].legend(loc="best")
    axes[3].grid(True)

    fig.suptitle("CARLA straight longitudinal avoidance")
    fig.tight_layout()
    fig.savefig(str(plot_path), dpi=160)
    plt.close(fig)


def main() -> None:
    args = parse_args()
    csv_path = Path(args.csv)
    plot_path = Path(args.plot)
    rows = read_rows(csv_path)
    plot_rows(rows, plot_path)
    print(f"Plot saved to: {plot_path}")


if __name__ == "__main__":
    main()
