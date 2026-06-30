import re
import logging
from typing import List, Dict, Any, Tuple, Set
from src.detect import detect_source_type

logger = logging.getLogger(__name__)

# Define source priority order: higher score = higher priority
SOURCE_PRIORITY = {
    'recruiter_csv': 5,
    'ats_json': 4,
    'linkedin_json': 3,
    'github_url': 2,
    'resume': 1,
    'recruiter_notes': 0
}

def strings_similar(s1: str, s2: str) -> bool:
    """Helper to check if two strings (e.g. company names) are similar."""
    if not s1 or not s2:
        return False
    clean1 = re.sub(r'\W', '', s1.lower())
    clean2 = re.sub(r'\W', '', s2.lower())
    if not clean1 or not clean2:
        return False
    return clean1 in clean2 or clean2 in clean1

def dates_overlap(s1: str, e1: str, s2: str, e2: str) -> bool:
    """Checks if two employment date intervals overlap."""
    if not s1 or not s2:
        return True  # Fallback if dates are partially missing
    end1 = e1 if e1 else "9999-12"
    end2 = e2 if e2 else "9999-12"
    return s1 <= end2 and s2 <= end1

def get_recency_date(extraction: List[Dict[str, Any]]) -> str:
    """
    Computes the recency date of an extraction based on its experience records.
    Returns '9999-12' if candidate is currently employed (end date is None).
    """
    max_date = ""
    for r in extraction:
        if r["field"] == "experience" and isinstance(r["value"], list):
            for exp in r["value"]:
                if exp.get("end") is None:
                    return "9999-12"
                start = exp.get("start") or ""
                end = exp.get("end") or ""
                if end > max_date:
                    max_date = end
                if start > max_date:
                    max_date = start
    return max_date if max_date else "0000-00"

def get_record_score(record: Dict[str, Any], recency_map: Dict[str, str]) -> Tuple[int, str]:
    """Scores a record based on source priority and recency to determine the merge winner."""
    source = record["source"]
    source_type = detect_source_type(source)
    priority = SOURCE_PRIORITY.get(source_type, -1)
    recency = recency_map.get(source, "0000-00")
    return (priority, recency)

def group_candidates(extractions: List[List[Dict[str, Any]]]) -> List[List[List[Dict[str, Any]]]]:
    """
    Groups candidate extractions into duplicate components using email and name+phone.
    Uses indexed lookups and connected component traversal to avoid O(n^2) comparisons.
    """
    N = len(extractions)
    email_to_ids = {}
    name_phone_to_ids = {}
    
    for idx, cand in enumerate(extractions):
        emails = []
        phones = []
        name = ""
        
        for record in cand:
            field = record["field"]
            val = record["value"]
            if field == "email":
                emails.append(val)
            elif field == "emails" and isinstance(val, list):
                emails.extend(val)
            elif field == "phone":
                phones.append(val)
            elif field == "phones" and isinstance(val, list):
                phones.extend(val)
            elif field == "name":
                name = val
                
        for email in emails:
            email_to_ids.setdefault(email, []).append(idx)
            
        if name:
            for phone in phones:
                name_phone_key = (name.lower(), phone)
                name_phone_to_ids.setdefault(name_phone_key, []).append(idx)
                
    adj = {i: set() for i in range(N)}
    
    # Add graph edges for matching emails
    for email, ids in email_to_ids.items():
        for k in range(len(ids) - 1):
            adj[ids[k]].add(ids[k+1])
            adj[ids[k+1]].add(ids[k])
            
    # Add graph edges for matching name + phone combinations
    for key, ids in name_phone_to_ids.items():
        for k in range(len(ids) - 1):
            adj[ids[k]].add(ids[k+1])
            adj[ids[k+1]].add(ids[k])
            
    # Find components (DFS)
    visited = [False] * N
    components = []
    
    for i in range(N):
        if not visited[i]:
            comp = []
            stack = [i]
            visited[i] = True
            while stack:
                node = stack.pop()
                comp.append(node)
                for neighbor in adj[node]:
                    if not visited[neighbor]:
                        visited[neighbor] = True
                        stack.append(neighbor)
            components.append(comp)
            
    return [[extractions[idx] for idx in comp] for comp in components]

