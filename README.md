# NASA battery aging analysis

This tool reads NASA's aging tests on four 18650 lithium-ion cells and turns them into a full cycling report. One command makes a table with a row for every cycle, 12 metrics per cycle, a list of abnormal cycles and five figures.

## Results

| Cell | Fade rate (% per cycle) | First cycle below 80% | Cutoff voltage (V) | Abnormal cycles |
|---|---|---|---|---|
| B0005 | 0.21 | 101 | 2.7 | 9 |
| B0006 | 0.25 | 61 | 2.5 | 21 |
| B0007 | 0.17 | 124 | 2.2 | 6 |
| B0018 | 0.21 | 75 | 2.5 | 8 |

Percentages are relative to each cell's first discharge. A straight line is a simplification, because the fade slows down in later cycles.

![Six main metrics for four cells](figures/main_metrics.png)

- B0006 fades fastest. Its mean discharge voltage and energy efficiency also fall the most.
- NASA stopped the discharges at different voltages. A deeper discharge didn't mean faster fade here, because B0007 was discharged the deepest and fades slowest. There are only four cells, so this could be differences between cells.
- B0005 drops below 80% at cycle 101, comes back above it after cycle 102 and stays below from cycle 105.

![Six diagnostic metrics for four cells](figures/diagnostic_metrics.png)

- Both resistances rise in B0005, B0006 and B0007 as capacity falls. B0018 changes much less.
- As the cells age, less of each charge happens at full current and more happens while the voltage is held.

![Voltage curves for every discharge](figures/voltage_curves.png)

### Abnormal cycles

![Capacity with abnormal cycles marked](figures/abnormal_cycles.png)

Each capacity is compared with a rolling median of 9 cycles. A cycle is abnormal when it is more than 4 typical distances from that trend and also more than 1.5% away. The typical distance is the median absolute deviation, scaled to match a standard deviation.

Most abnormal cycles sit above the trend. 23 of the 44 are one of the first three discharges after a gap of more than 24 hours, when a rested cell gets some capacity back. The count depends on the settings at the top of `aging.py`.

![Capacity retention for every cycle](figures/retention_map.png)

## Run it

You need Python 3.9 or newer. The four `.mat` files are in the `data` folder.

```
pip install -r requirements.txt
python run_report.py
```

The figures go to `figures` and the tables to `results`.

## How it works

- `load_data.py` reads the files and works out the metrics for each cycle.
- `aging.py` finds the fade rate, the cycles to 80% and the abnormal cycles.
- `run_report.py` runs everything and draws the figures.

## Problems in the data

- Some voltage readings jump as high as 8.4 V. Readings above 4.5 V are removed.
- Capacity is NASA's own value. All other metrics are calculated from the measured current and voltage.
- Some charges are missing, are only a top-up or are far too large for the discharge that follows, such as cycle 12 of B0005, B0006 and B0007. Charge metrics and efficiencies are blank there.
- Coulombic efficiency goes above 1 after some rests, because the cell delivers recovered capacity that wasn't part of the last charge.
- B0005, B0006 and B0007 have no resistance values for the first 19 cycles.

## Data source

B. Saha and K. Goebel (2007). Battery Data Set, NASA Prognostics Data Repository, NASA Ames Research Center, Moffett Field, CA. NASA's download link wasn't working in December 2026, so the `.mat` files here come from a public copy on GitHub. It was identical to two other public copies.
