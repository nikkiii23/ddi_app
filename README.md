# Polypharmacy Clinical Decision Support Tool

A Flask web app for drug-drug interaction (DDI) analysis, built on top of the
GNN-based DDI prediction notebook.

---

## Project Structure

```
ddi_app/
├── app.py               ← Flask routes
├── ddi_engine.py        ← Backend logic (refactored from notebook)
├── requirements.txt
├── data/
│   ├── ddi_scores.xlsx  ← Precomputed pairwise DDI scores (from notebook output)
│   └── drug_list.csv    ← Drug list with disease_group and brand_names
├── templates/
│   └── index.html       ← Single-page UI
└── static/
    ├── style.css
    └── script.js
```

---

## Setup (VS Code)

### 1. Create & activate virtual environment
```bash
cd ddi_app
python -m venv venv

# Windows
venv\Scripts\activate

# macOS/Linux
source venv/bin/activate
```

### 2. Install dependencies
```bash
pip install -r requirements.txt
```

### 3. Prepare your data files

#### `data/ddi_scores.xlsx`
Must have columns: `drug1`, `drug2`, `score`
- `drug1` / `drug2`: generic drug names
- `score`: float 0–1 (from your notebook's model predictions)

To generate from your notebook, add this cell at the end:
```python
# Export all pairwise scores to Excel
rows = []
for (i, j), s in zip(all_pairs, all_scores):
    rows.append({
        "drug1": idx_to_name[i],
        "drug2": idx_to_name[j],
        "score": float(s)
    })
pd.DataFrame(rows).to_excel("ddi_scores.xlsx", index=False)
```

#### `data/drug_list.csv`
Columns: `drug_name`, `disease_group`, `brand_names`
- `brand_names`: pipe-separated (`Lipitor|Torvast`)
- `disease_group`: one of: `Diabetes`, `Cholesterol`, `Hypertension`,
  `Heart Ailment`, `Anti-coagulants`, `Anti-platelets`

A sample file with 92 drugs is included.

---

## Run the App

```bash
python app.py
```

Then open: **http://localhost:5000**

---

## How to Use

1. **Select a disease category** from the dropdown
2. **Search and select 3–5 drugs** (type to filter, brand names shown)
3. Click **Analyse Interactions**
4. View:
   - 🔴/🟡/🟢 Overall risk level
   - Pairwise risk table with score bars
   - ⚠️ Problem drug(s) identified
   - 💡 Safer alternative combination suggestion

---

## Risk Thresholds (from notebook)

| Score Range | Risk Level |
|-------------|-----------|
| > 0.8       | HIGH      |
| 0.4 – 0.8   | MODERATE  |
| < 0.4       | LOW       |

---

## Notebook Integration

`ddi_engine.py` directly reuses the notebook's:
- `get_risk_label()` — same thresholds as `risk_level()` / `risk_category()`
- `compute_total_risk()` — sum of squares
- `find_best_combination()` — single drug replacement
- `find_best_combination_two_replacements()` — two-drug replacement
- `analyze_polypharmacy()` — main engine

The only addition is `get_ddi_score()` which does an O(1) dict lookup
from the precomputed `ddi_scores.xlsx` instead of running the GNN live.

---

## Dependencies

- Python 3.10+
- Flask 3.x
- Pandas 2.x
- OpenPyXL 3.x (for .xlsx reading)
- (Frontend) Bootstrap 5, Select2, jQuery — loaded from CDN
