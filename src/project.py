import re
import logging
from typing import List, Dict, Any, Optional
from src.normalize import normalize_phone, normalize_skill

logger = logging.getLogger(__name__)

def get_path_value(obj: Any, path: str) -> Any:
    """
    Evaluates a dotted path with array bracket support on a candidate dictionary.
    Examples:
      'full_name' -> candidate['full_name']
      'emails[0]' -> candidate['emails'][0]
      'skills[].name' -> [skill['name'] for skill in candidate['skills']]
      'location.country' -> candidate['location']['country']
    """
    if not path:
        return obj
        
    parts = path.split('.')
    curr = obj
    
    for part in parts:
        # Check for bracket notation, e.g., "emails[0]" or "skills[]"
        match_array = re.match(r'^(\w+)\[(.*)\]$', part)
        if match_array:
            array_key = match_array.group(1)
            index_str = match_array.group(2)
            
            if not isinstance(curr, dict) or array_key not in curr:
                return None
            curr = curr[array_key]
            
            if not isinstance(curr, list):
                return None
                
            if index_str == "":
                # E.g. "skills[]" -> keep as list for mapping subsequent parts
                pass
            else:
                try:
                    idx = int(index_str)
                    if 0 <= idx < len(curr):
                        curr = curr[idx]
                    else:
                        return None
                except ValueError:
                    return None
        else:
            # Simple dict lookup or mapping over list
            if isinstance(curr, list):
                # Map field over each element in the list
                curr = [item.get(part) if isinstance(item, dict) else None for item in curr]
            else:
                if isinstance(curr, dict) and part in curr:
                    curr = curr[part]
                else:
                    return None
                    
    return curr

def project_candidate(candidate: Dict[str, Any], config: Dict[str, Any]) -> Dict[str, Any]:
    """
    Projects a single canonical candidate profile according to the provided projection config.
    """
    projected = {}
    
    fields = config.get("fields", [])
    on_missing = config.get("on_missing", "null")  # "null" | "omit" | "error"
    
    # Process each requested field
    for field_cfg in fields:
        dest_path = field_cfg.get("path")
        from_path = field_cfg.get("from") or dest_path
        required = field_cfg.get("required", False)
        
        # Get raw value from path
        val = get_path_value(candidate, from_path)
        
        # Check if missing
        if val is None or val == "":
            if required:
                raise ValueError(f"Required field '{dest_path}' is missing for candidate {candidate.get('candidate_id')}")
            
            if on_missing == "error":
                raise ValueError(f"Field '{dest_path}' is missing and on_missing is set to error.")
            elif on_missing == "omit":
                continue
            else:  # "null"
                projected[dest_path] = None
                continue
                
        # Apply projection-level normalization if requested
        norm_type = field_cfg.get("normalize")
        if norm_type:
            if norm_type == "E164":
                if isinstance(val, list):
                    val = [normalize_phone(str(v)) for v in val if v]
                else:
                    val = normalize_phone(str(val))
            elif norm_type == "canonical":
                if isinstance(val, list):
                    val = [normalize_skill(str(v)) for v in val if v]
                else:
                    val = normalize_skill(str(val))
                    
        projected[dest_path] = val
        
    # Handle metadata toggles
    if config.get("include_confidence", True):
        if "overall_confidence" in candidate:
            projected["overall_confidence"] = candidate["overall_confidence"]
        if "_field_confidences" in candidate:
            projected["_field_confidences"] = candidate["_field_confidences"]
            
    if config.get("include_provenance", False):
        if "provenance" in candidate:
            # Filter provenance to match only fields included in the projection
            included_keys = set(projected.keys())
            filtered_prov = []
            for p in candidate["provenance"]:
                prov_field = p["field"].split('[')[0].split('.')[0]
                if prov_field in included_keys:
                    filtered_prov.append(p)
            projected["provenance"] = filtered_prov
            
    return projected

def project_all_candidates(candidates: List[Dict[str, Any]], config: Optional[Dict[str, Any]]) -> List[Dict[str, Any]]:
    """
    Projects all candidates. If config is None, returns candidates in their canonical form (omitting internal fields).
    """
    if not config:
        # Return canonical schema, clean up internal keys starting with "_"
        canonical_candidates = []
        for cand in candidates:
            cleaned = {k: v for k, v in cand.items() if not k.startswith("_")}
            canonical_candidates.append(cleaned)
        return canonical_candidates
        
    return [project_candidate(cand, config) for cand in candidates]
