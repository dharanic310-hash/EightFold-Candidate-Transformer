import json
import logging
from typing import List, Dict, Any
from src.extractors.base import BaseExtractor

logger = logging.getLogger(__name__)

class ATSJSONExtractor(BaseExtractor):
    """
    Extracts candidate records from a semi-structured ATS JSON export.
    Resolves field names using path traversal to handle structural mismatches.
    """
    def extract(self) -> List[List[Dict[str, Any]]]:
        candidates = []
        try:
            with open(self.file_path, 'r', encoding='utf-8') as f:
                data = json.load(f)
                
            records = data if isinstance(data, list) else [data]
            
            for item in records:
                candidate_fields = []
                
                # Map various JSON paths to raw fields
                name_paths = ['name', 'fullName', 'full_name', 'applicant.name', 'applicant.fullName', 'applicant.full_name']
                email_paths = ['email', 'email_address', 'contacts.email', 'contact_info.email', 'applicant.contacts.email']
                phone_paths = ['phone', 'tel', 'telephone', 'mobile', 'contacts.tel', 'contact_info.phone', 'applicant.contacts.tel']
                company_paths = ['company', 'current_company', 'companyName', 'currentJob.companyName', 'job.company']
                title_paths = ['title', 'jobTitle', 'job_title', 'currentJob.jobTitle', 'job.title', 'role']
                
                name_val = self._find_value(item, name_paths)
                if name_val:
                    candidate_fields.append({"field": "name", "value": str(name_val).strip(), "source": self.source_name, "method": "json_path_lookup"})
                
                email_val = self._find_value(item, email_paths)
                if email_val:
                    candidate_fields.append({"field": "email", "value": str(email_val).strip(), "source": self.source_name, "method": "json_path_lookup"})
                    
                phone_val = self._find_value(item, phone_paths)
                if phone_val:
                    candidate_fields.append({"field": "phone", "value": str(phone_val).strip(), "source": self.source_name, "method": "json_path_lookup"})
                    
                company_val = self._find_value(item, company_paths)
                if company_val:
                    candidate_fields.append({"field": "company", "value": str(company_val).strip(), "source": self.source_name, "method": "json_path_lookup"})
                    
                title_val = self._find_value(item, title_paths)
                if title_val:
                    candidate_fields.append({"field": "title", "value": str(title_val).strip(), "source": self.source_name, "method": "json_path_lookup"})
                    
                if candidate_fields:
                    candidates.append(candidate_fields)
        except Exception as e:
            logger.warning(f"Failed to extract candidate data from ATS JSON file {self.file_path}: {e}")
            
        return candidates

    def _find_value(self, obj: Any, keys: List[str]) -> Any:
        """Traverses dictionary with dotted-path support to find a matching key value."""
        for key in keys:
            parts = key.split('.')
            curr = obj
            found = True
            for part in parts:
                if isinstance(curr, dict) and part in curr:
                    curr = curr[part]
                else:
                    found = False
                    break
            if found and curr is not None:
                return curr
        return None
