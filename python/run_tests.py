#!/usr/bin/env python3

import argparse
import os
import subprocess
import json
import tempfile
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
    q_xyzw = np.asarray(q_wxyz, dtype=np.float64)[:, [1, 2, 3, 0]]

    # Replace invalid zero quaternions with identity
    invalid = np.linalg.norm(q_xyzw, axis=1) < 1e-6
    q_xyzw[invalid] = [0.0, 0.0, 0.0, 1.0]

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

# sampling_time_comparison_groups = [
#     [
#         "jerkxy", "jerkxy_calibrated_data_dec_2", "jerkxy_calibrated_data_dec_4", "jerkxy_calibrated_data_dec_8",
#         "jerkxy_calibrated_data_dec_16", "jerkxy_calibrated_data_dec_32"
#     ],
#     [
#         "krad", "krad_calibrated_data_dec_2", "krad_calibrated_data_dec_4", "krad_calibrated_data_dec_8",
#         "krad_calibrated_data_dec_16", "krad_calibrated_data_dec_32"
#     ],
#     [
#         "rotonly", "rotonly_calibrated_data_dec_2", "rotonly_calibrated_data_dec_4", "rotonly_calibrated_data_dec_8",
#         "rotonly_calibrated_data_dec_16", "rotonly_calibrated_data_dec_32"
#     ],
# ]

sampling_time_comparison_groups = [
    ["jerkxy", "jerkxy_calibrated_data_dec_4", "jerkxy_calibrated_data_dec_16", "jerkxy_calibrated_data_dec_32"],
    ["krad", "krad_calibrated_data_dec_4", "krad_calibrated_data_dec_16", "krad_calibrated_data_dec_32"],
    ["rotonly", "rotonly_calibrated_data_dec_4", "rotonly_calibrated_data_dec_16", "rotonly_calibrated_data_dec_32"],
]

filter_comparison_groups = ["jerkxy", "krad", "rotonly", "jerkxy_no_calib", "krad_no_calib", "rotonly_no_calib"]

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
        "p99_deg": float(np.percentile(err_angle, 99)),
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

    # ax[2].set_prop_cycle(color=PALETTE["main"])
    # ax[2].plot(
    #     df_ref["Time_s"],
    #     df_ahrs[["W", "X", "Y", "Z"]],
    # )
    # ax[2].set_prop_cycle(color=PALETTE["ref"])
    # ax[2].plot(
    #     df_ref["Time_s"],
    #     df_ref[["q_W", "q_X", "q_Y", "q_Z"]],
    #     "--",
    # )
    # ax[2].set_ylabel("Quaternion Components")
    # ax[2].legend(["W", "X", "Y", "Z"])
    # ax[2].grid(True)

    ax[0].plot(df_ref["Time_s"], err_angle)
    ax[0].set_title(f"Error norm")
    # props = dict(boxstyle='round', facecolor='lightgray', alpha=0.5)
    # ax[0].text(0.85, 0.95, err_text_str, transform=ax[0].transAxes, verticalalignment="top", bbox=props)
    ax[0].grid(True)

    ax[1].plot(df_ref["Time_s"], err_pitch, label="Y error", color=PALETTE["main"][0])
    ax[1].plot(df_ref["Time_s"], err_roll, label="X error", color=PALETTE["main"][1])
    ax[1].set_xlabel("Time [s]")
    ax[1].set_title(f"X and Y error components")
    ax[1].legend()
    ax[1].grid(True)

    fig.supylabel("Angle error [deg]")
    fig.align_labels(ax)
    fig.tight_layout()
    save_latex_figure(fig, output_dir / f"{name}_comparison.pdf", width_fraction=1.0)

    fig, ax = plt.subplots()
    ax.set_prop_cycle(color=PALETTE["main"])
    ax.plot(df_ref["Time_s"], g_ahrs, label="AHRS")

    ax.set_prop_cycle(color=PALETTE["ref"])
    ax.plot(df_ref["Time_s"], g_ref, label="Reference", linestyle="--")
    ax.set_xlabel("Time [s]")
    ax.set_ylabel("Gravity vector components")
    ax.legend(["AHRS X", "AHRS Y", "AHRS Z", "Ref X", "Ref Y", "Ref Z"])
    ax.grid(True)
    save_latex_figure(fig, output_dir / f"{name}_gravity.pdf", width_fraction=1.0)


