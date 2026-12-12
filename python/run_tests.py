#!/usr/bin/env python3

import argparse
import os
import subprocess
import json
import pandas as pd
import scipy as sp
from scipy.spatial.transform import Rotation
import numpy as np
from matplotlib import pyplot as plt
from pathlib import Path
from make_figures import save_latex_figure, figure_config_init
from tqdm import tqdm

BUILD_CMD = "./run_test.sh -t Release --lto --no-run"
RUN_CMD = "./build/Release/ahrs-run "

g_world = np.array([0, 0, 1])


def gravity_from_quat(q_wxyz):
    q_xyzw = q_wxyz[:, [1, 2, 3, 0]]  # scipy wants x,y,z,w
    R = Rotation.from_quat(q_xyzw)
    return R.inv().apply(g_world)


filters = [
    "Mahony",
    "AQUA",
    "Madgwick",
    "EKF",
]

PALETTE = {
    "main": ["#1f77b4", "#d62728", "#2ca02c", "#9467bd"],
    "ref": ["#7ab8e8", "#f4908f", "#8dd58d", "#c9aee3"],
}

REF_COLUMNS = [
    "Time_s",
    "q_W",
    "q_X",
    "q_Y",
    "q_Z",
    "Acc_X",
    "Acc_Y",
    "Acc_Z",
    "Gyro_X",
    "Gyro_Y",
    "Gyro_Z",
    "Mag_X",
    "Mag_Y",
    "Mag_Z",
]

sampling_time_comparison_groups = [
    [
        "jerkxy", "jerkxy_calibrated_data_dec_2", "jerkxy_calibrated_data_dec_4", "jerkxy_calibrated_data_dec_8",
        "jerkxy_calibrated_data_dec_16", "jerkxy_calibrated_data_dec_32"
    ],
    [
        "krad", "krad_calibrated_data_dec_2", "krad_calibrated_data_dec_4", "krad_calibrated_data_dec_8",
        "krad_calibrated_data_dec_16", "krad_calibrated_data_dec_32"
    ],
    [
        "rotonly", "rotonly_calibrated_data_dec_2", "rotonly_calibrated_data_dec_4", "rotonly_calibrated_data_dec_8",
        "rotonly_calibrated_data_dec_16", "rotonly_calibrated_data_dec_32"
    ],
]

optimization_data_set = ["jerkxy", "krad", "rotonly"]


def calculate_error_summary(df_ahrs, df_ref) -> dict:
    g_ref = gravity_from_quat(df_ref[["q_W", "q_X", "q_Y", "q_Z"]].to_numpy())
    g_ahrs = gravity_from_quat(df_ahrs[["W", "X", "Y", "Z"]].to_numpy())

    g_ref /= np.linalg.norm(g_ref, axis=1, keepdims=True)
    g_ahrs /= np.linalg.norm(g_ahrs, axis=1, keepdims=True)

    dot = np.sum(g_ref * g_ahrs, axis=1)

    err_angle = np.rad2deg(np.arccos(np.clip(dot, -1.0, 1.0)))

    Ts = np.mean(np.diff(df_ref["Time_s"]))

    return {
        "samples": len(err_angle),
        "ts": float(Ts),
        "duration_s": float(df_ref["Time_s"].iloc[-1] - df_ref["Time_s"].iloc[0]),
        "mean_deg": float(np.mean(err_angle)),
        "max_deg": float(np.max(err_angle)),
        "std_deg": float(np.std(err_angle)),
        "rms_deg": float(np.sqrt(np.mean(err_angle**2))),
        "median_deg": float(np.median(err_angle)),
        "p95_deg": float(np.percentile(err_angle, 95)),
    }


def save_test_summary(
    output_dir: Path,
    test_cfg: dict,
    results: dict,
):
    summary = {
        "test_name": test_cfg["name"],
        "input": test_cfg["input"],
        "skip_s": test_cfg["skip"],
        "filters": results,
    }

    with open(output_dir / "summary.json", "w") as f:
        json.dump(summary, f, indent=4)


def gravity_error_components(g_ref, g_ahrs):
    cross = np.cross(g_ahrs, g_ref)
    sin_angle = np.linalg.norm(cross, axis=1)
    cos_angle = np.sum(g_ahrs * g_ref, axis=1)

    angle = np.arctan2(sin_angle, cos_angle)

    scale = np.divide(
        angle,
        sin_angle,
        out=np.ones_like(angle),
        where=sin_angle > 1e-10,
    )

    return np.rad2deg(cross * scale[:, None])


