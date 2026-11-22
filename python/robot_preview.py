import pandas as pd
import numpy as np
import scipy as sp

from matplotlib import pyplot as plt

import argparse
import stdatalog_utils

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Load and preview data from a CSV file.")

    parser.add_argument("input_file", help="Path to the input CSV file.")
    args = parser.parse_args()

    prepared_path = stdatalog_utils.prepare_folder(args.input_file)

    print(f"Prepared folder: {prepared_path}")

    xyz_t, xyz_data = stdatalog_utils.get_ref_xyz_data(prepared_path, debug=True)
    abc_t, abc_data = stdatalog_utils.get_ref_abc_data(prepared_path)

    xyz_vel = sp.signal.savgol_filter(xyz_data,
                                      window_length=11,
                                      polyorder=3,
                                      deriv=1,
                                      delta=stdatalog_utils.ROBOT_TS,
                                      axis=0)
    xyz_acc = sp.signal.savgol_filter(xyz_data,
                                      window_length=11,
                                      polyorder=3,
                                      deriv=2,
                                      delta=stdatalog_utils.ROBOT_TS,
                                      axis=0)

    plt.figure()
    plt.plot(xyz_t, xyz_data)
    plt.xlabel("Time [s]")
    plt.ylabel("Tool Position [m]")
    plt.legend(["X", "Y", "Z"])

    plt.figure()
    plt.plot(abc_t, np.rad2deg(abc_data))
    plt.xlabel("Time [s]")
    plt.ylabel("Tool Orientation [deg]")
    plt.legend(["A", "B", "C"])

    plt.figure()
    plt.plot(xyz_t, xyz_vel)
    plt.xlabel("Time [s]")
    plt.ylabel("Tool Velocity [m/s]")
    plt.legend(["X", "Y", "Z"])

    plt.figure()
    plt.subplot(2, 1, 1)
    plt.plot(xyz_t, xyz_acc / 9.81)
    plt.ylabel("Tool Acceleration [g]")
    plt.legend(["X", "Y", "Z"])

    plt.subplot(2, 1, 2)
    plt.plot(xyz_t, np.linalg.norm(xyz_acc, axis=1) / 9.81)
    plt.xlabel("Time [s]")
    plt.ylabel("Tool Acceleration Norm [g]")

    plt.show()