def run_test():
    tests_files = [f.resolve() for f in Path("./ahrs_tests").glob("*.json")]
    print(f"Found {len(tests_files)} test files.")

    os.chdir(Path("../DSP-lib"))
    print(os.getcwd())
    subprocess.run(BUILD_CMD, shell=True, check=True)

    for tf in tqdm(tests_files, desc="Running tests"):
        subprocess.run(RUN_CMD + str(tf), shell=True, check=True)


def estimate_gravity_alignment(acc_static):
    # Average static acceleration
    a = np.mean(acc_static, axis=0)
    a /= np.linalg.norm(a)

    # Expected acceleration direction
    target = np.array([0.0, 0.0, 1.0])

    # Minimum-angle alignment
    alignment, _ = sp.spatial.transform.Rotation.align_vectors(target.reshape(1, 3), a.reshape(1, 3))

    return alignment


def apply_alignment(q, alignment):
    q_xyzw = np.asarray(q, dtype=np.float64)[:, [1, 2, 3, 0]]

    rotations = sp.spatial.transform.Rotation.from_quat(q_xyzw)

    corrected = rotations * alignment

    return corrected.as_quat()[:, [1, 2, 3, 0]]


repoimu_alignement_map = {
    "Segment_1": None,
    "Segment_2": None,
    "Segment_3": None,
}


