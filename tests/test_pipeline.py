import os
import json
import pytest
from src.normalize import normalize_phone, normalize_date
from src.merge import merge_all_candidates
from src.confidence import score_all_candidates
from src.project import project_all_candidates
from src.validate import validate_canonical_candidate
from src.cli import run_pipeline

# 1. Unit Tests: Normalizers
def test_normalize_phone():
    assert normalize_phone("+1-555-0192") == "+15550192"
    assert normalize_phone("(555) 0143") == "+15550143"
    assert normalize_phone("555-0143") == "+15550143"
    assert normalize_phone("+44 20 7946 0192") == "+442079460192"
    assert normalize_phone("") == ""

def test_normalize_date():
    assert normalize_date("2024-01-15") == "2024-01"
    assert normalize_date("June 2021") == "2021-06"
    assert normalize_date("2023") == "2023-01"
    assert normalize_date("Present") is None
    assert normalize_date("06/2021") == "2021-06"
    assert normalize_date(None) is None

# 2. Unit Tests: Merge / Conflict Resolution
def test_conflict_resolution():
    # Two profiles for the same person from different sources with disagreeing names
    raw_csv = [
        {"field": "name", "value": "Alice Smith", "source": "recruiter.csv", "method": "csv_row_column_read"},
        {"field": "email", "value": "alice@example.com", "source": "recruiter.csv", "method": "csv_row_column_read"},
        {"field": "company", "value": "Google", "source": "recruiter.csv", "method": "csv_row_column_read"},
        {"field": "title", "value": "SWE II", "source": "recruiter.csv", "method": "csv_row_column_read"},
    ]
    raw_notes = [
        {"field": "name", "value": "Alice S.", "source": "notes.txt", "method": "notes_regex_name"},
        {"field": "email", "value": "alice@example.com", "source": "notes.txt", "method": "notes_regex_emails"},
        {"field": "company", "value": "Netflix", "source": "notes.txt", "method": "notes_regex_job"},
        {"field": "title", "value": "Senior Engineer", "source": "notes.txt", "method": "notes_regex_job"},
    ]
    
    # Merge candidates (csv has priority 5, notes has priority 0)
    merged = merge_all_candidates([raw_csv, raw_notes])
    assert len(merged) == 1
    candidate = merged[0]
    
    # The factual name field resolves to the higher priority source ("Alice Smith")
    assert candidate["full_name"] == "Alice Smith"

# 3. Edge Case: Missing or corrupted source file does not crash
def test_missing_file_robustness(tmp_path):
    # Non-existent file path
    non_existent = str(tmp_path / "missing_file.csv")
    
    # Valid input file path
    valid_csv = str(tmp_path / "valid.csv")
    with open(valid_csv, "w", encoding="utf-8") as f:
        f.write("name,email,phone,current_company,title\nAlice Smith,alice.smith@example.com,+1-555-0192,Google,SWE\n")
        
    out_json = str(tmp_path / "output.json")
    
    # The pipeline should complete successfully (exit code 0) using only the valid files
    # while logging a warning and continuing for the missing file.
    exit_code = run_pipeline([valid_csv, non_existent], out_path=out_json)
    assert exit_code == 0
    assert os.path.exists(out_json)
    
    with open(out_json, "r", encoding="utf-8") as f:
        data = json.load(f)
    assert len(data) == 1
    assert data[0]["full_name"] == "Alice Smith"

# 4. End-to-End Pipeline Execution
def test_end_to_end():
    sample_dir = "sample_data"
    inputs = [
        os.path.join(sample_dir, "recruiter.csv"),
        os.path.join(sample_dir, "ats.json"),
        os.path.join(sample_dir, "linkedin.json"),
        os.path.join(sample_dir, "github.txt"),
        os.path.join(sample_dir, "resume.txt"),
        os.path.join(sample_dir, "notes.txt")
    ]
    
    import tempfile
    with tempfile.NamedTemporaryFile(suffix=".json", delete=False) as tf:
        out_canonical = tf.name
    with tempfile.NamedTemporaryFile(suffix=".json", delete=False) as tf_proj:
        out_projected = tf_proj.name
        
    try:
        # Test 4.1: Run pipeline producing Canonical Schema
        exit_code = run_pipeline(inputs, out_path=out_canonical)
        assert exit_code == 0
        
        with open(out_canonical, 'r', encoding='utf-8') as f:
            data = json.load(f)
            
        assert isinstance(data, list)
        assert len(data) == 3  # Alice Smith, Bob Jones, Charlie Brown
        
        names = [cand["full_name"] for cand in data]
        assert "Alice Smith" in names
        assert "Bob Jones" in names
        assert "Charlie Brown" in names
        
        # Verify each against the canonical validator
        for cand in data:
            validate_canonical_candidate(cand)
            
        # Test 4.2: Run pipeline with Custom Projection Config
        exit_code_proj = run_pipeline(inputs, config_path="sample_config.json", out_path=out_projected)
        assert exit_code_proj == 0
        
        with open(out_projected, 'r', encoding='utf-8') as f:
            proj_data = json.load(f)
            
        assert isinstance(proj_data, list)
        assert len(proj_data) == 3
        
        for cand in proj_data:
            # Config specifies fields: full_name, primary_email, phone, skills, overall_confidence
            allowed_keys = {"full_name", "primary_email", "phone", "skills", "overall_confidence", "_field_confidences"}
            assert set(cand.keys()).issubset(allowed_keys)
            
    finally:
        if os.path.exists(out_canonical):
            os.remove(out_canonical)
        if os.path.exists(out_projected):
            os.remove(out_projected)
