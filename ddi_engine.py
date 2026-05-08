# =========================================================
# DDI ENGINE — Refactored from notebook logic
# Uses precomputed ddi_scores.xlsx for lookups
# =========================================================

import pandas as pd
from itertools import combinations, product

# ─── GLOBALS (loaded once at startup) ────────────────────
_ddi_df = None       # pairwise scores DataFrame
_drug_df = None      # drug list with category + brand names
_score_lookup = {}   # fast dict: (drug1_lower, drug2_lower) → score


def load_data(ddi_path: str, drug_list_path: str):
    """Load data files and build lookup structures. Call once at app start."""
    global _ddi_df, _drug_df, _score_lookup

    # --- DDI scores ---
    _ddi_df = pd.read_excel(ddi_path)
    # Normalise column names to lowercase
    _ddi_df.columns = [c.strip().lower() for c in _ddi_df.columns]

    # Build fast lookup dict (bidirectional)
    _score_lookup = {}
    for _, row in _ddi_df.iterrows():
        d1 = str(row["drug1"]).strip().lower()
        d2 = str(row["drug2"]).strip().lower()
        score = float(row["score"])
        _score_lookup[(d1, d2)] = score
        _score_lookup[(d2, d1)] = score

    # --- Drug list ---
    _drug_df = pd.read_csv(drug_list_path)
    _drug_df.columns = [c.strip().lower() for c in _drug_df.columns]

    # Normalize drug_name to lowercase for matching
    _drug_df["drug_name_lower"] = _drug_df["drug_name"].str.strip().str.lower()


# ─── CORE FUNCTIONS (directly from notebook) ──────────────

def get_ddi_score(drug1: str, drug2: str) -> float:
    """Return DDI risk score (0–1). Returns 0.0 if not found."""
    key = (drug1.strip().lower(), drug2.strip().lower())
    return _score_lookup.get(key, 0.0)


def get_risk_label(score: float) -> str:
    """Risk label from notebook logic (risk_level / risk_category)."""
    if score < 0.4:
        return "LOW"
    elif score > 0.8:
        return "HIGH"
    else:
        return "MODERATE"


def compute_total_risk(scores: list) -> float:
    """Calculate overall risk score using a weighted average of max and mean."""
    if not scores:
        return 0.0
    max_score = max(scores)
    avg_score = sum(scores) / len(scores)
    return (max_score * 0.6) + (avg_score * 0.4)


def find_best_replacements(user_drugs: list, drug_df: pd.DataFrame, max_replacements: int = 3) -> dict | None:
    """Unified engine to find best combination using 1, 2, or 3 replacements."""
    best_solutions_by_n = {}

    for n in range(1, max_replacements + 1):
        best_n_solution = None
        best_n_score = float("inf")

        for drugs_to_replace in combinations(user_drugs, n):
            # Enforce metformin rule: do not replace metformin
            if 'metformin' in drugs_to_replace:
                continue
            
            options_list = []
            valid_combination = True
            for drug in drugs_to_replace:
                row = drug_df[drug_df["drug_name_lower"] == drug]
                if len(row) == 0:
                    valid_combination = False
                    break
                group = row.iloc[0]["disease_group"]
                opts = drug_df[drug_df["disease_group"] == group]["drug_name_lower"].tolist()
                opts = [x for x in opts if x != drug]
                if not opts:
                    valid_combination = False
                    break
                options_list.append(opts)
            
            if not valid_combination:
                continue

            for alt_tuple in product(*options_list):
                new_drugs = list(user_drugs)
                for i, old_drug in enumerate(drugs_to_replace):
                    idx = new_drugs.index(old_drug)
                    new_drugs[idx] = alt_tuple[i]
                
                # Check for duplicates in new prescription
                if len(set(new_drugs)) != len(new_drugs):
                    continue

                pair_scores = []
                valid = True
                
                for i in range(len(new_drugs)):
                    for j in range(i + 1, len(new_drugs)):
                        s = get_ddi_score(new_drugs[i], new_drugs[j])
                        pair_scores.append(s)
                        if s > 0.7:
                            valid = False
                            break
                    if not valid:
                        break
                
                if not valid:
                    continue
                
                total = compute_total_risk(pair_scores)
                if total < best_n_score:
                    best_n_score = total
                    best_n_solution = {
                        "type": f"replace_{n}",
                        "replaced_drugs": list(drugs_to_replace),
                        "new_drugs": list(alt_tuple),
                        "new_combination": new_drugs,
                        "score": total,
                    }
        
        if best_n_solution:
            best_solutions_by_n[n] = best_n_solution

    # Select the optimal solution
    # Primary goal: Achieve LOW risk (<0.4) with the fewest replacements
    best_overall = None
    for n in range(1, max_replacements + 1):
        if n in best_solutions_by_n:
            current = best_solutions_by_n[n]
            if best_overall is None:
                best_overall = current
            else:
                # If we ALREADY achieved a LOW risk score with fewer replacements, stop looking!
                if best_overall["score"] < 0.4:
                    break
                
                # Otherwise, prefer higher replacements only if they achieve LOW risk, 
                # or if they significantly improve a non-LOW score (by at least 0.05)
                if current["score"] < 0.4 or current["score"] < best_overall["score"] - 0.05:
                    best_overall = current
    
    return best_overall