def generate_single_results(plot: bool = True):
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

            alignement_key = "Segment_1"
            for key in repoimu_alignement_map.keys():
                if test_cfg["input"].find(key) != -1:
                    alignement_key = key
                    break

            alignement = repoimu_alignement_map[alignement_key]

            if alignement is None and test_cfg["input"].find("Static") != -1:
                g = df_ref[["Acc_X", "Acc_Y", "Acc_Z"]].to_numpy()

                alignement = estimate_gravity_alignment(g)
                repoimu_alignement_map[alignement_key] = alignement
                #print(f"Estimated alignment for {filter_name}: {alignement.as_quat(scalar_first=True)}")

            if alignement and test_cfg["input"].find("Pendulum") != -1:
                df_ahrs_trimmed[["W", "X", "Y",
                                 "Z"]] = apply_alignment(df_ahrs_trimmed[["W", "X", "Y", "Z"]].to_numpy(), alignement)
                df_ahrs[["W", "X", "Y", "Z"]] = apply_alignment(df_ahrs[["W", "X", "Y", "Z"]].to_numpy(), alignement)

            if plot:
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
            ax.set_xlabel("Time [s]")
            ax.set_ylabel("Angle error [deg]")
            ax.legend()
            ax.grid(True)

            save_latex_figure(fig,
                              Path("../python/ahrs_results") / Path(f"{group[0]}") / f"grouped_{key}.pdf",
                              width_fraction=1.0)

    for test in filter_comparison_groups:

        fig, ax = plt.subplots()

        fig2, ax2 = plt.subplots(4, 1, sharex=True)

        test_cfg_path = (Path("./ahrs_tests") / f"{test}.json").resolve()
        test_cfg = json.load(open(test_cfg_path, "r"))

        result_dir = Path("../DSP-lib/python/ahrs_tests/output") / test_cfg["name"]

        for filter_name in filters:
            result_file = (result_dir / f"{filter_name.lower()}.csv").resolve()

            ref_file = Path(test_cfg["input"]).resolve()

            df_ahrs = pd.read_csv(result_file, sep=",", names=["W", "X", "Y", "Z"])

            df_ref = pd.read_csv(ref_file, sep=";", skiprows=2, names=REF_COLUMNS)

            skip = test_cfg["skip"]
            start_idx = df_ref["Time_s"].searchsorted(skip, side="left")

            df_ref_trimmed = df_ref.iloc[start_idx:].reset_index(drop=True)
            df_ahrs_trimmed = df_ahrs.iloc[start_idx:].reset_index(drop=True)

            g_ref = gravity_from_quat(df_ref_trimmed[["q_W", "q_X", "q_Y", "q_Z"]].to_numpy())
            g_ahrs = gravity_from_quat(df_ahrs_trimmed[["W", "X", "Y", "Z"]].to_numpy())

            err_vec = gravity_error_components(g_ref, g_ahrs)

            dot = np.sum(g_ref * g_ahrs, axis=1)
            err_angle = np.rad2deg(np.arccos(np.clip(dot, -1.0, 1.0)))

            ax.plot(df_ref_trimmed["Time_s"], err_angle, label=f"{filter_name}")
            ax2[filters.index(filter_name)].plot(df_ref_trimmed["Time_s"], err_angle, label=f"{filter_name}")
            ax2[filters.index(filter_name)].grid(True)
            ax2[filters.index(filter_name)].legend()

        fig.tight_layout()
        ax.set_xlabel("Time [s]")
        ax.set_ylabel("Angle error [deg]")
        ax.legend()
        ax.grid(True)
        save_latex_figure(fig, Path("../python/ahrs_results") / Path(f"{test}") / f"{test}_grouped_filters.pdf")

        ax2[-1].set_xlabel("Time [s]")
        fig2.supylabel("Angle error [deg]")
        fig2.tight_layout()
        fig2.tight_layout()
        save_latex_figure(fig2, Path("../python/ahrs_results") / Path(f"{test}") / f"{test}_grouped_filters_sub.pdf")

    fig, ax = plt.subplots(3, 1)

    result_dir = Path("../DSP-lib/python/ahrs_tests/output")

    rotonly_ahrs = pd.read_csv(result_dir / "rotonly" / "aqua.csv", sep=",", names=["W", "X", "Y", "Z"])
    rotonly_ahrs_acc_cutoff = pd.read_csv(result_dir / "rotonly_aqua_acc_cutoff" / "aqua.csv",
                                          sep=",",
                                          names=["W", "X", "Y", "Z"])
    rotonly_ref = pd.read_csv(Path("../python/tmp/STBOX_00009/synced_data.csv"), sep=";", skiprows=2, names=REF_COLUMNS)

    krad_ahrs = pd.read_csv(result_dir / "krad" / "aqua.csv", sep=",", names=["W", "X", "Y", "Z"])
    krad_ahrs_acc_cutoff = pd.read_csv(result_dir / "krad_aqua_acc_cutoff" / "aqua.csv",
                                       sep=",",
                                       names=["W", "X", "Y", "Z"])
    krad_ref = pd.read_csv(Path("../python/tmp/STBOX_00011/synced_data.csv"), sep=";", skiprows=2, names=REF_COLUMNS)

    jerkxy_ahrs = pd.read_csv(result_dir / "jerkxy" / "aqua.csv", sep=",", names=["W", "X", "Y", "Z"])
    jerkxy_ahrs_acc_cutoff = pd.read_csv(result_dir / "jerkxy_aqua_acc_cutoff" / "aqua.csv",
                                         sep=",",
                                         names=["W", "X", "Y", "Z"])
    jerkxy_ref = pd.read_csv(Path("../python/tmp/STBOX_00012/synced_data.csv"), sep=";", skiprows=2, names=REF_COLUMNS)

    data = [rotonly_ahrs, krad_ahrs, jerkxy_ahrs]
    data_acc_cutoff = [rotonly_ahrs_acc_cutoff, krad_ahrs_acc_cutoff, jerkxy_ahrs_acc_cutoff]
    data_ref = [rotonly_ref, krad_ref, jerkxy_ref]

    for i in range(3):

        skip = 30
        start_idx = data_ref[i]["Time_s"].searchsorted(skip, side="left")

        df_ref = data_ref[i].iloc[start_idx:].reset_index(drop=True)
        df_ahrs = data[i].iloc[start_idx:].reset_index(drop=True)
        df_acc_cutoff = data_acc_cutoff[i].iloc[start_idx:].reset_index(drop=True)

        g_ref = gravity_from_quat(df_ref[["q_W", "q_X", "q_Y", "q_Z"]].to_numpy())
        g_ahrs = gravity_from_quat(df_ahrs[["W", "X", "Y", "Z"]].to_numpy())
        g_acc_cutoff = gravity_from_quat(df_acc_cutoff[["W", "X", "Y", "Z"]].to_numpy())

        err_vec = gravity_error_components(g_ref, g_ahrs)
        err_vec_acc_cutoff = gravity_error_components(g_ref, g_acc_cutoff)

        err_angle = np.linalg.norm(err_vec, axis=1)
        err_angle_acc_cutoff = np.linalg.norm(err_vec_acc_cutoff, axis=1)

        ax[i].plot(df_ref["Time_s"], err_angle, label=f"Adaptive gain off")
        ax[i].plot(df_ref["Time_s"], err_angle_acc_cutoff, label=f"Adaptive gain on")
        ax[i].grid(True)
        ax[i].legend(loc="upper left")
        ax[i].set_ylabel(f"Robot {i + 1}")

    ax[2].set_xlabel("Time [s]")
    fig.align_labels(ax)
    fig.supylabel("Angle error [deg]")
    fig.tight_layout()
    save_latex_figure(fig, Path("../python/ahrs_results") / Path(f"grouped_acc_cutoff.pdf"), width_fraction=1.0)

    dec_summaries = {
        "robot3": [
            "jerkxy", "jerkxy_calibrated_data_dec_2", "jerkxy_calibrated_data_dec_4", "jerkxy_calibrated_data_dec_8",
            "jerkxy_calibrated_data_dec_16", "jerkxy_calibrated_data_dec_32"
        ],
        "robot2": [
            "krad", "krad_calibrated_data_dec_2", "krad_calibrated_data_dec_4", "krad_calibrated_data_dec_8",
            "krad_calibrated_data_dec_16", "krad_calibrated_data_dec_32"
        ],
        "robot1": [
            "rotonly", "rotonly_calibrated_data_dec_2", "rotonly_calibrated_data_dec_4",
            "rotonly_calibrated_data_dec_8", "rotonly_calibrated_data_dec_16", "rotonly_calibrated_data_dec_32"
        ],
    }

    for key, tests in dec_summaries.items():
        dec_jsons = []

        for test in tests:
            test_cfg_path = (Path("./ahrs_results") / f"{test}" / f"summary.json").resolve()

            dec_jsons.append(json.load(open(test_cfg_path, "r")))

        with open(Path("./ahrs_results") / f"{key}_dec_summary.json", "w") as f:
            json.dump({"tests": dec_jsons}, f, indent=4)


