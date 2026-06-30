import re
import logging
from typing import List, Dict, Any

logger = logging.getLogger(__name__)

# Country lookup table for common inputs to ISO 3166-1 alpha-2
COUNTRY_MAP = {
    'united states': 'US',
    'united states of america': 'US',
    'usa': 'US',
    'us': 'US',
    'united kingdom': 'GB',
    'uk': 'GB',
    'gb': 'GB',
    'great britain': 'GB',
    'india': 'IN',
    'in': 'IN',
    'canada': 'CA',
    'ca': 'CA',
    'germany': 'DE',
    'de': 'DE',
    'france': 'FR',
    'fr': 'FR',
    'australia': 'AU',
    'au': 'AU',
}

# Skill canonicalization map
SKILL_MAP = {
    'python': 'Python',
    'python3': 'Python',
    'python 3': 'Python',
    'py': 'Python',
    'javascript': 'JavaScript',
    'js': 'JavaScript',
    'javascript/es6': 'JavaScript',
    'es6': 'JavaScript',
    'typescript': 'TypeScript',
    'ts': 'TypeScript',
    'java': 'Java',
    'spring boot': 'Spring Boot',
    'spring': 'Spring Boot',
    'c++': 'C++',
    'cpp': 'C++',
    'c': 'C',
    'react': 'React',
    'reactjs': 'React',
    'react.js': 'React',
    'aws': 'AWS',
    'amazon web services': 'AWS',
    'sql': 'SQL',
    'mysql': 'SQL',
    'postgresql': 'SQL',
    'postgres': 'SQL',
    'distributed systems': 'Distributed Systems',
    'cloud computing': 'Cloud Computing',
    'product management': 'Product Management',
    'agile': 'Agile',
}

# Months lookup for date normalization
MONTH_MAP = {
    'jan': '01', 'january': '01',
    'feb': '02', 'february': '02',
    'mar': '03', 'march': '03',
    'apr': '04', 'april': '04',
    'may': '05',
    'jun': '06', 'june': '06',
    'jul': '07', 'july': '07',
    'aug': '08', 'august': '08',
    'sep': '09', 'september': '09',
    'oct': '10', 'october': '10',
    'nov': '11', 'november': '11',
    'dec': '12', 'december': '12'
}

def normalize_phone(phone: str) -> str:
    """
    Normalizes a phone number to E.164 format.
    Examples:
      +1-555-0192 -> +15550192
      555-0143 -> +15550143 (assumes US for 7-10 digit number)
      (555) 0143 -> +15550143
    """
    if not phone:
        return ""
    
    # Remove all characters except digits and leading +
    cleaned = re.sub(r'(?<!^)\+|[^\d+]', '', phone.strip())
    if not cleaned:
        return phone
        
    # If 7 to 10 digits, assume North America (+1)
    if 7 <= len(cleaned) <= 10 and not cleaned.startswith('+'):
        return f"+1{cleaned}"
        
    # If 11 digits starting with 1, assume North America and format as +1...
    if len(cleaned) == 11 and cleaned.startswith('1'):
        return f"+{cleaned}"
        
    if cleaned.startswith('+'):
        return cleaned
        
    # Fallback to prepending +
    return f"+{cleaned}"


def normalize_date(date_str: str) -> str:
    """
    Normalizes a date string to YYYY-MM format.
    E.g. 2024-01-15 -> 2024-01, June 2021 -> 2021-06, 2023 -> 2023-01.
    Returns None if date represents present / current.
    """
    if not date_str:
        return None
        
    val = date_str.strip().lower()
    if val in ('present', 'current', 'now', ''):
        return None
        
    # 1. Match YYYY-MM-DD or YYYY-MM
    match_ymd = re.match(r'^(\d{4})-(\d{2})(?:-\d{2})?$', val)
    if match_ymd:
        return f"{match_ymd.group(1)}-{match_ymd.group(2)}"
        
    # 2. Match YYYY
    match_y = re.match(r'^(\d{4})$', val)
    if match_y:
        return f"{match_y.group(1)}-01"
        
    # 3. Match Month Name and Year (e.g. "June 2021" or "Jun 2021")
    match_my1 = re.search(r'([a-zA-Z]+)\s*,?\s*(\d{4})', val)
    if match_my1:
        mon = match_my1.group(1)[:3]
        year = match_my1.group(2)
        mon_num = MONTH_MAP.get(mon, '01')
        return f"{year}-{mon_num}"
        
    # 4. Match MM/YYYY
    match_my2 = re.search(r'(\d{1,2})/(\d{4})', val)
    if match_my2:
        mon = int(match_my2.group(1))
        year = match_my2.group(2)
        return f"{year}-{mon:02d}"
        
    return date_str  # fallback

