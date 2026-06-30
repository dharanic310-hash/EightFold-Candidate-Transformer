import logging
from typing import List, Dict, Any, Tuple
from src.detect import detect_source_type

logger = logging.getLogger(__name__)

# Reliability weights by source type
RELIABILITY_WEIGHTS = {
    'recruiter_csv': 1.0,      # structured
    'ats_json': 0.8,           # semi-structured
    'linkedin_json': 0.6,      # unstructured
    'github_url': 0.6,         # unstructured
    'resume': 0.6,             # unstructured
    'recruiter_notes': 0.6     # unstructured
}

# Schema importance weights for calculating overall confidence
SCHEMA_IMPORTANCE = {
    'full_name': 2.0,
    'emails': 2.0,
    'phones': 1.5,
    'skills': 1.5,
    'experience': 1.5,
    'location': 1.0,
    'education': 1.0,
    'years_experience': 1.0,
    'headline': 0.5
}

def get_source_weight(source_name: str) -> float:
    """Returns the reliability weight of a source file based on its detected type."""
    st = detect_source_type(source_name)
    return RELIABILITY_WEIGHTS.get(st, 0.6)

def calculate_field_confidence(records: List[Dict[str, Any]], resolved_value: Any) -> float:
    """
    Computes confidence for a single scalar field.
    Formula: (Agreeing Sources / Total Sources with Field) * Winning Source Reliability
    """
    if not records:
        return 0.0
        
    # Count unique sources that provided any value for this field
    total_sources = len(set(r["source"] for r in records))
    if total_sources == 0:
        return 0.0
        
    # Find records that agree with the resolved value
    agree_sources = set()
    winning_source_weight = 0.6
    
    # We compare string representations or normalized values
    resolved_str = str(resolved_value).strip().lower() if resolved_value is not None else ""
    
    for r in records:
        val_str = str(r["value"]).strip().lower() if r["value"] is not None else ""
        if val_str == resolved_str and resolved_str != "":
            agree_sources.add(r["source"])
            # Update the winning source weight to the highest of the agreeing sources
            weight = get_source_weight(r["source"])
            if weight > winning_source_weight:
                winning_source_weight = weight
                
    corroborating = len(agree_sources)
    if corroborating == 0:
        # If no sources agree on a non-empty value (e.g. all empty), return 0
        return 0.0
        
    return (corroborating / total_sources) * winning_source_weight