OPTIMIZATION_CONFIG = {
    "madgwick": {
        "beta": (-4, 0),
    },
    "mahony": {
        "kp": (-4, 1),
    },
    "aqua": {
        "alpha": (-4, 1),
    },
    "ekf": {
        "gyro_noise": (-5, 0),
        "acc_noise": (-5, 0),
    }
}


def get_filter_params(filter, x):
    match filter:
        case "madgwick":
            return {"madgwick": {"output": "madgwick.csv", "beta": 10.0**x[0]}}

        case "aqua":
            return {"aqua": {"output": "aqua.csv", "alpha": 10.0**x[0], "acc_cutoff_low": 0.0, "acc_cutoff_high": 0.0}}

        case "mahony":
            return {"mahony": {"output": "mahony.csv", "kp": 10.0**x[0], "ki": 0.1}}

        case "ekf":

            w = 10.0**x[0]
            v = 10.0**x[1]

            return {
                "ekf": {
                    "output": "ekf.csv",
                    "gyro_noise": (np.eye(3) * w).reshape(-1).tolist(),
                    "acc_noise": (np.eye(3) * v).reshape(-1).tolist()
                }
            }


def evaluate_filter(x, filter_name, test_cfg, df_ref, runner):
    cfg = json.loads(json.dumps(test_cfg))

    # Run only the filter being optimized
    cfg["filters"] = get_filter_params(filter_name, x)

    with tempfile.TemporaryDirectory() as tmp:
        cfg_path = Path(tmp) / "test.json"

        # Use a unique output directory for this evaluation
        cfg["name"] = f"optimization_{filter_name}"
        cfg["print"] = True

        with open(cfg_path, "w") as f:
            json.dump(cfg, f)

        subprocess.run(
            [str(runner), str(cfg_path)],
            check=True,
            stdout=subprocess.DEVNULL,
        )

        result_file = (Path("./python/ahrs_tests/output/") / cfg["name"] / cfg["filters"][filter_name]["output"])

        df_ahrs = pd.read_csv(
            result_file,
            names=["W", "X", "Y", "Z"],
        )

        return calculate_error_summary(df_ahrs, df_ref)["rms_deg"]