def analyze_polypharmacy(user_drugs: list) -> dict:
    """
    Main engine — adapted from notebook's analyze_polypharmacy().
    user_drugs: list of generic drug names (strings).
    Returns a structured result dict.
    """
    drug_df = _drug_df

    user_drugs = [d.lower().strip() for d in user_drugs]

    pairs = list(combinations(user_drugs, 2))
    pair_scores = {}
    for d1, d2 in pairs:
        pair_scores[(d1, d2)] = get_ddi_score(d1, d2)

    scores = list(pair_scores.values())
    overall_score = compute_total_risk(scores) if scores else 0.0
    overall_label = get_risk_label(overall_score)

    high_pairs = [(pair, s) for pair, s in pair_scores.items() if s > 0.8]
    problem_drugs = set()
    for (a, b), _ in high_pairs:
        problem_drugs.add(a)
        problem_drugs.add(b)

    best_solution = find_best_replacements(user_drugs, drug_df, max_replacements=3)

    if best_solution:
        replaced = best_solution["replaced_drugs"]
        best_alt = best_solution["new_drugs"]
        best_alt_score = best_solution["score"]
        new_combo = best_solution["new_combination"]
        note = None
    else:
        replaced = None
        best_alt = None
        best_alt_score = None
        new_combo = None
        note = "No safer alternative found within the same disease categories."

    # Enrich: map lowercase drug names back to display names + brand names
    def enrich(name_lower):
        if name_lower is None:
            return None
        row = drug_df[drug_df["drug_name_lower"] == name_lower]
        if len(row) == 0:
            return {"generic": name_lower.title(), "brands": "", "category": ""}
        r = row.iloc[0]
        brands_raw = str(r.get("brand_names", "")) if str(r.get("brand_names","")) != "nan" else ""
        return {
            "generic": r["drug_name"],
            "brands": brands_raw.replace("|", ", "),
            "category": r.get("disease_group", ""),
        }

    return {
        "overall_score": round(float(overall_score), 4),
        "overall_label": overall_label,
        "pairwise": [
            {
                "drug1": a.title(),
                "drug2": b.title(),
                "score": round(float(s), 4),
                "risk": get_risk_label(s),
            }
            for (a, b), s in pair_scores.items()
        ],
        "problem_drugs": [enrich(d) for d in problem_drugs],
        "replaced_drug": replaced if not isinstance(replaced, list) else replaced,
        "suggested_alternative": best_alt,
        "alt_enriched": (
            enrich(best_alt)
            if isinstance(best_alt, str)
            else ([enrich(x) for x in best_alt] if isinstance(best_alt, list) else None)
        ),
        "new_combination": [enrich(d) for d in new_combo] if new_combo else None,
        "alternative_score": round(float(best_alt_score), 4) if best_alt_score is not None else None,
        "note": note,
    }


# ─── HELPERS FOR FRONTEND ─────────────────────────────────

def get_drugs_by_category(category: str) -> list:
    """Return list of {generic, brands, category} for a disease group."""
    if _drug_df is None:
        return []
    subset = _drug_df[_drug_df["disease_group"].str.lower() == category.lower()]
    result = []
    for _, row in subset.iterrows():
        brands_raw = str(row["brand_names"]) if str(row.get("brand_names","")) != "nan" else ""
        brands_display = brands_raw.replace("|", ", ")
        result.append({
            "generic": row["drug_name"],
            "brands": brands_display,
            "category": row["disease_group"],
        })
    return result


def get_all_categories() -> list:
    """Return distinct disease groups."""
    if _drug_df is None:
        return []
    return sorted(_drug_df["disease_group"].dropna().unique().tolist())


def brand_to_generic(brand_name: str) -> str | None:
    """Map a brand or generic name (case-insensitive) back to generic drug_name."""
    if _drug_df is None:
        return None
    brand_lower = brand_name.strip().lower()
    for _, row in _drug_df.iterrows():
        generic_lower = str(row["drug_name"]).strip().lower()
        if brand_lower == generic_lower:
            return row["drug_name"]
        brands_raw = str(row.get("brand_names", ""))
        # Support both pipe and comma separators
        sep = "|" if "|" in brands_raw else ","
        brand_list = [b.strip().lower() for b in brands_raw.split(sep) if b.strip()]
        if brand_lower in brand_list:
            return row["drug_name"]
    return None
