from typing import List
import numpy as np
import scipy as sp

class MDH_Param:

    def __init__(self, theta, alpha, d, a):
        self.theta: np.float64 = theta
        self.alpha: np.float64 = alpha
        self.d: np.float64 = d
        self.a: np.float64 = a


class MDH_Matrix:

    def __init__(self, joint_rotation: np.float64, dh_param: MDH_Param):

        theta = dh_param.theta + joint_rotation
        alpha = dh_param.alpha
        d = dh_param.d
        a = dh_param.a

        c_theta = np.cos(theta)
        s_theta = np.sin(theta)

        c_alpha = np.cos(alpha)
        s_alpha = np.sin(alpha)

        # yapf: disable
        self._matrix = np.array(
            [[c_theta,                    -s_theta,        0,            a],
             [s_theta * c_alpha, c_theta * c_alpha, -s_alpha, -d * s_alpha],
             [s_theta * s_alpha, c_theta * s_alpha,  c_alpha,  d * c_alpha],
             [                0,                 0,        0,            1]],
            dtype=np.float64)
        # yapf: enable

    def get_translation(self) -> np.ndarray:
        return self._matrix[0:3, 3].copy()

    def get_rotation_matrix(self) -> np.ndarray:
        return self._matrix[0:3, 0:3].copy()

    def get_rotation(self) -> sp.spatial.transform.Rotation:
        return sp.spatial.transform.Rotation.from_matrix(self._matrix[0:3, 0:3])

    @staticmethod
    def eye() -> MDH_Matrix:
        result = MDH_Matrix.__new__(MDH_Matrix)
        result._matrix = np.eye(4)
        return result

    def __matmul__(self, other: 'MDH_Matrix') -> 'MDH_Matrix':
        result = MDH_Matrix.eye()
        result._matrix = self._matrix @ other._matrix
        return result


# yapf: disable
DH_Table: List[MDH_Param] = [
    #                    theta,           alpha,     d,       a
    MDH_Param(           0.000,            0.000,  0.295,  0.000), # 0
    MDH_Param( np.deg2rad(-90),  np.deg2rad(-90),  0.000,  0.000), # 1
    MDH_Param( np.deg2rad(-90),            0.000,  0.000,  0.230), # 2
    MDH_Param(           0.000,  np.deg2rad(-90),  0.270,  0.050), # 3
    MDH_Param(           0.000,  np.deg2rad( 90),  0.000,  0.000), # 4
    MDH_Param( np.deg2rad(180),  np.deg2rad(-90),  0.070,  0.000), # 5
    MDH_Param(           0.000,            0.000,  0.025,  0.000), # 6 (tool)
]
# yapf: enable


def forward_kinematics(joint_angles: np.ndarray, dh_table: List[MDH_Param] = DH_Table) -> MDH_Matrix:

    result = MDH_Matrix.eye()
    for i, dh_param in enumerate(dh_table):
        angle = joint_angles[i] if i < len(joint_angles) else 0.0
        result = result @ MDH_Matrix(angle, dh_param)

        # debug_ans = MDH_Matrix.eye()
        # debug_ans._matrix = np.round(result._matrix, decimals=6)  # Round the matrix for better readability
        # print(f"==================================(Joint {i})==================================")
        # print("Transformation Matrix:\n", debug_ans._matrix)
        # print("Translation:", debug_ans.get_translation())
        # print("Rotation Matrix:\n", debug_ans.get_rotation_matrix())
        # print("Rotation (as quaternion):", debug_ans.get_rotation().as_quat())
        # print("Rotation (as Euler angles):", debug_ans.get_rotation().as_euler('xyz', degrees=True))
        # print(f"===============================================================================")

    return result

def prepare_robot_example_figure(f: str):   
    import matplotlib.pyplot as plt
    import stdatalog_utils

    t, read_angles = stdatalog_utils.get_robot_joint_pos_data(f)

    end_pos = np.ndarray(shape=(read_angles.shape[0], 3), dtype=np.float64)
    end_orient = np.ndarray(shape=(read_angles.shape[0], 4), dtype=sp.spatial.transform.Rotation)
    for i in range(read_angles.shape[0]):
        joint_angles = read_angles[i, :]
        result = forward_kinematics(joint_angles)

        end_pos[i, :] = result.get_translation()
        end_orient[i, :] = result.get_rotation()

    fig_pos, pos_ax = plt.subplots(3, 1, sharex=True)
    for i in range(3):
        pos_ax[i].plot(t, end_pos[:, i] * 1000, label=f"FK tool position {['X', 'Y', 'Z'][i]}")
        pos_ax[i].set_ylabel(f"{['X', 'Y', 'Z'][i]} [mm]")
        pos_ax[i].grid()
    pos_ax[-1].set_xlabel("Time [s]")
    fig_pos.align_ylabels(pos_ax)

    orient_euler = np.ndarray(shape=(end_orient.shape[0], 3), dtype=np.float64)
    for i in range(end_orient.shape[0]):
        orient_euler[i, :] = end_orient[i, 0].as_euler('xyz', degrees=True)

    for i in range(3):
        orient_euler[:, i] = np.rad2deg( np.unwrap(np.deg2rad(orient_euler[:, i])))

    fig_rot, rot_ax = plt.subplots(3, 1)
    for i in range(3):
        rot_ax[i].plot(t, orient_euler[:, i], label=f"FK tool orientation {['A', 'B', 'C'][i]}")
        rot_ax[i].set_ylabel(f"Angle {['A', 'B', 'C'][i]} [deg]")
        rot_ax[i].grid()
    rot_ax[-1].set_xlabel("Time [s]")
    fig_rot.align_ylabels(rot_ax)

    return fig_pos, pos_ax, fig_rot, rot_ax

