from pathlib import Path
import json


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
                    "acc_cutoff_low": 0.1,
                    "acc_cutoff_high": 0.2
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


if __name__ == "__main__":
    main()
