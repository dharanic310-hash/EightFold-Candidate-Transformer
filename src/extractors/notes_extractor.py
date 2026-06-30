import re
import logging
from typing import List, Dict, Any
from src.extractors.base import BaseExtractor

logger = logging.getLogger(__name__)

class RecruiterNotesExtractor(BaseExtractor):
    """
    Extracts candidate records from informal, unstructured recruiter notes (.txt files).
    Uses regex patterns to parse candidate name, email, phone, skills, experience, and location.
    """
    def extract(self) -> List[List[Dict[str, Any]]]:
        candidates = []
        try:
            with open(self.file_path, 'r', encoding='utf-8') as f:
                content = f.read()
                
            if not content or not content.strip():
                return candidates

            candidate_fields = []
            
            # 1. Candidate Name
            name_match = re.search(r'Candidate:\s*(.*)', content, re.IGNORECASE)
            if name_match:
                candidate_fields.append({"field": "name", "value": name_match.group(1).strip(), "source": self.source_name, "method": "notes_regex_name"})
            
            # 2. Emails
            emails = re.findall(r'[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}', content)
            if emails:
                candidate_fields.append({"field": "emails", "value": emails, "source": self.source_name, "method": "notes_regex_emails"})
                
            # 3. Phones
            raw_phones = re.findall(r'\+?\d[\d\s\(\).-]{7,}\d', content)
            valid_phones = []
            for p in raw_phones:
                digits = re.sub(r'\D', '', p)
                if 7 <= len(digits) <= 15:
                    valid_phones.append(p.strip())
            if valid_phones:
                candidate_fields.append({"field": "phones", "value": valid_phones, "source": self.source_name, "method": "notes_regex_phones"})


            # 4. Skills
            skills_match = re.search(r'Skills:\s*(.*)', content, re.IGNORECASE)
            if skills_match:
                skills_list = [s.strip() for s in re.split(r'[,\n;]', skills_match.group(1)) if s.strip()]
                if skills_list:
                    candidate_fields.append({"field": "skills", "value": skills_list, "source": self.source_name, "method": "notes_regex_skills"})

            # 5. Company & Job Title
            job_match = re.search(r'(?:currently a|is a|works as a)\s+([^.\n]+?)\s+at\s+([^.\n]+)', content, re.IGNORECASE)
            if job_match:
                title = job_match.group(1).strip()
                company = job_match.group(2).strip()
                candidate_fields.append({"field": "title", "value": title, "source": self.source_name, "method": "notes_regex_job"})
                candidate_fields.append({"field": "company", "value": company, "source": self.source_name, "method": "notes_regex_job"})
            else:
                company_match = re.search(r'worked at\s+([^.\n]+?)\s+since\s+(\d{4}-\d{2})', content, re.IGNORECASE)
                if company_match:
                    candidate_fields.append({"field": "company", "value": company_match.group(1).strip(), "source": self.source_name, "method": "notes_regex_job"})

            # 6. Years of Experience
            yoe_match = re.search(r'(\d+)\s*years\s+of\s+experience', content, re.IGNORECASE)
            if yoe_match:
                candidate_fields.append({"field": "years_experience", "value": int(yoe_match.group(1)), "source": self.source_name, "method": "notes_regex_yoe"})

            # 7. Country / Location
            country_match = re.search(r'(?:Country of residence|Location):\s*(.*)', content, re.IGNORECASE)
            if country_match:
                candidate_fields.append({"field": "country", "value": country_match.group(1).strip(), "source": self.source_name, "method": "notes_regex_country"})

            if candidate_fields:
                candidates.append(candidate_fields)
        except Exception as e:
            logger.warning(f"Failed to extract candidate data from recruiter notes {self.file_path}: {e}")

        return candidates