def merge_candidate_group(group: List[List[Dict[str, Any]]], group_id: str) -> Dict[str, Any]:
    """
    Merges a list of candidate extractions belonging to the same candidate.
    Resolves field conflicts using source priority and recency metrics.
    """
    # 1. Map each source to its computed recency date
    recency_map = {}
    for extraction in group:
        for record in extraction:
            source = record["source"]
            if source not in recency_map:
                recency_map[source] = get_recency_date(extraction)
                
    # 2. Gather all field records
    all_records = []
    for extraction in group:
        all_records.extend(extraction)
        
    # Helper to pick the best record for a field name
    def resolve_field(field_name: str) -> Tuple[Any, Dict[str, Any]]:
        records = [r for r in all_records if r["field"] == field_name]
        if not records:
            return None, None
        # Sort by (priority, recency) descending
        records.sort(key=lambda r: get_record_score(r, recency_map), reverse=True)
        winner = records[0]
        return winner["value"], winner
        
    # Resolve single-value factual fields
    full_name, name_record = resolve_field("name")
    headline, headline_record = resolve_field("headline")
    # Resume bio can act as a headline fallback if no linkedin headline is present
    if not headline:
        bio, bio_record = resolve_field("bio")
        if bio:
            headline = bio
            headline_record = bio_record
            
    years_experience, yoe_record = resolve_field("years_experience")
    if years_experience is not None:
        try:
            years_experience = float(years_experience)
        except (ValueError, TypeError):
            years_experience = None

    # Resolve location parts
    city, city_record = resolve_field("city")
    region, region_record = resolve_field("region")
    country, country_record = resolve_field("country")
    
    # Resolve links
    linkedin, li_record = resolve_field("linkedin_url")
    github, gh_record = resolve_field("github_url")
    portfolio, pf_record = resolve_field("portfolio_url")
    
    # Collect and deduplicate emails
    emails_set = set()
    emails_provenance = []
    for r in all_records:
        if r["field"] in ("email", "emails"):
            val = r["value"]
            emails = val if isinstance(val, list) else [val]
            for email in emails:
                if email and email not in emails_set:
                    emails_set.add(email)
                    emails_provenance.append({
                        "field": f"emails[{len(emails_set)-1}]",
                        "source": r["source"],
                        "method": r["method"]
                    })
                    
    # Collect and deduplicate phones
    phones_set = set()
    phones_provenance = []
    for r in all_records:
        if r["field"] in ("phone", "phones"):
            val = r["value"]
            phones = val if isinstance(val, list) else [val]
            for phone in phones:
                if phone and phone not in phones_set:
                    phones_set.add(phone)
                    phones_provenance.append({
                        "field": f"phones[{len(phones_set)-1}]",
                        "source": r["source"],
                        "method": r["method"]
                    })

    # Collect other links
    other_links_set = set()
    other_links_provenance = []
    for r in all_records:
        if r["field"] == "links" and isinstance(r["value"], dict):
            others = r["value"].get("other", [])
            for link in others:
                if link and link not in other_links_set:
                    other_links_set.add(link)
                    other_links_provenance.append({
                        "field": f"links.other[{len(other_links_set)-1}]",
                        "source": r["source"],
                        "method": r["method"]
                    })
                    
    # Merge and deduplicate skills
    skills_map = {}  # skill_name -> list of sources
    skills_provenance = []
    for r in all_records:
        if r["field"] in ("skills", "languages"):
            val = r["value"]
            skills = val if isinstance(val, list) else [val]
            for skill in skills:
                if skill:
                    skills_map.setdefault(skill, []).append(r["source"])
                    
    skills_list = []
    for skill_name, sources in skills_map.items():
        unique_sources = list(set(sources))
        skills_list.append({
            "name": skill_name,
            "sources": unique_sources
        })
        skills_provenance.append({
            "field": f"skills[{skill_name}]",
            "source": unique_sources[0], # primary source
            "method": "list_aggregation"
        })

    # Merge and deduplicate experience entries
    merged_exp = []
    exp_provenance = []
    for r in all_records:
        if r["field"] == "experience" and isinstance(r["value"], list):
            for raw_item in r["value"]:
                # Check overlap with existing merged experiences
                found_match = False
                for existing in merged_exp:
                    if strings_similar(raw_item.get("company"), existing.get("company")) and \
                       dates_overlap(raw_item.get("start"), raw_item.get("end"), existing.get("start"), existing.get("end")):
                        found_match = True
                        # Merge them - higher priority source wins
                        score_new = get_record_score(r, recency_map)
                        # We need to trace where the existing came from
                        score_existing = existing.get("_score", (-1, "0000-00"))
                        if score_new > score_existing:
                            existing.update({
                                "company": raw_item.get("company") or existing.get("company"),
                                "title": raw_item.get("title") or existing.get("title"),
                                "start": raw_item.get("start") or existing.get("start"),
                                "end": raw_item.get("end") or existing.get("end"),
                                "summary": raw_item.get("summary") or existing.get("summary"),
                                "_score": score_new,
                                "_source": r["source"],
                                "_method": r["method"]
                            })
                        break
                if not found_match:
                    merged_exp.append({
                        "company": raw_item.get("company"),
                        "title": raw_item.get("title"),
                        "start": raw_item.get("start"),
                        "end": raw_item.get("end"),
                        "summary": raw_item.get("summary"),
                        "_score": get_record_score(r, recency_map),
                        "_source": r["source"],
                        "_method": r["method"]
                    })
                    
    # Clean temp score fields and generate experience provenance
    experience_list = []
    for idx, exp in enumerate(merged_exp):
        experience_list.append({
            "company": exp["company"],
            "title": exp["title"],
            "start": exp["start"],
            "end": exp["end"],
            "summary": exp["summary"]
        })
        exp_provenance.append({
            "field": f"experience[{idx}]",
            "source": exp["_source"],
            "method": exp["_method"]
        })
    experience_list.sort(key=lambda e: e.get("start") or "", reverse=True)

    # Merge and deduplicate education entries
    merged_edu = []
    edu_provenance = []
    for r in all_records:
        if r["field"] == "education" and isinstance(r["value"], list):
            for raw_item in r["value"]:
                found_match = False
                for existing in merged_edu:
                    if strings_similar(raw_item.get("institution"), existing.get("institution")) and \
                       (raw_item.get("end_year") == existing.get("end_year") or raw_item.get("end_year") is None or existing.get("end_year") is None):
                        found_match = True
                        score_new = get_record_score(r, recency_map)
                        score_existing = existing.get("_score", (-1, "0000-00"))
                        if score_new > score_existing:
                            existing.update({
                                "institution": raw_item.get("institution") or existing.get("institution"),
                                "degree": raw_item.get("degree") or existing.get("degree"),
                                "field": raw_item.get("field") or existing.get("field"),
                                "end_year": raw_item.get("end_year") or existing.get("end_year"),
                                "_score": score_new,
                                "_source": r["source"],
                                "_method": r["method"]
                            })
                        break
                if not found_match:
                    merged_edu.append({
                        "institution": raw_item.get("institution"),
                        "degree": raw_item.get("degree"),
                        "field": raw_item.get("field"),
                        "end_year": raw_item.get("end_year"),
                        "_score": get_record_score(r, recency_map),
                        "_source": r["source"],
                        "_method": r["method"]
                    })
                    
    education_list = []
    for idx, edu in enumerate(merged_edu):
        education_list.append({
            "institution": edu["institution"],
            "degree": edu["degree"],
            "field": edu["field"],
            "end_year": edu["end_year"]
        })
        edu_provenance.append({
            "field": f"education[{idx}]",
            "source": edu["_source"],
            "method": edu["_method"]
        })
    education_list.sort(key=lambda e: e.get("end_year") or 0, reverse=True)

    # 3. Assemble final provenance metadata
    provenance = []
    
    if name_record:
        provenance.append({"field": "full_name", "source": name_record["source"], "method": name_record["method"]})
    if headline_record:
        provenance.append({"field": "headline", "source": headline_record["source"], "method": headline_record["method"]})
    if yoe_record:
        provenance.append({"field": "years_experience", "source": yoe_record["source"], "method": yoe_record["method"]})
        
    # Location provenance
    if city_record:
        provenance.append({"field": "location.city", "source": city_record["source"], "method": city_record["method"]})
    if region_record:
        provenance.append({"field": "location.region", "source": region_record["source"], "method": region_record["method"]})
    if country_record:
        provenance.append({"field": "location.country", "source": country_record["source"], "method": country_record["method"]})
        
    # Links provenance
    if li_record:
        provenance.append({"field": "links.linkedin", "source": li_record["source"], "method": li_record["method"]})
    if gh_record:
        provenance.append({"field": "links.github", "source": gh_record["source"], "method": gh_record["method"]})
    if pf_record:
        provenance.append({"field": "links.portfolio", "source": pf_record["source"], "method": pf_record["method"]})
        
    # List fields provenance
    provenance.extend(emails_provenance)
    provenance.extend(phones_provenance)
    provenance.extend(other_links_provenance)
    provenance.extend(skills_provenance)
    provenance.extend(exp_provenance)
    provenance.extend(edu_provenance)

    # Build final locations and links dicts matching schema
    location = {
        "city": city,
        "region": region,
        "country": country
    }
    
    links = {
        "linkedin": linkedin,
        "github": github,
        "portfolio": portfolio,
        "other": list(other_links_set)
    }

    # If no top-level location fields are populated, return default shape
    if all(v is None for v in location.values()):
        location = {"city": None, "region": None, "country": None}

    # Make sure we carry a field list representation for confidence calculations
    # E.g. what fields are populated and their sources
    return {
        "candidate_id": group_id,
        "full_name": full_name,
        "emails": list(emails_set),
        "phones": list(phones_set),
        "location": location,
        "links": links,
        "headline": headline,
        "years_experience": years_experience,
        "skills": skills_list,
        "experience": experience_list,
        "education": education_list,
        "provenance": provenance,
        # Keep references of the sources that contributed for confidence step
        "_all_records": all_records
    }

def merge_all_candidates(extractions: List[List[Dict[str, Any]]]) -> List[Dict[str, Any]]:
    """
    Groups raw extractions and merges them into canonical candidates.
    """
    groups = group_candidates(extractions)
    merged_candidates = []
    for idx, group in enumerate(groups):
        cand_id = f"cand_{idx+1:03d}"
        merged = merge_candidate_group(group, cand_id)
        merged_candidates.append(merged)
    return merged_candidates
