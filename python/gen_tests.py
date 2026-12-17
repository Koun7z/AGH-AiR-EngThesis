from pathlib import Path
import json
import argparse


class Test_dsc:

    def __init__(self, name: str, folder: Path, no_callib: bool):
        self.name = name
        self.folder = folder
        self.no_calib = no_callib


tests = [
    Test_dsc("jerkxy", Path("./tmp/STBOX_00012"), no_callib=True),
    Test_dsc("krad", Path("./tmp/STBOX_00011"), no_callib=True),
    Test_dsc("rotonly", Path("./tmp/STBOX_00009"), no_callib=True),
]

output_dir = Path("./ahrs_tests")


def main():
    for test in tests:
        print(f"Generating test: {test.name}")

        main_test_cfg = {
            "name": test.name,
            "input": str(Path("../python") / test.folder / "calibrated_data.csv"),
            "skip": 30,
            "filters": {
                "aqua": {
                    "output": "aqua.csv",
                    "alpha": 0.511984758530495,
                    "acc_cutoff_low": 0.0,
                    "acc_cutoff_high": 0.0
                },
                "mahony": {
                    "output": "mahony.csv",
                    "kp": 0.47604781190077566,
                    "ki": 0.1  #1.4569091577686903e-05
                },
                'madgwick': {
                    'output': 'madgwick.csv',
                    'beta': 0.0640521022488762
                },
                'ekf': {
                    'output':
                    'ekf.csv',
                    'gyro_noise':
                    [0.07694070178394309, 0.0, 0.0, 0.0, 0.07694070178394309, 0.0, 0.0, 0.0, 0.07694070178394309],
                    'acc_noise':
                    [0.30995690897271416, 0.0, 0.0, 0.0, 0.30995690897271416, 0.0, 0.0, 0.0, 0.30995690897271416]
                }
            }
        }

        with open(output_dir / f"{test.name}.json", "w") as f:
            json.dump(main_test_cfg, f, indent=4)

        test_no_calib_cfg = main_test_cfg.copy()
        test_no_calib_cfg["name"] = f"{test.name}_no_calib"
        test_no_calib_cfg["input"] = str(Path("../python") / test.folder / "synced_data.csv")

        if (test.no_calib):
            with open(output_dir / f"{test.name}_no_calib.json", "w") as f:
                json.dump(test_no_calib_cfg, f, indent=4)

        dec_files = [f for f in test.folder.glob("*_dec_*.csv")]
        for dec_file in dec_files:
            dec_test_cfg = main_test_cfg.copy()
            dec_test_cfg["name"] = f"{test.name}_{dec_file.stem}"
            dec_test_cfg["input"] = str(Path("../python") / dec_file)

            with open(output_dir / f"{test.name}_{dec_file.stem}.json", "w") as f:
                json.dump(dec_test_cfg, f, indent=4)


def prepare_repoimu(path):
    files = list(Path(path).glob("Pendulum/*.csv"))

    print(f"Found {len(files)} files in {path}/Pendulum")

    for file in files:
        print(f"Generating test: {file.stem}")

        why_did_i_make_it_this_wayyyyyyyyyyyyy = str(file).replace("../DSP-lib/Test", "./Test/")

        skip = 0
        if why_did_i_make_it_this_wayyyyyyyyyyyyy.find("Static") != -1:
            skip = 30

        main_test_cfg = {
            "name": file.stem,
            "input": why_did_i_make_it_this_wayyyyyyyyyyyyy,
            "skip": skip,
            "acc_scale": 0.10193679918,
            "filters": {
                "aqua": {
                    "output": "aqua.csv",
                    "alpha": 0.511984758530495,
                    "acc_cutoff_low": 0.1,
                    "acc_cutoff_high": 0.2
                },
                "mahony": {
                    "output": "mahony.csv",
                    "kp": 0.47604781190077566,
                    "ki": 0.3  #1.4569091577686903e-05
                },
                'madgwick': {
                    'output': 'madgwick.csv',
                    "kp": 0.47604781190077566,
                },
                'madgwick': {
                    'output': 'madgwick.csv',
                    'beta': 0.0640521022488762
                },
                'ekf': {
                    'output':
                    'ekf.csv',
                    'gyro_noise':
                    [0.07694070178394309, 0.0, 0.0, 0.0, 0.07694070178394309, 0.0, 0.0, 0.0, 0.07694070178394309],
                    'acc_noise':
                    [0.30995690897271416, 0.0, 0.0, 0.0, 0.30995690897271416, 0.0, 0.0, 0.0, 0.30995690897271416]
                }
            }
        }

        with open(output_dir / f"{file.stem}.json", "w") as f:
            json.dump(main_test_cfg, f, indent=4)


if __name__ == "__main__":

    parser = argparse.ArgumentParser(description="Generate test configs for AHRS tests")
    parser.add_argument("--repoimu", type=str, help="Path to the repoimu directory")

    args = parser.parse_args()

    if args.repoimu:
        prepare_repoimu(args.repoimu)

    main()