def make_figures(name, df_ahrs, df_ref, output_dir):

    g_ref = gravity_from_quat(df_ref[["q_W", "q_X", "q_Y", "q_Z"]].to_numpy())
    g_ahrs = gravity_from_quat(df_ahrs[["W", "X", "Y", "Z"]].to_numpy())

    pitch_ref = np.arctan2(-g_ref[:, 0], np.sqrt(g_ref[:, 1]**2 + g_ref[:, 2]**2))
    roll_ref = np.arctan2(g_ref[:, 1], g_ref[:, 2])

    pitch_ahrs = np.arctan2(-g_ahrs[:, 0], np.sqrt(g_ahrs[:, 1]**2 + g_ahrs[:, 2]**2))
    roll_ahrs = np.arctan2(g_ahrs[:, 1], g_ahrs[:, 2])

    # pitch_ahrs = np.unwrap(pitch_ahrs)
    # roll_ahrs = np.unwrap(roll_ahrs)

    g_ref_unit = g_ref / np.linalg.norm(g_ref, axis=1, keepdims=True)
    g_ahrs_unit = g_ahrs / np.linalg.norm(g_ahrs, axis=1, keepdims=True)

    dot = np.sum(g_ref_unit * g_ahrs_unit, axis=1)
    err_angle = np.rad2deg(np.arccos(np.clip(dot, -1.0, 1.0)))

    err_vec = gravity_error_components(g_ref, g_ahrs)

    err_roll = err_vec[:, 0]
    err_pitch = err_vec[:, 1]

    err_angle_2 = np.linalg.norm(err_vec, axis=1)

    err_avg = np.mean(err_angle)
    err_max = np.max(err_angle)
    err_std = np.std(err_angle)
    err_rms = np.sqrt(np.mean(err_angle**2))

    err_text_str = (f"Mean: {err_avg:.4f} deg\n"
                    f"Max: {err_max:.4f} deg\n"
                    f"Std: {err_std:.4f} deg\n"
                    f"RMS: {err_rms:.4f} deg")

    # -------------------------------
    # Plot
    # -------------------------------
    fig, ax = plt.subplots(2, 1, sharex=True)

    # ax[0].set_prop_cycle(color=PALETTE["main"])
    # ax[0].plot(
    #     df_ref["Time_s"],
    #     df_ahrs[["W", "X", "Y", "Z"]],
    # )
    # ax[0].set_prop_cycle(color=PALETTE["ref"])
    # ax[0].plot(
    #     df_ref["Time_s"],
    #     df_ref[["q_W", "q_X", "q_Y", "q_Z"]],
    #     "--",
    # )
    # ax[0].set_ylabel("Quaternion Components")
    # ax[0].legend(["W", "X", "Y", "Z"])
    # ax[0].grid(True)

    ax[0].plot(df_ref["Time_s"], err_angle)
    ax[0].set_title(f"Error norm")
    props = dict(boxstyle='round', facecolor='lightgray', alpha=0.5)
    ax[0].text(0.85, 0.95, err_text_str, transform=ax[0].transAxes, verticalalignment="top", bbox=props)
    ax[0].grid(True)

    ax[1].plot(df_ref["Time_s"], err_pitch, label="Y error", color=PALETTE["main"][0])
    ax[1].plot(df_ref["Time_s"], err_roll, label="X error", color=PALETTE["main"][1])
    ax[1].set_xlabel("Time (s)")
    ax[1].set_title(f"X and Y error components")
    ax[1].legend()
    ax[1].grid(True)

    fig.supylabel("Angle error (deg)")
    fig.align_labels(ax)
    fig.tight_layout()
    save_latex_figure(fig, output_dir / f"{name}_comparison.pdf", width_fraction=1.0)


def run_test():
    tests_files = [f.resolve() for f in Path("./ahrs_tests").glob("*.json")]
    print(f"Found {len(tests_files)} test files.")

    os.chdir(Path("../DSP-lib"))
    print(os.getcwd())
    subprocess.run(BUILD_CMD, shell=True, check=True)

    for tf in tqdm(tests_files, desc="Running tests"):
        subprocess.run(RUN_CMD + str(tf), shell=True, check=True)