def score_candidate_confidence(candidate: Dict[str, Any]) -> Dict[str, Any]:
    """
    Computes field-level confidences and overall_confidence for a merged candidate.
    Mutates candidate in-place to populate skills confidence and returns the updated dict.
    """
    all_records = candidate.get("_all_records", [])
    field_confidences = {}
    
    # --- 1. full_name ---
    name_records = [r for r in all_records if r["field"] == "name"]
    if name_records:
        field_confidences["full_name"] = calculate_field_confidence(name_records, candidate["full_name"])
        
    # --- 2. headline ---
    hl_records = [r for r in all_records if r["field"] in ("headline", "bio")]
    if hl_records:
        field_confidences["headline"] = calculate_field_confidence(hl_records, candidate["headline"])
        
    # --- 3. years_experience ---
    yoe_records = [r for r in all_records if r["field"] == "years_experience"]
    if yoe_records:
        field_confidences["years_experience"] = calculate_field_confidence(yoe_records, candidate["years_experience"])
        
    # --- 4. location ---
    # Score city, region, country individually and average them
    city_records = [r for r in all_records if r["field"] == "city"]
    region_records = [r for r in all_records if r["field"] == "region"]
    country_records = [r for r in all_records if r["field"] == "country"]
    
    loc_scores = []
    if city_records:
        loc_scores.append(calculate_field_confidence(city_records, candidate["location"]["city"]))
    if region_records:
        loc_scores.append(calculate_field_confidence(region_records, candidate["location"]["region"]))
    if country_records:
        loc_scores.append(calculate_field_confidence(country_records, candidate["location"]["country"]))
        
    if loc_scores:
        field_confidences["location"] = sum(loc_scores) / len(loc_scores)
        
    # --- 5. emails ---
    email_records = [r for r in all_records if r["field"] in ("email", "emails")]
    if email_records:
        total_email_sources = len(set(r["source"] for r in email_records))
        email_scores = []
        for email in candidate["emails"]:
            # Find sources that provided this specific email
            agreeing = set()
            max_w = 0.6
            for r in email_records:
                vals = r["value"] if isinstance(r["value"], list) else [r["value"]]
                if email in vals:
                    agreeing.add(r["source"])
                    w = get_source_weight(r["source"])
                    if w > max_w:
                        max_w = w
            if total_email_sources > 0:
                email_scores.append((len(agreeing) / total_email_sources) * max_w)
        if email_scores:
            field_confidences["emails"] = sum(email_scores) / len(email_scores)
        else:
            field_confidences["emails"] = 0.0

    # --- 6. phones ---
    phone_records = [r for r in all_records if r["field"] in ("phone", "phones")]
    if phone_records:
        total_phone_sources = len(set(r["source"] for r in phone_records))
        phone_scores = []
        for phone in candidate["phones"]:
            agreeing = set()
            max_w = 0.6
            for r in phone_records:
                vals = r["value"] if isinstance(r["value"], list) else [r["value"]]
                if phone in vals:
                    agreeing.add(r["source"])
                    w = get_source_weight(r["source"])
                    if w > max_w:
                        max_w = w
            if total_phone_sources > 0:
                phone_scores.append((len(agreeing) / total_phone_sources) * max_w)
        if phone_scores:
            field_confidences["phones"] = sum(phone_scores) / len(phone_scores)
        else:
            field_confidences["phones"] = 0.0

    # --- 7. skills (mutate in-place to calculate each skill's confidence) ---
    skill_records = [r for r in all_records if r["field"] in ("skills", "languages")]
    if skill_records:
        total_skill_sources = len(set(r["source"] for r in skill_records))
        skill_scores = []
        for skill in candidate["skills"]:
            # Corroborating sources is just the list of sources that have this skill
            corroborating = len(skill["sources"])
            # Winning weight is the max weight of any source listing the skill
            winning_w = max([get_source_weight(src) for src in skill["sources"]]) if skill["sources"] else 0.6
            
            skill_conf = (corroborating / total_skill_sources) * winning_w if total_skill_sources > 0 else 0.0
            skill["confidence"] = round(skill_conf, 2)
            skill_scores.append(skill_conf)
            
        if skill_scores:
            field_confidences["skills"] = sum(skill_scores) / len(skill_scores)
        else:
            field_confidences["skills"] = 0.0

    # --- 8. experience ---
    exp_records = [r for r in all_records if r["field"] == "experience"]
    if exp_records:
        total_exp_sources = len(set(r["source"] for r in exp_records))
        exp_scores = []
        
        # Calculate corroboration ratio for each experience item in candidate["experience"]
        for exp in candidate["experience"]:
            # Find how many sources in all_records match this experience
            matching_sources = set()
            max_w = 0.6
            for r in exp_records:
                if isinstance(r["value"], list):
                    for item in r["value"]:
                        # If same company and overlaps
                        from src.merge import strings_similar, dates_overlap
                        if strings_similar(item.get("company"), exp["company"]) and \
                           dates_overlap(item.get("start"), item.get("end"), exp["start"], exp["end"]):
                            matching_sources.add(r["source"])
                            w = get_source_weight(r["source"])
                            if w > max_w:
                                max_w = w
            if total_exp_sources > 0:
                exp_scores.append((len(matching_sources) / total_exp_sources) * max_w)
                
        if exp_scores:
            field_confidences["experience"] = sum(exp_scores) / len(exp_scores)
        else:
            field_confidences["experience"] = 0.0

    # --- 9. education ---
    edu_records = [r for r in all_records if r["field"] == "education"]
    if edu_records:
        total_edu_sources = len(set(r["source"] for r in edu_records))
        edu_scores = []
        
        for edu in candidate["education"]:
            matching_sources = set()
            max_w = 0.6
            for r in edu_records:
                if isinstance(r["value"], list):
                    for item in r["value"]:
                        from src.merge import strings_similar
                        if strings_similar(item.get("institution"), edu["institution"]) and \
                           (item.get("end_year") == edu["end_year"] or item.get("end_year") is None or edu["end_year"] is None):
                            matching_sources.add(r["source"])
                            w = get_source_weight(r["source"])
                            if w > max_w:
                                max_w = w
            if total_edu_sources > 0:
                edu_scores.append((len(matching_sources) / total_edu_sources) * max_w)
                
        if edu_scores:
            field_confidences["education"] = sum(edu_scores) / len(edu_scores)
        else:
            field_confidences["education"] = 0.0

    # --- 10. Overall Confidence (Weighted Average of Populated Fields) ---
    weighted_sum = 0.0
    weight_total = 0.0
    
    for field, importance_w in SCHEMA_IMPORTANCE.items():
        if field in field_confidences:
            weighted_sum += field_confidences[field] * importance_w
            weight_total += importance_w
            
    overall_conf = (weighted_sum / weight_total) if weight_total > 0 else 0.0
    candidate["overall_confidence"] = round(overall_conf, 2)
    
    # Store field-level confidences temporarily for reference/debugging
    candidate["_field_confidences"] = {k: round(v, 2) for k, v in field_confidences.items()}
    
    return candidate

def score_all_candidates(candidates: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    """Calculates confidence scores for all candidates in the list."""
    return [score_candidate_confidence(cand) for cand in candidates]
