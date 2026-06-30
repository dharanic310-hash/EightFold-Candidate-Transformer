import logging
from typing import List, Dict, Any

logger = logging.getLogger(__name__)

def validate_canonical_candidate(candidate: Dict[str, Any]) -> bool:
    """
    Validates a candidate dictionary against the canonical schema.
    Raises ValueError if validation fails.
    """
    # 1. Check top-level keys and types
    required_keys = {
        "candidate_id": str,
        "full_name": str,
        "emails": list,
        "phones": list,
        "location": dict,
        "links": dict,
        "skills": list,
        "experience": list,
        "education": list,
        "provenance": list,
        "overall_confidence": (int, float)
    }
    
    for key, expected_type in required_keys.items():
        if key not in candidate:
            raise ValueError(f"Missing required canonical field: '{key}'")
        val = candidate[key]
        if val is None:
            raise ValueError(f"Required canonical field '{key}' cannot be None")
        if not isinstance(val, expected_type):
            raise ValueError(f"Canonical field '{key}' must be of type {expected_type}, got {type(val)}")
            
    # Headline and years_experience can be None
    if "headline" in candidate and candidate["headline"] is not None:
        if not isinstance(candidate["headline"], str):
            raise ValueError(f"headline must be a string or None, got {type(candidate['headline'])}")
            
    if "years_experience" in candidate and candidate["years_experience"] is not None:
        if not isinstance(candidate["years_experience"], (int, float)):
            raise ValueError(f"years_experience must be a number or None, got {type(candidate['years_experience'])}")
            
    # 2. Validate location subfields
    loc = candidate["location"]
    for k in ["city", "region", "country"]:
        if k not in loc:
            raise ValueError(f"location dict missing subkey: '{k}'")
        if loc[k] is not None and not isinstance(loc[k], str):
            raise ValueError(f"location.{k} must be a string or None, got {type(loc[k])}")
            
    # 3. Validate links subfields
    links = candidate["links"]
    for k in ["linkedin", "github", "portfolio"]:
        if k not in links:
            raise ValueError(f"links dict missing subkey: '{k}'")
        if links[k] is not None and not isinstance(links[k], str):
            raise ValueError(f"links.{k} must be a string or None, got {type(links[k])}")
    if "other" not in links or not isinstance(links["other"], list):
        raise ValueError("links.other must be a list of strings")
        
    # 4. Validate skills array
    for idx, skill in enumerate(candidate["skills"]):
        if not isinstance(skill, dict):
            raise ValueError(f"skills[{idx}] must be a dictionary")
        if "name" not in skill or not isinstance(skill["name"], str):
            raise ValueError(f"skills[{idx}] missing or invalid 'name'")
        # Note: confidence is added in confidence stage, so it might not be here during intermediate steps.
        # But we assume validation is done on the final canonical candidate.
        if "confidence" not in skill or not isinstance(skill["confidence"], (int, float)):
            raise ValueError(f"skills[{idx}] missing or invalid 'confidence'")
        if "sources" not in skill or not isinstance(skill["sources"], list):
            raise ValueError(f"skills[{idx}] missing or invalid 'sources'")
            
    # 5. Validate experience array
    for idx, exp in enumerate(candidate["experience"]):
        if not isinstance(exp, dict):
            raise ValueError(f"experience[{idx}] must be a dictionary")
        # company and title can be None if empty but let's check types
        for k in ["company", "title"]:
            if k in exp and exp[k] is not None and not isinstance(exp[k], str):
                raise ValueError(f"experience[{idx}].{k} must be a string or None")
        for k in ["start", "end", "summary"]:
            if k in exp and exp[k] is not None and not isinstance(exp[k], str):
                raise ValueError(f"experience[{idx}].{k} must be a string or None")
                
    # 6. Validate education array
    for idx, edu in enumerate(candidate["education"]):
        if not isinstance(edu, dict):
            raise ValueError(f"education[{idx}] must be a dictionary")
        if "institution" not in edu or not isinstance(edu["institution"], str):
            raise ValueError(f"education[{idx}] missing or invalid 'institution'")
        for k in ["degree", "field"]:
            if k in edu and edu[k] is not None and not isinstance(edu[k], str):
                raise ValueError(f"education[{idx}].{k} must be a string or None")
        if "end_year" in edu and edu["end_year"] is not None and not isinstance(edu["end_year"], int):
            raise ValueError(f"education[{idx}].end_year must be an integer or None")
            
    # 7. Validate provenance
    for idx, prov in enumerate(candidate["provenance"]):
        if not isinstance(prov, dict):
            raise ValueError(f"provenance[{idx}] must be a dictionary")
        for k in ["field", "source", "method"]:
            if k not in prov or not isinstance(prov[k], str):
                raise ValueError(f"provenance[{idx}] missing or invalid '{k}'")
                
    return True

def validate_config(config: Dict[str, Any]) -> bool:
    """
    Validates the runtime projection configuration.
    Raises ValueError if configuration is malformed.
    """
    if not isinstance(config, dict):
        raise ValueError("Configuration must be a dictionary")
        
    if "fields" in config:
        if not isinstance(config["fields"], list):
            raise ValueError("config.fields must be a list of field descriptors")
        for idx, field in enumerate(config["fields"]):
            if not isinstance(field, dict):
                raise ValueError(f"config.fields[{idx}] must be a dictionary")
            if "path" not in field:
                raise ValueError(f"config.fields[{idx}] missing required 'path' key")
                
    if "on_missing" in config:
        if config["on_missing"] not in ("null", "omit", "error"):
            raise ValueError("config.on_missing must be one of: 'null', 'omit', 'error'")
            
    return True

def validate_projected_candidate(candidate: Dict[str, Any], config: Dict[str, Any]) -> bool:
    """
    Validates a projected candidate record against the projection config schema constraints.
    Raises ValueError if validation fails.
    """
    fields = config.get("fields", [])
    
    for field_cfg in fields:
        path = field_cfg["path"]
        req = field_cfg.get("required", False)
        expected_type = field_cfg.get("type")
        
        if path not in candidate:
            if req:
                raise ValueError(f"Projected candidate is missing required field '{path}'")
            continue
            
        val = candidate[path]
        if val is None:
            if req:
                raise ValueError(f"Projected candidate has null for required field '{path}'")
            continue
            
        if expected_type == "string":
            if not isinstance(val, str):
                raise ValueError(f"Projected field '{path}' expects string type, got {type(val)}")
        elif expected_type == "string[]":
            if not isinstance(val, list):
                raise ValueError(f"Projected field '{path}' expects list type, got {type(val)}")
            for idx, item in enumerate(val):
                if not isinstance(item, str):
                    raise ValueError(f"Projected field '{path}[{idx}]' must be a string, got {type(item)}")
        elif expected_type == "number":
            if not isinstance(val, (int, float)):
                raise ValueError(f"Projected field '{path}' expects number type, got {type(val)}")
                
    return True