def generate_single_results():
    tests_files = [f.resolve() for f in Path("./ahrs_tests").glob("*.json")]
    print(f"Found {len(tests_files)} test files.")

    os.chdir(Path("../DSP-lib"))

    for tf in tqdm(tests_files, desc="Generating results for each test"):

        test_cfg = json.load(open(tf, "r"))

        result_dir = Path("./python/ahrs_tests/output") / test_cfg["name"]

        output_dir = Path("../python/ahrs_results") / test_cfg["name"]
        output_dir.mkdir(parents=True, exist_ok=True)

        results = {}

        for filter_name in filters:
            result_file = (result_dir / f"{filter_name.lower()}.csv").resolve()

            ref_file = Path(test_cfg["input"]).resolve()

            df_ahrs = pd.read_csv(result_file, sep=",", names=["W", "X", "Y", "Z"])

            df_ref = pd.read_csv(ref_file, sep=";", skiprows=2, names=REF_COLUMNS)

            keep = df_ref["Time_s"] > test_cfg["skip"]

            df_ref_trimmed = df_ref[keep].reset_index(drop=True)
            df_ahrs_trimmed = df_ahrs[keep].reset_index(drop=True)

            make_figures(filter_name, df_ahrs, df_ref, output_dir)

            make_figures(filter_name + "_trimmed", df_ahrs_trimmed, df_ref_trimmed, output_dir)

            results[filter_name] = {
                "full": calculate_error_summary(df_ahrs, df_ref),
                "trimmed": calculate_error_summary(df_ahrs_trimmed, df_ref_trimmed),
            }

        save_test_summary(output_dir, test_cfg, results)


def generate_grouped_results():

    for group in tqdm(sampling_time_comparison_groups, desc="Generating grouped results"):

        figures = {
            "aqua": plt.subplots(),
            "mahony": plt.subplots(),
            "madgwick": plt.subplots(),
            "ekf": plt.subplots(),
        }

        for test in group:
            test_cfg_path = (Path("./ahrs_tests") / f"{test}.json").resolve()
            test_cfg = json.load(open(test_cfg_path, "r"))

            result_dir = Path("../DSP-lib/python/ahrs_tests/output") / test_cfg["name"]

            for filter_name in filters:
                result_file = (result_dir / f"{filter_name.lower()}.csv").resolve()

                ref_file = Path(test_cfg["input"]).resolve()

                df_ahrs = pd.read_csv(result_file, sep=",", names=["W", "X", "Y", "Z"])

                df_ref = pd.read_csv(ref_file, sep=";", skiprows=2, names=REF_COLUMNS)

                keep = df_ref["Time_s"] > test_cfg["skip"]

                df_ref_trimmed = df_ref[keep].reset_index(drop=True)
                df_ahrs_trimmed = df_ahrs[keep].reset_index(drop=True)

                g_ref = gravity_from_quat(df_ref_trimmed[["q_W", "q_X", "q_Y", "q_Z"]].to_numpy())
                g_ahrs = gravity_from_quat(df_ahrs_trimmed[["W", "X", "Y", "Z"]].to_numpy())

                err_vec = gravity_error_components(g_ref, g_ahrs)

                err_roll = err_vec[:, 0]
                err_pitch = err_vec[:, 1]

                err_angle = np.linalg.norm(err_vec, axis=1)

                Fs = 1.0 / np.mean(np.diff(df_ref_trimmed["Time_s"]))

                fig, ax = figures[filter_name.lower()]
                ax.plot(df_ref_trimmed["Time_s"], err_angle, label=f"Fs={Fs:.2f} Hz")

        for key, (fig, ax) in figures.items():
            ax.set_xlabel("Time (s)")
            ax.set_ylabel("Angle error (deg)")
            ax.legend()
            ax.grid(True)

            save_latex_figure(fig,
                              Path("../python/ahrs_results") / Path(f"{group[0]}") / f"grouped_{key}.pdf",
                              width_fraction=1.0)


def optimize_filter_parameters():
    pass


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Run AHRS tests")
    parser.add_argument("--run", action="store_true", help="Run the tests")
    parser.add_argument("--single", action="store_true", help="Generate single results for a specific test")
    parser.add_argument("--gr", action="store_true", help="Generate grouped results")
    parser.add_argument("--optimize", action="store_true", help="Optimize filter parameters")

    figure_config_init()

    if (parser.parse_args().run):
        run_test()

    if (parser.parse_args().single):
        generate_single_results()

    if (parser.parse_args().gr):
        generate_grouped_results()
