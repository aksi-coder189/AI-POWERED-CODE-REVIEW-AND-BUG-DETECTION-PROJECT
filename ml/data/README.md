# Dataset Instructions

Place `kc1.csv` in this directory before running `python -m ml.train`.

## Download

```bash
# Option 1 — GitHub mirror
wget https://raw.githubusercontent.com/klainfo/NASADefectDataset/master/KC1/KC1.csv -O kc1.csv

# Option 2 — PROMISE repository
# https://zenodo.org/record/268437
```

## Required columns

| Column | Type | Description |
|--------|------|-------------|
| `loc` | int | Lines of code |
| `complexity` | int | Cyclomatic complexity |
| `functions` | int | Number of functions |
| `nesting` | int | Max nesting depth |
| `avg_params` | float | Avg parameters per function |
| `defective` | int | 0 = clean, 1 = defective |

If your CSV uses different column names, edit the `FEATURES` list in `ml/train.py`.