def optimize_filter_parameters(filter: str):

    filters_lower = [f.lower() for f in filters]

    filter = filter.lower()
    if filter not in filters_lower:
        print(f"Filter {filter} is not recognized. Available filters: {filters}")
        exit(1)

    param_bounds = OPTIMIZATION_CONFIG[filter]

    names = list(param_bounds.keys())
    bounds = list(param_bounds.values())

    test_cfg = {"name": "optimization_test", "input": "", "filters": {}}

    maxiter = 100
    popsize = 15

    # Maximum evaluations, assuming no early convergence
    max_evals = (maxiter + 1) * popsize * len(bounds)

    with tqdm(
            total=max_evals,
            desc=f"Optimizing {filter}",
            unit="eval",
            dynamic_ncols=True,
    ) as pbar:

        best_error = float("inf")

        def objective(x):
            nonlocal best_error
            data_sets = [
                "./tmp/STBOX_00009/calibrated_data.csv", "./tmp/STBOX_00011/calibrated_data.csv",
                "./tmp/STBOX_00012/calibrated_data.csv"
            ]

            err = []
            for ds in data_sets:
                test_cfg["input"] = ds
                df_ref = pd.read_csv(ds, sep=";", skiprows=2, names=REF_COLUMNS)

                err.append(
                    evaluate_filter(
                        x,
                        filter,
                        test_cfg,
                        df_ref,
                        runner=Path("../DSP-lib/build/Release/ahrs-run"),
                    ))

            error = np.sqrt(np.mean(np.square(err)))
            best_error = min(best_error, error)

            pbar.update(1)
            pbar.set_postfix(
                best=f"{best_error:.4f}°",
                current=f"{error:.4f}°",
            )

            return error

        result = sp.optimize.differential_evolution(
            objective,
            bounds=bounds,
            maxiter=max_evals,
            tol=1e-4,
            polish=True,
            workers=1,
        )

    optimal_params = get_filter_params(filter, result.x)
    print(f"Optimal parameters:\n {optimal_params}")

    return optimal_params, result.fun


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Run AHRS tests")
    parser.add_argument("--run", action="store_true", help="Run the tests")
    parser.add_argument("--plot", action="store_true", help="Generate single results for a specific test")
    parser.add_argument("--gr", action="store_true", help="Generate grouped results")
    parser.add_argument("--optimize", action="store", help="Optimize filter parameters")

    figure_config_init()

    args = parser.parse_args()

    if (args.run):
        run_test()
        os.chdir(Path(__file__).parent)

    if (args.plot or args.run):
        generate_single_results(args.plot)

    if (args.gr):
        generate_grouped_results()

    if (args.optimize):
        optimize_filter_parameters(args.optimize)
