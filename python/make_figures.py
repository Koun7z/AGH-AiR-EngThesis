#!/usr/bin/env python3

import matplotlib.pyplot as plt
import scipy as sp
import argparse
import subprocess
from matplotlib.backends.backend_pdf import PdfPages
from pathlib import Path

import forward_kinematics

import matplotlib as mpl
import matplotlib.pyplot as plt

FULL_WIDTH = 1.0  # entire text width
HALF_WIDTH = 0.49  # two figures per row


def save_latex_figure(
    fig,
    filename,
    width_fraction=1.0,
    textwidth_pt=469.755,  # IEEE: 516, article/report: ~470
    height_ratio=0.618,
):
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


def main():
    parser = argparse.ArgumentParser(description="Load and preview data from a CSV file.")

    parser.add_argument("input_file", help="Path to the output directory.")
    args = parser.parse_args()

    if not args.input_file:
        print("Error: No output directory.")
        return

    output_dir = Path(args.input_file)
    output_dir.mkdir(exist_ok=True)

    plt.rcParams.update({
        "font.family": "serif",
        "font.size": 10,
        "axes.labelsize": 10,
        "axes.titlesize": 11,
        "legend.fontsize": 9,
        "xtick.labelsize": 9,
        "ytick.labelsize": 9,
        "lines.linewidth": 1,
        "grid.alpha": 0.3,
        "figure.dpi": 300,
    })

    # robot data preview
    fig_pos, fig_rot = forward_kinematics.prepare_robot_example_figure("../data/STBOX_00009")

    fig_pos.tight_layout()
    save_latex_figure(fig_pos, output_dir / "robot_fk_position.pdf", width_fraction=FULL_WIDTH)

    fig_rot.tight_layout()
    save_latex_figure(fig_rot, output_dir / "robot_fk_orientation.pdf", width_fraction=FULL_WIDTH)


if __name__ == "__main__":
    main()
