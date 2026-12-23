"""Make every table and figure.

Run with:  python run_report.py
"""
from pathlib import Path

import matplotlib
matplotlib.use("Agg")  # save plots to files instead of opening windows
import matplotlib.pyplot as plt
import pandas as pd

from aging import END_OF_LIFE, flag_abnormal, summarize
from load_data import load_cell

HERE = Path(__file__).parent
FIGURES, RESULTS = HERE / "figures", HERE / "results"

CELLS = {"B0005": "tab:blue", "B0006": "tab:orange", "B0007": "tab:green", "B0018": "tab:purple"}

MAIN_METRICS = {
    "capacity_retention_pct": "Capacity retention (%)",
    "discharge_capacity_Ah": "Discharge capacity (Ah)",
    "discharge_energy_Wh": "Discharge energy (Wh)",
    "mean_discharge_voltage_V": "Mean discharge voltage (V)",
    "coulombic_efficiency": "Coulombic efficiency",
    "energy_efficiency": "Energy efficiency",
}
DIAGNOSTIC_METRICS = {
    "charge_capacity_Ah": "Charge capacity (Ah)",
    "constant_current_fraction": "Constant current fraction",
    "voltage_hold_h": "Voltage hold time (h)",
    "peak_temperature_C": "Peak discharge temperature (°C)",
    "electrolyte_resistance_ohm": "Electrolyte resistance (Ω)",
    "charge_transfer_resistance_ohm": "Charge transfer resistance (Ω)",
}


def save(fig, name):
    fig.savefig(FIGURES / name, dpi=150)
    plt.close(fig)


def plot_metrics(tables, metrics, name):
    """Six panels, one metric each, with one line per cell."""
    fig, axes = plt.subplots(3, 2, figsize=(11, 11), sharex=True, layout="constrained")
    for ax, (column, label) in zip(axes.flat, metrics.items()):
        for cell, table in tables.items():
            ax.plot(table["cycle"], table[column], color=CELLS[cell], lw=1.3, label=cell)
        ax.set_ylabel(label)
        ax.grid(alpha=0.3)
    axes[0, 0].legend(frameon=False)
    if "capacity_retention_pct" in metrics:
        axes[0, 0].axhline(END_OF_LIFE, color="0.4", ls="--", lw=1)
    for ax in axes[-1]:
        ax.set_xlabel("Cycle")
    save(fig, name)


def plot_abnormal(tables):
    """Capacity, its trend and the flagged cycles, one panel per cell."""
    fig, axes = plt.subplots(2, 2, figsize=(11, 7.5), sharex=True, sharey=True, layout="constrained")
    for ax, (cell, table) in zip(axes.flat, tables.items()):
        odd = table[table["abnormal"]]
        ax.plot(table["cycle"], table["discharge_capacity_Ah"], ".", color="0.6", ms=5, label="Measured")
        ax.plot(table["cycle"], table["capacity_trend_Ah"], color=CELLS[cell], lw=1.3, label="Rolling median")
        ax.plot(odd["cycle"], odd["discharge_capacity_Ah"], "o", mfc="none", mec="tab:red", label="Abnormal")
        ax.set_title(f"{cell}: {len(odd)} abnormal cycles", fontsize=11)
        ax.legend(frameon=False, fontsize=8)
        ax.grid(alpha=0.3)
    fig.supxlabel("Cycle")
    fig.supylabel("Discharge capacity (Ah)")
    save(fig, "abnormal_cycles.png")


def plot_voltage_curves(curves):
    """Voltage against capacity for every discharge, colored by cycle number."""
    longest = max(len(cell_curves) for cell_curves in curves.values())
    colors = plt.cm.ScalarMappable(plt.Normalize(1, longest), "viridis")
    fig, axes = plt.subplots(2, 2, figsize=(11, 7.5), sharex=True, sharey=True, layout="constrained")
    for ax, (cell, cell_curves) in zip(axes.flat, curves.items()):
        for number, (capacity, voltage) in enumerate(cell_curves, start=1):
            ax.plot(capacity, voltage, color=colors.to_rgba(number), lw=0.6)
        ax.set_title(cell, fontsize=11)
        ax.grid(alpha=0.3)
    fig.supxlabel("Discharge capacity (Ah)")
    fig.supylabel("Voltage (V)")
    fig.colorbar(colors, ax=axes, label="Cycle")
    save(fig, "voltage_curves.png")


def plot_retention_map(tables):
    """One row per cell, colored by how much capacity is left."""
    grid = pd.DataFrame({cell: table.set_index("cycle")["capacity_retention_pct"] for cell, table in tables.items()}).T
    fig, ax = plt.subplots(figsize=(11, 2.6), layout="constrained")
    image = ax.imshow(grid, aspect="auto", cmap="RdYlGn", vmin=60, vmax=100,
                      extent=(0.5, grid.shape[1] + 0.5, len(grid) - 0.5, -0.5), interpolation="nearest")
    ax.set_yticks(range(len(grid)), grid.index)
    ax.set_xlabel("Cycle")
    fig.colorbar(image, label="Retention (%)")
    save(fig, "retention_map.png")


def main():
    FIGURES.mkdir(exist_ok=True)
    RESULTS.mkdir(exist_ok=True)
    tables, curves = {}, {}
    for cell in CELLS:
        table, curves[cell] = load_cell(cell)
        tables[cell] = flag_abnormal(table)

    plot_metrics(tables, MAIN_METRICS, "main_metrics.png")
    plot_metrics(tables, DIAGNOSTIC_METRICS, "diagnostic_metrics.png")
    plot_abnormal(tables)
    plot_voltage_curves(curves)
    plot_retention_map(tables)

    summary = pd.DataFrame([summarize(cell, table) for cell, table in tables.items()])
    everything = pd.concat(tables.values(), ignore_index=True)
    summary.to_csv(RESULTS / "summary.csv", index=False, float_format="%.4g")
    everything.to_csv(RESULTS / "cycle_table.csv", index=False, float_format="%.5g")
    everything[everything["abnormal"]].to_csv(RESULTS / "abnormal_cycles.csv", index=False, float_format="%.5g")

    print(summary.set_index("cell").T.to_string(float_format=lambda value: f"{value:.3g}"))
    print(f"\nSaved 5 figures to {FIGURES.name}/ and 3 tables to {RESULTS.name}/")


if __name__ == "__main__":
    main()
