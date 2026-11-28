from stdatalog_core.HSD.HSDatalog import HSDatalog

import shutil
from pathlib import Path
import numpy as np
import pandas as pd
import json

SELECTION_FILE = Path("sync_selection.json")

ROBOT_TS = 0.0035551786167283142  #(3.57 / 1000)

REF_COLUMNS = [
    "Time_s",
    "Vicon_W",
    "Vicon_X",
    "Vicon_Y",
    "Vicon_Z",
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


def prepare_folder(path: str) -> str:
    src = Path(path).resolve()
    dst = Path("./tmp", src.name).resolve()

    stamp_file = dst / ".last_dat_mtime"

    # Find newest .dat file in source
    dat_files = list(src.rglob("*.dat"))
    newest_mtime = max((f.stat().st_mtime for f in dat_files), default=0.0)

    # Check if destination is up to date
    if dst.exists() and stamp_file.exists():
        try:
            saved_mtime = float(stamp_file.read_text().strip())
            if saved_mtime >= newest_mtime:
                return str(dst)
        except (ValueError, OSError):
            pass

    # Rebuild destination
    if dst.exists():
        shutil.rmtree(dst)

    shutil.copytree(src, dst)

    # Rename .dat files to lowercase
    for file in dst.rglob("*.dat"):
        new_path = file.with_name(file.name.lower())
        if file != new_path:
            file.rename(new_path)

    # Save newest source .dat modification time
    stamp_file.write_text(str(newest_mtime))

    return str(dst)


def get_acc_data(path: str, debug: bool = False) -> tuple[np.ndarray, np.ndarray]:
    hsd = HSDatalog()

    hsd_instance = hsd.create_hsd(acquisition_folder=path)

    components = hsd.get_all_components(hsd_instance)
    if (debug):
        for comp in components:
            print(comp.keys())

    df_a = hsd.get_dataframe(hsd_instance, components[0])[0]
    if (debug):
        print(df_a.describe())

    acc_data = df_a.to_numpy()
    acc_t = acc_data[:, 0] - acc_data[0, 0]  # Normalize time to start at 0

    return (acc_t, acc_data[:, 1:])


def get_gyro_data(path: str, debug: bool = False) -> tuple[np.ndarray, np.ndarray]:
    hsd = HSDatalog()

    hsd_instance = hsd.create_hsd(acquisition_folder=path)

    components = hsd.get_all_components(hsd_instance)
    if (debug):
        for comp in components:
            print(comp.keys())

    df_gyro = hsd.get_dataframe(hsd_instance, components[1])[0]
    if (debug):
        print(df_gyro.describe())

    gyro_data = df_gyro.to_numpy()
    gyro_t = gyro_data[:, 0] - gyro_data[0, 0]  # Normalize time to start at 0
    gyro_data = np.deg2rad(gyro_data / 1000.0)  # Convert mdeg to rad

    return (gyro_t, gyro_data[:, 1:])


def load_acc_data_synced(path: str, debug: bool = False) -> tuple[np.ndarray, np.ndarray]:

    file = Path(path)
    if (Path(path).is_dir()):
        file = Path(path) / "synced_data.csv"

    df = pd.read_csv(file, skiprows=2, sep=";", names=REF_COLUMNS)

    return (df["Time_s"].to_numpy(), df[["Acc_X", "Acc_Y", "Acc_Z"]].to_numpy())


def load_gyro_data_synced(path: str, debug: bool = False) -> tuple[np.ndarray, np.ndarray]:

    file = Path(path)
    if (Path(path).is_dir()):
        file = Path(path) / "synced_data.csv"

    df = pd.read_csv(file, skiprows=2, sep=";", names=REF_COLUMNS)

    return (df["Time_s"].to_numpy(), df[["Gyro_X", "Gyro_Y", "Gyro_Z"]].to_numpy())


def get_ref_xyz_data(path: str, Ts: float = ROBOT_TS, debug: bool = False) -> tuple[np.ndarray, np.ndarray]:
    src_df = pd.read_csv(Path(path) / "ref_data.csv", skiprows=[0, 2])

    if (debug):
        print(src_df.describe())
        print(src_df.head())

    # resample the data to Ts = 3.55 ms because Mitsubishi can't label their own data properly...
    robot_t = np.arange(len(src_df["Time"])) * Ts
    robot_xyz = src_df[["XYZ position(FB) X", "XYZ position(FB) Y", "XYZ position(FB) Z"]].to_numpy() / 1000

    return (robot_t, robot_xyz)


def get_ref_abc_data(path: str, Ts: float = ROBOT_TS, debug: bool = False) -> tuple[np.ndarray, np.ndarray]:
    src_df = pd.read_csv(Path(path) / "ref_data.csv", skiprows=[0, 2])

    if (debug):
        print(src_df.describe())
        print(src_df.head())

    robot_t = np.arange(len(src_df["Time"])) * Ts
    robot_xyz = np.deg2rad(src_df[["XYZ position(FB) A", "XYZ position(FB) B", "XYZ position(FB) C"]].to_numpy())

    return (robot_t, robot_xyz)


def get_robot_joint_pos_data(path: str, Ts: float = ROBOT_TS, debug: bool = False) -> tuple[np.ndarray, np.ndarray]:
    src_df = pd.read_csv(Path(path) / "ref_data.csv", skiprows=[0, 2])

    if (debug):
        print(src_df.describe())
        print(src_df.head())

    robot_t = np.arange(len(src_df["Time"])) * Ts
    read_angles = np.deg2rad(src_df[[
        "Joint position(FB) J1", "Joint position(FB) J2", "Joint position(FB) J3", "Joint position(FB) J4",
        "Joint position(FB) J5", "Joint position(FB) J6"
    ]].to_numpy(dtype=np.float64))

    return (robot_t, read_angles)


def save_sync_selection(path: str, acc_start: np.float64, acc_end: np.float64, robot_start: np.float64,
                        robot_end: np.float64) -> None:

    dst_path = Path("./tmp", Path(path).name, SELECTION_FILE)

    with open(dst_path, "w") as f:
        json.dump(
            {
                "acc_start": np.float64(acc_start),
                "acc_end": np.float64(acc_end),
                "robot_start": np.float64(robot_start),
                "robot_end": np.float64(robot_end),
            }, f)


def load_sync_selection(path) -> tuple[np.float64, np.float64, np.float64, np.float64] | None:

    dst_path = Path("./tmp", Path(path).name, SELECTION_FILE)

    if not dst_path.exists():
        return None

    with open(dst_path, "r") as f:
        j = json.load(f)

        return (j["acc_start"], j["acc_end"], j["robot_start"], j["robot_end"])
