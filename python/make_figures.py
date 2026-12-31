#!/usr/bin/env python3

import matplotlib.pyplot as plt
import scipy as sp
import numpy as np
import argparse
import subprocess
from matplotlib.backends.backend_pdf import PdfPages
from pathlib import Path
import os

import forward_kinematics
import stdatalog_utils

import matplotlib as mpl
import matplotlib.pyplot as plt

FULL_WIDTH = 1.0  # entire text width
HALF_WIDTH = 0.49  # two figures per row
fc = 30.0

copy_list = [
    ("./ahrs_results/jerkxy_aqua_low_conv/AQUA_trimmed_comparison.pdf", "AQUA_trimmed_comparison.pdf"),
    ("./ahrs_results/grouped_acc_cutoff.pdf", "grouped_acc_cutoff.pdf"),
    ("./ahrs_results/jerkxy/jerkxy_grouped_filters.pdf", "jerkxy_grouped_filters.pdf"),
    ("./ahrs_results/krad/grouped_madgwick.pdf", "krad_dec_madgwick.pdf"),
    ("./ahrs_results/krad/krad_grouped_filters.pdf", "krad_grouped_filters.pdf"),
    ("./ahrs_results/krad_no_calib/krad_no_calib_grouped_filters.pdf", "krad_no_calib_grouped_filters.pdf"),
    ("./ahrs_results/rotonly/grouped_madgwick.pdf", "rotonly_dec_madgwick.pdf"),
    ("./ahrs_results/rotonly/rotonly_grouped_filters.pdf", "rotonly_grouped_filters.pdf"),
    ("./ahrs_results/rotonly_no_calib/rotonly_no_calib_grouped_filters.pdf", "rotonly_no_calib_grouped_filters.pdf"),
]


def save_latex_figure(
        fig,
        filename,
        width_fraction=1.0,
        textwidth_pt=469.755,  # IEEE: 516, article/report: ~470
        height_ratio=0.618,
        close: bool = True):
    """
    Save a matplotlib figure for LaTeX inclusion.

    Parameters
    ----------
    fig : matplotlib.figure.Figure
        Figure to save.
    filename : str
        Output PDF path.
    width_fraction : float
        Fraction of LaTeX \\textwidth (1.0=full width, 0.5=half width).
    textwidth_pt : float
        Width of \\textwidth in LaTeX points.
    height_ratio : float
        Figure height/width ratio.
    """

    # Convert TeX points to inches
    inches_per_pt = 1 / 72.27
    width_in = textwidth_pt * width_fraction * inches_per_pt
    height_in = width_in * height_ratio

    fig.set_size_inches(width_in, height_in)

    fig.savefig(
        filename,
        format="pdf",
        bbox_inches="tight",
        pad_inches=0.02,
        metadata={"Creator": "Matplotlib"},
    )

    if (close):
        plt.close(fig)  # Close the figure to free memory


def prepare_acc_data(t, data) -> tuple[np.ndarray, np.ndarray]:
    global fs_imu
    global Ts_imu
    Ts_imu = np.mean(np.diff(t))
    fs_imu = 1.0 / Ts_imu

    # low-pass before downsampling
    b, a = sp.signal.butter(2, fc / (fs_imu / 2), btype="low")

    data_filtered = sp.signal.filtfilt(b, a, data, axis=0)

    # remove dc component (gravity vector + const bias)
    data_ac_filtered = data_filtered - np.mean(data_filtered, axis=0)

    return (data_filtered, data_ac_filtered)


def prepare_gyro_data(t, data) -> tuple[np.ndarray, np.ndarray]:
    # low-pass before downsampling
    b, a = sp.signal.butter(2, fc / (fs_imu / 2), btype="low")

    data_filtered = sp.signal.filtfilt(b, a, data, axis=0)

    # remove dc component (gravity vector + const bias)
    data_ac_filtered = data_filtered - np.mean(data_filtered, axis=0)

    return (data_filtered, data_ac_filtered)


