"""The frozen scoring rules (EVAL_RULES.md sections 2-4, 8), pinned on hand-made rows. Run: python -m pytest tests"""
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "scripts"))
import evaluate as E  # noqa: E402


def gold(**kw):
    g = {"compound_name": "Rapamycin", "species": "Caenorhabditis elegans", "strain": "N2", "dosage": "10 µM",
         "gender": "Unknown", "avg_lifespan_change_percent": "13", "max_lifespan_change_percent": ""}
    g.update(kw)
    return g


def row(**kw):
    e = {"compound": "rapamycin", "species": "C. elegans", "strain": "N2 (wild type)", "dosage": "10 μM",
         "sex": "Hermaphrodite", "condition": "standard", "mean_lifespan_change_percent": "13.0",
         "median_lifespan_change_percent": "not reported", "maximum_lifespan_change_percent": "not reported"}
    e.update(kw)
    return e


# ---------- compound ----------

def test_compound_greek_letters_and_abbreviation_in_brackets():
    assert E.compound_match("17-alpha-estradiol", "17-α-estradiol (EST)")
    assert E.compound_match("Acarbose", "Acarbose (ACA)")


def test_compound_roman_numerals_kept():
    assert not E.compound_match("Glyceollin I", "Glyceollin II")


def test_compound_stop_words_and_single_letter_prefixes_ignored():
    assert E.compound_match("Cinnamon extract", "Cinnamon")
    assert E.compound_match("D-glucosamine", "Glucosamine")


def test_compound_long_token_typo_tolerated_short_token_exact():
    assert E.compound_match("Lovastin", "Lovastatin")
    assert not E.compound_match("Rutin", "Ruthin")


def test_compound_numeric_locants_ignored_known_limitation():
    # locants are single characters and get dropped, and 6+ letter tokens allow typos, so isomers match
    # (PROJECT_LOG 9zn: a stricter rule raises avg agreement by 1.3-2.0 points; the frozen rule is kept)
    assert E.compound_match("3-methylxanthine", "1,7-dimethylxanthine")
    assert E.compound_match("6,7-Dihydroxyflavone", "7,8-Dihydroxyflavone")


# ---------- species, sex, strain ----------

def test_species_genus_initial_only():
    assert E.species_match("Caenorhabditis elegans", "C. elegans")
    assert not E.species_match("Caenorhabditis elegans", "Caenorhabditis briggsae")
    assert not E.species_match("Drosophila melanogaster", "Mus musculus")


def test_sex_unknown_gold_accepts_non_specific_answers():
    assert E.sex_match("Unknown", "Hermaphrodite")
    assert E.sex_match("Unknown", "Mixed")
    assert not E.sex_match("Unknown", "Female")
    assert E.sex_match("Male", "males")
    assert not E.sex_match("Male", "Female")


def test_short_strain_must_be_a_whole_word():
    assert E.strain_match("N2", "N2 (wild type)")
    assert not E.strain_match("N2", "N27")
    assert E.strain_match("Canton S", "Canton-S")


# ---------- dose ----------

def test_dose_molar_units_to_micromolar():
    assert E.dose("500 nM") == (0.5, "µM")
    assert E.dose("1 mM") == (1000.0, "µM")
    assert E.dosage_match("10 µM", "0.01 mM")


def test_dose_bare_decimal_is_a_fraction():
    assert E.dose("0.0001") == (0.01, "%")


def test_dose_unit_spellings():
    assert E.dose("1.5 mg mL−1") == (1.5, "mg/ml")
    assert E.dose("200 mg/kg food") == (200.0, "ppm")


def test_unusable_gold_dose_is_treated_as_empty():
    assert not E.gold_dose_usable("0.00%")
    assert not E.gold_dose_usable("1 gr")
    assert E.gold_dose_usable("10 µM")


def test_dose_needs_same_unit_and_value_within_one_percent():
    assert E.dosage_match("100 ppm", "100.5 ppm")
    assert not E.dosage_match("100 ppm", "102 ppm")
    assert not E.dosage_match("100 ppm", "100 mg/kg")


# ---------- lifespan numbers ----------

def test_tolerance():
    assert E.tol("14.24") == 0.5
    assert abs(E.tol("0.28") - 0.028) < 1e-12
    assert E.tol("13") == 0.5


def test_avg_matches_mean_or_median():
    assert E.score_avg("13", row(mean_lifespan_change_percent="9", median_lifespan_change_percent="13.4")) == "correct"
    assert E.score_avg("13", row(mean_lifespan_change_percent="13.6")) == "wrong"
    assert E.score_avg("13", row(mean_lifespan_change_percent="not reported")) == "missed"


def test_empty_gold_records_abstain_or_check():
    assert E.score_max("", row()) == "abstain_ok"
    assert E.score_max("", row(maximum_lifespan_change_percent="15.7")) == "check"


# ---------- alignment and the primary pick ----------

def test_wrong_dose_is_a_dosage_error_not_a_missing_entry():
    r = E.score_field(gold(), [row(dosage="1 µM")], "dosage")
    assert r["status"] == "wrong"
    assert E.score_field(gold(), [row(dosage="1 µM")], "species")["status"] == "not_found"


def test_conflicting_numbers_primary_is_the_standard_row():
    rows = [row(condition="25 °C", mean_lifespan_change_percent="20"), row(condition="standard")]
    r = E.score_field(gold(), rows, "avg")
    assert r["status"] == "ambiguous" and not r["lower"] and r["upper"]
    assert r["primary"]


def test_primary_falls_back_to_first_row_without_looking_at_gold():
    rows = [row(condition="25 °C", mean_lifespan_change_percent="20"), row(condition="20 °C")]
    assert not E.score_field(gold(), rows, "avg")["primary"]


def test_indistinct_gold_takes_the_upper_bound():
    rows = [row(condition="25 °C", mean_lifespan_change_percent="20"), row(condition="20 °C")]
    r = E.score_field(gold(), rows, "avg", indistinct=True)
    assert r["primary"] and not r["primary_first"]


def test_soft_strain_key_keeps_entry_when_no_strain_matches():
    r = E.score_field(gold(strain="N2"), [row(strain="wild type")], "avg")
    assert r["status"] == "correct"
