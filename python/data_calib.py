#!/usr/bin/env python3

import stdatalog_utils
import argparse
import json

from matplotlib import pyplot as plt, scale
from matplotlib.widgets import SpanSelector
import numpy as np
from pathlib import Path

global acc_t, acc_data
global gyro_t, gyro_data
global x_pos, x_neg, y_pos, y_neg, z_pos, z_neg
global bias_gyro_x, bias_gyro_y, bias_gyro_z

global acc_axs


class CalibData:

    def __init__(self, acc_bias, acc_scale, gyro_bias):
        self.acc_bias: np.ndarray = np.array(acc_bias)
        self.acc_scale: np.ndarray = np.array(acc_scale)
        self.gyro_bias: np.ndarray = np.array(gyro_bias)

    def save_to_json(self, path):
        with open(path, "w") as f:
            json.dump(
                {
                    "acc": {
                        "bias": self.acc_bias.tolist(),
                        "scale": self.acc_scale.tolist(),
                    },
                    "gyro": {
                        "bias": self.gyro_bias.tolist()
                    }
                },
                f,
                indent=4)

    @staticmethod
    def load_from_json(path):
        with open(path, "r") as f:
            data = json.load(f)
            acc_bias = np.array(data["acc"]["bias"])
            acc_scale = np.array(data["acc"]["scale"])
            gyro_bias = np.array(data["gyro"]["bias"])
            return CalibData(acc_bias, acc_scale, gyro_bias)


def on_select_acc_x(xmin, xmax):
    global x_pos, x_neg
    x_mean = np.mean(acc_data[(acc_t >= xmin) & (acc_t <= xmax), 0])
    acc_axs[0].axvspan(xmin, xmax, color="yellow", alpha=0.5)
    if (x_mean < 0):
        print(f"-X: {x_mean}")
        x_neg = x_mean
    else:
        print(f"+X: {x_mean}")
        x_pos = x_mean


def on_select_acc_y(xmin, xmax):
    global y_pos, y_neg
    mean = np.mean(acc_data[(acc_t >= xmin) & (acc_t <= xmax), 1])
    acc_axs[1].axvspan(xmin, xmax, color="yellow", alpha=0.5)
    if (mean < 0):
        print(f"-Y: {mean}")
        y_neg = mean
    else:
        print(f"+Y: {mean}")
        y_pos = mean


def on_select_acc_z(xmin, xmax):
    global z_pos, z_neg
    mean = np.mean(acc_data[(acc_t >= xmin) & (acc_t <= xmax), 2])
    acc_axs[2].axvspan(xmin, xmax, color="yellow", alpha=0.5)

    if (mean < 0):
        print(f"-Z: {mean}")
        z_neg = mean
    else:
        print(f"+Z: {mean}")
        z_pos = mean


def on_select_gyro_x(xmin, xmax):
    mean = np.mean(gyro_data[(gyro_t >= xmin) & (gyro_t <= xmax), 0])
    global bias_gyro_x
    bias_gyro_x = mean
    print(f"Gyro X bias: {mean}")


def on_select_gyro_y(xmin, xmax):
    mean = np.mean(gyro_data[(gyro_t >= xmin) & (gyro_t <= xmax), 1])
    global bias_gyro_y
    bias_gyro_y = mean
    print(f"Gyro Y bias: {mean}")


def on_select_gyro_z(xmin, xmax):
    mean = np.mean(gyro_data[(gyro_t >= xmin) & (gyro_t <= xmax), 2])
    global bias_gyro_z
    bias_gyro_z = mean
    print(f"Gyro Z bias: {mean}")


def main():
    parser = argparse.ArgumentParser(description="Sync IMU and Robot data.")
    parser.add_argument("path", type=str, help="Path to the HSDatalog acquisition folder")
    args = parser.parse_args()

    prepared_path = stdatalog_utils.prepare_folder(args.path)

    global acc_t, acc_data
    global gyro_t, gyro_data
    global acc_axs
    acc_t, acc_data = stdatalog_utils.load_acc_data_synced(prepared_path)
    gyro_t, gyro_data = stdatalog_utils.load_gyro_data_synced(prepared_path)
    fig, ax = plt.subplots(3, 1, sharex=False, figsize=(8.27, 11.69))
    acc_axs = ax
    for i in range(3):
        ax[i].plot(acc_t, acc_data[:, i])
        ax[i].set_ylabel("Acceleration [g]")
        ax[i].grid()

    ax[0].set_title("Acceleration X")
    ax[1].set_title("Acceleration Y")
    ax[2].set_title("Acceleration Z")
    ax[2].set_xlabel("Time [s]")
    fig.suptitle(r"Select regions for + and - axis calibration (click and drag)")

    span1 = SpanSelector(
        ax[0],
        on_select_acc_x,
        "horizontal",
        interactive=True,
    )

    span2 = SpanSelector(
        ax[1],
        on_select_acc_y,
        "horizontal",
        interactive=True,
    )

    span3 = SpanSelector(
        ax[2],
        on_select_acc_z,
        "horizontal",
        interactive=True,
    )

    plt.show()

    global x_pos, x_neg, y_pos, y_neg, z_pos, z_neg
    bias = np.array([
        (x_pos + x_neg) / 2,
        (y_pos + y_neg) / 2,
        (z_pos + z_neg) / 2,
    ])

    scale = np.array([
        1.0 / ((x_pos - x_neg) / 2),
        1.0 / ((y_pos - y_neg) / 2),
        1.0 / ((z_pos - z_neg) / 2),
    ])

    print(f"Acc Bias: {bias}")
    print(f"Acc Scale: {scale}")

    gyro_t, gyro_data = stdatalog_utils.load_gyro_data_synced(prepared_path)

    fig, ax = plt.subplots(3, 1, sharex=False, figsize=(8.27, 11.69))
    for i in range(3):
        ax[i].plot(gyro_t, gyro_data[:, i])
        ax[i].set_ylabel("Rotation speed [rad/s]")
        ax[i].grid()

    ax[0].set_title("Rotation speed X")
    ax[1].set_title("Rotation speed Y")
    ax[2].set_title("Rotation speed Z")
    ax[2].set_xlabel("Time [s]")
    fig.suptitle(r"Select regions where the rotation speed is zero for each axis")

    span1 = SpanSelector(
        ax[0],
        on_select_gyro_x,
        "horizontal",
        interactive=True,
    )

    span2 = SpanSelector(
        ax[1],
        on_select_gyro_y,
        "horizontal",
        interactive=True,
    )

    span3 = SpanSelector(
        ax[2],
        on_select_gyro_z,
        "horizontal",
        interactive=True,
    )

    plt.show()

    data = CalibData(bias, scale, [bias_gyro_x, bias_gyro_y, bias_gyro_z])
    data.save_to_json(Path(prepared_path) / "biases.json")


if __name__ == "__main__":
    main()