def display_correlated_frag(t1, frag1, t2, frag2, corr, offset):
    fig, ax = plt.subplots(2, 1)

    ax[0].plot(t1, frag1, label="IMU")
    ax[0].plot(t2, frag2, linestyle="--", label="Robot")
    ax[0].set_title("Selected Fragments for Correlation (Normalized)")
    ax[0].grid()
    ax[0].legend()

    ax[1].plot(t1 - offset, frag1, label="IMU")
    ax[1].plot(t2, frag2, linestyle="--", label="Robot")
    ax[1].set_title(f"Matched fragments ({offset:0.3f}s offset)")
    ax[1].set_xlabel("Time [s]")
    ax[1].grid()
    ax[1].legend()

    return fig, ax


def sync_process(acc_t, acc_data, robot_t, robot_acc):

    TS_robot = 0.0035543964030334634
    robot_start = 37.62049996901638
    robot_end = 42.749500351685285

    acc_start = 39.01996011433221
    acc_end = 44.56194783021297

    # Resample IMU data to robot time points
    acc_resampled_t = robot_t[robot_t <= acc_t[-1]]  # only resample up to the last IMU time point
    acc_resampled = sp.interpolate.interp1d(acc_t, acc_data, axis=0, fill_value="extrapolate")(acc_resampled_t)

    # Get the selected IMU fragment for correlation
    acc_start_idx = np.searchsorted(acc_resampled_t, acc_start)
    acc_end_idx = np.searchsorted(acc_resampled_t, acc_end)

    acc_t_frag = acc_resampled_t[acc_start_idx:acc_end_idx]
    acc_data_frag = acc_resampled[acc_start_idx:acc_end_idx, :]
    acc_data_frag_Z = (acc_data_frag[:, 2] - np.mean(acc_data_frag[:, 2])) / np.std(acc_data_frag[:, 2])

    robot_start_idx = np.searchsorted(robot_t, robot_start)
    robot_end_idx = np.searchsorted(robot_t, robot_end)

    robot_t_frag = robot_t[robot_start_idx:robot_end_idx]
    robot_data_frag = robot_acc[robot_start_idx:robot_end_idx, :]
    robot_data_frag_Z = (robot_data_frag[:, 2] - np.mean(robot_data_frag[:, 2])) / np.std(robot_data_frag[:, 2])

    # Compute cross-correlation between the selected fragments
    corr = sp.signal.correlate(acc_data_frag_Z, robot_data_frag_Z, mode="full")

    # Find sample lag corresponding to the maximum correlation
    lags = sp.signal.correlation_lags(len(acc_data_frag_Z), len(robot_data_frag_Z), mode="full")
    best_lag = lags[np.argmax(corr)]
    robot_t_sample_offset = best_lag - robot_start_idx + acc_start_idx

    # convert sample lag to time offset
    offset_local = best_lag * stdatalog_utils.ROBOT_TS
    offset_global = offset_local - robot_start + acc_start

    return display_correlated_frag(
        acc_t_frag,
        acc_data_frag_Z,
        robot_t_frag,
        robot_data_frag_Z,
        corr,
        offset_global,
    )


def prepare_robot_data(t, data) -> tuple[np.ndarray, np.ndarray]:

    TS_robot = 0.0035543964030334634

    vel = sp.signal.savgol_filter(data, 11, 3, deriv=1, delta=TS_robot, axis=0)
    acc = (sp.signal.savgol_filter(data, 11, 3, deriv=2, delta=TS_robot, axis=0) / 9.8105)

    return (vel, acc)


def figure_config_init():
    plt.rcParams.update({
        "font.family": "serif",
        "font.size": 9,
        "axes.labelsize": 9,
        "axes.titlesize": 10,
        "legend.fontsize": 7,
        "xtick.labelsize": 8,
        "ytick.labelsize": 8,
        "lines.linewidth": 0.75,
        "grid.alpha": 0.3,
        "figure.dpi": 300,
    })