if __name__ == "__main__":
    import pandas as pd
    import matplotlib.pyplot as plt
    import argparse

    parser = argparse.ArgumentParser(description="Load and preview data from a CSV file.")

    parser.add_argument("input_file", help="Path to the input CSV file.")
    args = parser.parse_args()


    joint_angles: np.ndarray = np.array([0.0, 0.0, 0.0, 0.0, 0.0, 0.0], dtype=np.float64)
    result = forward_kinematics(joint_angles)
    result._matrix = np.round(result._matrix, decimals=6)  # Round the matrix for better readability
    print("Transformation Matrix:\n", result._matrix)
    print("Translation:", result.get_translation())
    print("Rotation Matrix:\n", result.get_rotation_matrix())
    print("Rotation (as quaternion):", result.get_rotation().as_quat())
    print("Rotation (as Euler angles):", result.get_rotation().as_euler('xyz', degrees=True))

    if(args.input_file):
        file = args.input_file
    else:
        file = "tmp/STBOX_00009/ref_data.csv"

    df = pd.read_csv(file, skiprows=[0, 2])

    read_angles = np.deg2rad(df[[
        "Joint position(FB) J1", "Joint position(FB) J2", "Joint position(FB) J3", "Joint position(FB) J4",
        "Joint position(FB) J5", "Joint position(FB) J6"
    ]].to_numpy(dtype=np.float64))

    end_pos = np.ndarray(shape=(read_angles.shape[0], 3), dtype=np.float64)
    end_orient = np.ndarray(shape=(read_angles.shape[0], 4), dtype=sp.spatial.transform.Rotation)
    for i in range(read_angles.shape[0]):
        joint_angles = read_angles[i, :]
        result = forward_kinematics(joint_angles)

        end_pos[i, :] = result.get_translation()
        end_orient[i, :] = result.get_rotation()

    fig, ax = plt.subplots(3, 1)
    for i in range(3):
        ax[i].plot(end_pos[:, i] * 1000, label=f"FK tool position {['X', 'Y', 'Z'][i]}")
        ax[i].plot(df[f"XYZ position(FB) {["X", "Y", "Z"][i]}"], label=f"Logged tool position {['X', 'Y', 'Z'][i]}", linestyle="--")
        ax[i].set_xlabel("Sample Index")
        ax[i].set_ylabel(f"Position {['X', 'Y', 'Z'][i]} (mm)")
        ax[i].legend()
        ax[i].grid()

    orient_euler = np.ndarray(shape=(end_orient.shape[0], 3), dtype=np.float64)
    for i in range(end_orient.shape[0]):
        orient_euler[i, :] = end_orient[i, 0].as_euler('xyz', degrees=True)

    orient_quat = np.ndarray(shape=(end_orient.shape[0], 4), dtype=np.float64)
    orient_quat[0] = end_orient[0,0].as_quat()

    for i in range(1, len(orient_quat)):
        q = end_orient[i,0].as_quat()
    
        if np.dot(q, orient_quat[i-1]) < 0:
            q = -q
    
        orient_quat[i] = q

    
    
    orient_quat_ref = np.ndarray(shape=(end_orient.shape[0], 4), dtype=np.float64)
    for i in range(end_orient.shape[0]):
        orient_quat_ref[i, :] = sp.spatial.transform.Rotation.from_euler('xyz', df[["XYZ position(FB) A", "XYZ position(FB) B", "XYZ position(FB) C"]].iloc[i, :], degrees=True).as_quat()

    fig, ax = plt.subplots(3, 1)
    for i in range(3):
        ax[i].plot(orient_euler[:, i], label=f"FK tool orientation {['A', 'B', 'C'][i]}")
        ax[i].plot(df[f"XYZ position(FB) {["A", "B", "C"][i]}"], label=f"Logged tool orientation {['X', 'Y', 'Z'][i]}", linestyle="--")
        ax[i].set_xlabel("Sample Index")
        ax[i].set_ylabel(f"Orientation {['A', 'B', 'C'][i]} (degrees)")
        ax[i].legend()
        ax[i].grid()

    fig, ax = plt.subplots(4, 1)
    for i in range(4):
        ax[i].plot(orient_quat[:, i], label=f"FK tool orientation {['X', 'Y', 'Z', 'W'][i]}")
        ax[i].plot(orient_quat_ref[:, i], label=f"Logged tool orientation {['X', 'Y', 'Z', 'W'][i]}", linestyle="--")
        ax[i].set_xlabel("Sample Index")
        ax[i].set_ylabel(f"Orientation {['X', 'Y', 'Z', 'W'][i]} (degrees)")
        ax[i].legend()
        ax[i].grid()


    plt.show()
