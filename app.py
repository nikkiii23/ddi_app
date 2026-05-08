"""
Polypharmacy Clinical Decision Support Tool
Flask backend — uses ddi_engine.py (refactored from notebook)
"""

import os
from flask import Flask, render_template, request, jsonify
import ddi_engine as engine

app = Flask(__name__)

# ─── DATA PATHS ──────────────────────────────────────────
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DDI_SCORES_PATH = os.path.join(BASE_DIR, "data", "ddi_scores.xlsx")
DRUG_LIST_PATH  = os.path.join(BASE_DIR, "data", "drug_list.csv")

# Load data once at startup
engine.load_data(DDI_SCORES_PATH, DRUG_LIST_PATH)

# ─── ROUTES ──────────────────────────────────────────────

@app.route("/")
def index():
    categories = engine.get_all_categories()
    return render_template("index.html", categories=categories)


@app.route("/api/drugs")
def api_drugs():
    """Return drugs filtered by optional category, with optional search."""
    query = request.args.get("q", "").strip().lower()
    category = request.args.get("category", "").strip()

    results = []
    
    # If category is specified, get drugs from that category
    if category:
        drugs_list = engine.get_drugs_by_category(category)
        for d in drugs_list:
            generic = d.get("generic", "")
            brands = d.get("brands", "")
            
            # Build display text
            display = generic
            if brands:
                display = f"{generic} ({brands})"
            
            # Apply search filter
            if query and query not in display.lower():
                continue
            
            results.append({
                "id": generic,
                "text": display
            })
    else:
        # Otherwise get all drugs
        all_drugs = engine._drug_df
        for _, row in all_drugs.iterrows():
            generic = row["drug_name"]
            brands = str(row.get("brand_names", ""))
            
            # Build display text
            display = generic
            if brands and brands != "nan":
                display = f"{generic} ({brands.replace('|', ', ')})"
            
            # Apply search filter
            if query and query not in display.lower():
                continue
            
            results.append({
                "id": generic,
                "text": display
            })

    return jsonify(results)


@app.route("/api/analyze", methods=["POST"])
def api_analyze():
    """Accept list of drug names (generic or brand), run analysis, return JSON."""
    data = request.get_json(force=True)
    raw_drugs = data.get("drugs", [])

    if not isinstance(raw_drugs, list):
        return jsonify({"error": "drugs must be a list"}), 400

    # Filter blanks
    raw_drugs = [d.strip() for d in raw_drugs if d.strip()]

    if len(raw_drugs) < 2:
        return jsonify({"error": "Please select at least 2 drugs."}), 400

    if len(raw_drugs) > 10:
        return jsonify({"error": "Maximum 10 drugs allowed."}), 400

    # Map brand → generic where needed
    generic_drugs = []
    unresolved = []
    for name in raw_drugs:
        generic = engine.brand_to_generic(name)
        if generic:
            generic_drugs.append(generic)
        else:
            unresolved.append(name)

    if unresolved:
        return jsonify({"error": f"Could not resolve drug(s): {', '.join(unresolved)}"}), 400

    # Deduplicate preserving order
    seen = set()
    unique_drugs = []
    for d in generic_drugs:
        if d.lower() not in seen:
            seen.add(d.lower())
            unique_drugs.append(d)

    if len(unique_drugs) < 2:
        return jsonify({"error": "Please select at least 2 distinct drugs."}), 400

    result = engine.analyze_polypharmacy(unique_drugs)
    return jsonify(result)


# ─── RUN ────────────────────────────────────────────────

if __name__ == "__main__":
    print("Starting Polypharmacy Clinical Decision Support Tool...")
    print(f"DDI scores: {DDI_SCORES_PATH}")
    print(f"Drug list:  {DRUG_LIST_PATH}")
    app.run(debug=True, host="0.0.0.0", port=5001)