def main():
    parser = argparse.ArgumentParser(description="Load and preview data from a CSV file.")

    parser.add_argument("input_file", help="Path to the output directory.")
    args = parser.parse_args()

    if not args.input_file:
        print("Error: No output directory.")
        return

    output_dir = Path(args.input_file)
    output_dir.mkdir(exist_ok=True)

    figure_config_init()

    prepared_path = stdatalog_utils.prepare_folder("../data/STBOX_00009")

    # robot data preview
    fig_pos, pos_ax, fig_rot, rot_ax = forward_kinematics.prepare_robot_example_figure("../data/STBOX_00009")

    pos_ax[2].axvline(37.5, color="k", linestyle="--", label="Sync start")
    pos_ax[2].axvline(43, color="k", linestyle="--", label="Sync end")

    fig_pos.tight_layout()
    save_latex_figure(fig_pos, output_dir / "robot_fk_position.pdf", width_fraction=FULL_WIDTH)

    fig_rot.tight_layout()
    save_latex_figure(fig_rot, output_dir / "robot_fk_orientation.pdf", width_fraction=FULL_WIDTH)

    # IMU example data preview
    acc_t, acc_data = stdatalog_utils.get_acc_data(prepared_path)
    acc_data_filtered, _ = prepare_acc_data(acc_t, acc_data)

    fig, ax = plt.subplots(3, 1, figsize=(10, 8), sharex=True)

    for i in range(3):
        ax[i].plot(acc_t, acc_data[:, i], label=f"{['X', 'Y', 'Z'][i]} – Raw")
        ax[i].plot(acc_t, acc_data_filtered[:, i], label=f"{['X', 'Y', 'Z'][i]} – fc={fc}Hz", linestyle="--")
        ax[i].legend(loc="lower left")
        ax[i].grid(True)

    ax[1].set_ylabel("Acceleration [g]]")
    ax[2].set_xlabel("Time [s]")
    ax[2].axvline(39, color="k", linestyle="--", label="Sync start")
    ax[2].axvline(44.5, color="k", linestyle="--", label="Sync end")

    fig.align_labels(ax)
    fig.tight_layout()

    save_latex_figure(fig, output_dir / "acc_data.pdf", width_fraction=FULL_WIDTH)

    gyro_t, gyro_data = stdatalog_utils.get_gyro_data(prepared_path)
    gyro_data_filtered, _ = prepare_gyro_data(gyro_t, gyro_data)

    fig, ax = plt.subplots(3, 1, figsize=(10, 8), sharex=True)

    for i in range(3):
        ax[i].plot(gyro_t, np.rad2deg(gyro_data[:, i]), label=f"{['X', 'Y', 'Z'][i]} – Raw")
        ax[i].plot(gyro_t,
                   np.rad2deg(gyro_data_filtered[:, i]),
                   label=f"{['X', 'Y', 'Z'][i]} – fc={fc}Hz",
                   linestyle="--")
        ax[i].legend(loc="best")
        ax[i].grid(True)

    ax[2].set_xlabel("Time [s]")
    ax[1].set_ylabel("Angular Velocity [deg/s]")
    fig.align_labels(ax)
    fig.tight_layout()

    save_latex_figure(fig, output_dir / "gyro_data.pdf", width_fraction=FULL_WIDTH)

    robot_t, robot_data = stdatalog_utils.get_ref_xyz_data(prepared_path)
    _, robot_acc = prepare_robot_data(robot_t, robot_data)
    fig, ax = sync_process(acc_t, acc_data_filtered, robot_t, robot_acc)
    fig.tight_layout()
    fig.supylabel("Normalized Acceleration [g]", x=0.001)
    save_latex_figure(fig, output_dir / "sync_process.pdf", width_fraction=FULL_WIDTH)

    for src, dst in copy_list:
        if os.path.exists(src):
            print(f"Copying {src} to {output_dir / dst}")
            subprocess.run(["cp", src, output_dir / dst])
        else:
            print(f"Warning: Source file {src} does not exist. Skipping copy.")


if __name__ == "__main__":
    main()
