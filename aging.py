"""Turn the cycle table into aging results: fade rate, cycles to 80% and abnormal cycles."""
import numpy as np

END_OF_LIFE = 80      # % of the first capacity
WINDOW = 9            # cycles in the rolling median
SPREADS = 4           # how many typical distances from the trend count as abnormal
SMALLEST_JUMP = 0.015  # ignore anything within 1.5% of the trend
LONG_REST = 24        # hours


def fade_rate(table):
    """Slope of a straight line through capacity retention, in % lost per cycle."""
    slope, _ = np.polyfit(table["cycle"], table["capacity_retention_pct"], 1)
    return -slope


def cycles_to_end_of_life(table):
    """(first cycle below 80%, first cycle after which it never comes back above)."""
    below = table["capacity_retention_pct"] < END_OF_LIFE
    if not below.any():
        return None, None
    first = int(table.loc[below, "cycle"].min())
    last_above = int(table.loc[~below, "cycle"].max())
    stays = last_above + 1 if last_above < table["cycle"].max() else None
    return first, stays


def flag_abnormal(table):
    """Add the capacity trend and mark cycles that sit far away from it.

    The trend is a rolling median, which one odd cycle can't pull up or down.
    The typical distance from it is the median absolute deviation (MAD). The
    factor 1.4826 makes the MAD comparable to a standard deviation.
    """
    capacity = table["discharge_capacity_Ah"]
    trend = capacity.rolling(WINDOW, center=True, min_periods=3).median()
    distance = (capacity - trend).abs()
    typical = 1.4826 * distance.median()
    limit = np.maximum(SPREADS * typical, SMALLEST_JUMP * trend)
    table["capacity_trend_Ah"] = trend
    table["abnormal"] = distance > limit
    return table


def summarize(cell, table):
    first, stays = cycles_to_end_of_life(table)
    abnormal = table[table["abnormal"]]
    # Capacity recovers during a long rest, and the next cycles still show it.
    rested = table["hours_since_last_discharge"] > LONG_REST
    recovering = rested.rolling(3, min_periods=1).max().astype(bool)
    above = abnormal["discharge_capacity_Ah"] > abnormal["capacity_trend_Ah"]
    return {
        "cell": cell,
        "cycles": len(table),
        "first_capacity_Ah": table["discharge_capacity_Ah"].iloc[0],
        "last_capacity_Ah": table["discharge_capacity_Ah"].iloc[-1],
        "cutoff_voltage_V": table["cutoff_voltage_V"].max(),
        "fade_rate_pct_per_cycle": fade_rate(table),
        "first_cycle_below_80pct": first,
        "stays_below_80pct_from": stays,
        "abnormal_cycles": len(abnormal),
        "abnormal_above_trend": int(above.sum()),
        "abnormal_after_long_rest": int((table["abnormal"] & recovering).sum()),
    }