def normalize_country(country: str) -> str:
    """
    Normalizes country to ISO-3166-1 alpha-2.
    """
    if not country:
        return None
    val = country.strip().lower()
    if val in COUNTRY_MAP:
        return COUNTRY_MAP[val]
    if len(country.strip()) == 2:
        return country.strip().upper()
    return country.strip()

def normalize_skill(skill: str) -> str:
    """
    Normalizes a skill name to canonical name. Strips trailing punctuation.
    """
    if not skill:
        return ""
    val = skill.strip().rstrip('.,;').lower()
    if val in SKILL_MAP:
        return SKILL_MAP[val]
    # Clean the original skill string for display
    cleaned = skill.strip().rstrip('.,;')
    return cleaned.title()


def normalize_candidate_record(raw_fields: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    """
    Accepts a list of raw field dictionaries for a single candidate, normalizes the values,
    and returns the list of fields with their values updated to normalized equivalents.
    """
    normalized_fields = []
    for item in raw_fields:
        field = item["field"]
        value = item["value"]
        
        norm_val = value
        
        if field == "name":
            norm_val = str(value).strip().title()
        elif field == "email":
            norm_val = str(value).strip().lower()
        elif field == "emails":
            if isinstance(value, list):
                norm_val = list(set([str(e).strip().lower() for e in value if e]))
            else:
                norm_val = [str(value).strip().lower()]
        elif field == "phone":
            norm_val = normalize_phone(str(value))
        elif field == "phones":
            if isinstance(value, list):
                norm_val = list(set([normalize_phone(str(p)) for p in value if p]))
            else:
                norm_val = [normalize_phone(str(value))]
        elif field == "country":
            norm_val = normalize_country(str(value))
        elif field == "skills":
            if isinstance(value, list):
                norm_val = list(set([normalize_skill(s) for s in value if s]))
            else:
                norm_val = [normalize_skill(str(value))]
        elif field == "languages":
            # Map languages to skills
            field = "skills"
            if isinstance(value, list):
                norm_val = list(set([normalize_skill(s) for s in value if s]))
            else:
                norm_val = [normalize_skill(str(value))]
        elif field == "experience":
            if isinstance(value, list):
                norm_exp = []
                for exp in value:
                    if not isinstance(exp, dict):
                        continue
                    norm_exp.append({
                        "company": str(exp.get("company", "")).strip() or None,
                        "title": str(exp.get("title", "")).strip() or None,
                        "start": normalize_date(exp.get("start")),
                        "end": normalize_date(exp.get("end")),
                        "summary": str(exp.get("summary", "")).strip() or None
                    })
                norm_val = norm_exp
        elif field == "education":
            if isinstance(value, list):
                norm_edu = []
                for edu in value:
                    if not isinstance(edu, dict):
                        continue
                    # Normalize end_year to int if possible
                    end_yr = edu.get("end_year")
                    if end_yr is not None:
                        try:
                            end_yr = int(end_yr)
                        except (ValueError, TypeError):
                            end_yr = None
                    norm_edu.append({
                        "institution": str(edu.get("institution", "")).strip() or None,
                        "degree": str(edu.get("degree", "")).strip() or None,
                        "field": str(edu.get("field", "")).strip() or None,
                        "end_year": end_yr
                    })
                norm_val = norm_edu
                
        normalized_fields.append({
            "field": field,
            "value": norm_val,
            "source": item["source"],
            "method": item["method"]
        })
    return normalized_fields

def normalize_all_extractions(extractions: List[List[Dict[str, Any]]]) -> List[List[Dict[str, Any]]]:
    """
    Runs normalization on a list of raw candidate extractions.
    """
    return [normalize_candidate_record(cand) for cand in extractions]
