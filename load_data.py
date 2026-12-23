"""Read NASA's .mat files and build one table with a row for every discharge cycle."""
from datetime import datetime, timedelta
from pathlib import Path

import numpy as np
import pandas as pd
from scipy.integrate import trapezoid
from scipy.io import loadmat

DATA = Path(__file__).parent / "data"

CHARGE_CURRENT = 1.5      # A, the constant current part of each charge
LOWEST_CURRENT = 0.02     # A, anything smaller is the sensor's offset
VOLTAGE_RANGE = (0.5, 4.5)  # V, readings outside this are sensor glitches


def start_time(test):
    """NASA stores dates as [year, month, day, hour, minute, seconds]."""
    year, month, day, hour, minute, seconds = test["time"]
    return datetime(int(year), int(month), int(day), int(hour), int(minute)) + timedelta(seconds=float(seconds))


def clean_curve(test):
    """Time (h), current (A), voltage (V) and temperature (C) without glitches."""
    data = test["data"]
    names = ["Time", "Current_measured", "Voltage_measured", "Temperature_measured"]
    time, current, voltage, temperature = (np.asarray(data[name], float) for name in names)
    good = (voltage > VOLTAGE_RANGE[0]) & (voltage < VOLTAGE_RANGE[1])
    return time[good] / 3600, current[good], voltage[good], temperature[good]


def discharge_values(test):
    """Capacity, energy, temperature and the voltage curve of one discharge."""
    time, current, voltage, temperature = clean_curve(test)
    loaded = current < -1.0                       # the 2 A load is switched on
    last = np.flatnonzero(loaded)[np.argmin(voltage[loaded])]  # the cutoff voltage
    part = loaded & (np.arange(len(time)) <= last)
    t, amps, volts = time[part], -current[part], voltage[part]
    passed = np.concatenate([[0], np.cumsum(np.diff(t) * (amps[1:] + amps[:-1]) / 2)])
    capacity = float(np.ravel(test["data"]["Capacity"])[0])   # NASA's own value
    mean_voltage = trapezoid(volts * amps, t) / passed[-1]
    values = {
        "discharge_capacity_Ah": capacity,
        "discharge_energy_Wh": capacity * mean_voltage,
        "mean_discharge_voltage_V": mean_voltage,
        "cutoff_voltage_V": volts[-1],
        "peak_temperature_C": temperature.max(),
    }
    return values, (passed, volts)


def charge_values(tests):
    """Totals over every charge since the last discharge (sometimes there are two)."""
    capacity = energy = constant_current = hours_held = 0.0
    for test in tests:
        time, current, voltage, _ = clean_curve(test)
        amps = np.where(current > LOWEST_CURRENT, current, 0)
        capacity += trapezoid(amps, time)
        energy += trapezoid(amps * voltage, time)
        full_current = np.where(amps > 0.95 * CHARGE_CURRENT, amps, 0)
        constant_current += trapezoid(full_current, time)
        # After the constant current part, voltage is held while current falls.
        holding = (amps > 0) & (amps <= 0.95 * CHARGE_CURRENT) & (voltage > 4.15)
        hours_held += trapezoid(holding.astype(float), time)
    return capacity, energy, constant_current, hours_held


def load_cell(cell):
    """Return (table with one row per discharge, list of voltage curves)."""
    tests = loadmat(DATA / f"{cell}.mat", simplify_cells=True)[cell]["cycle"]
    rows, curves, charges = [], [], []
    resistance = {"electrolyte_resistance_ohm": np.nan, "charge_transfer_resistance_ohm": np.nan}
    previous_end = None

    for test in tests:
        if test["type"] == "charge":
            charges.append(test)
        elif test["type"] == "impedance":
            resistance = {
                "electrolyte_resistance_ohm": float(np.real(test["data"]["Re"])),
                "charge_transfer_resistance_ohm": float(np.real(test["data"]["Rct"])),
            }
        else:
            values, curve = discharge_values(test)
            row = {"cell": cell, "cycle": len(rows) + 1, **values, **resistance}
            start = start_time(test)
            row["hours_since_last_discharge"] = (
                (start - previous_end).total_seconds() / 3600 if previous_end else np.nan)
            previous_end = start + timedelta(seconds=float(np.max(test["data"]["Time"])))

            capacity, energy, constant_current, hours_held = charge_values(charges)
            # A charge far from the discharge capacity means a record is missing or
            # the charge was only a top-up, so its values are left blank.
            if 0.8 < capacity / row["discharge_capacity_Ah"] < 1.2:
                row["charge_capacity_Ah"] = capacity
                row["coulombic_efficiency"] = row["discharge_capacity_Ah"] / capacity
                row["energy_efficiency"] = row["discharge_energy_Wh"] / energy
                row["constant_current_fraction"] = constant_current / capacity
                row["voltage_hold_h"] = hours_held
            rows.append(row)
            curves.append(curve)
            charges = []

    table = pd.DataFrame(rows)
    table["capacity_retention_pct"] = 100 * table["discharge_capacity_Ah"] / table["discharge_capacity_Ah"].iloc[0]
    return table, curves
