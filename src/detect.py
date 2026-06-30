import os
import json
import logging

logger = logging.getLogger(__name__)

def detect_source_type(file_path: str) -> str:
    """
    Detects the source type of a candidate file based on extension and content signatures.
    Prioritizes filename keywords, then falls back to content analysis.
    """
    if not file_path:
        return "unknown"
        
    _, ext = os.path.splitext(file_path.lower())
    filename = os.path.basename(file_path).lower()
    
    # 1. Prioritize Filename Keyword Checking (High Confidence)
    if 'recruiter' in filename and 'csv' in filename:
        return 'recruiter_csv'
    elif 'linkedin' in filename:
        return 'linkedin_json'
    elif 'ats' in filename:
        return 'ats_json'
    elif 'github' in filename:
        return 'github_url'
    elif 'notes' in filename:
        return 'recruiter_notes'
    elif 'resume' in filename:
        return 'resume'
        
    # 2. Extension and Content Check (if file exists)
    if os.path.exists(file_path):
        if ext == '.csv':
            return 'recruiter_csv'
        elif ext in ('.pdf', '.docx'):
            return 'resume'
        elif ext == '.json':
            try:
                with open(file_path, 'r', encoding='utf-8') as f:
                    data = json.load(f)
                if isinstance(data, dict):
                    if any(k in data for k in ['headline', 'experience', 'education']):
                        return 'linkedin_json'
                    return 'ats_json'
                return 'ats_json'
            except Exception:
                pass
        elif ext == '.txt':
            try:
                with open(file_path, 'r', encoding='utf-8') as f:
                    content = f.read().strip()
                
                if 'github.com/' in content or (content.startswith('http') and 'github' in content):
                    return 'github_url'
                    
                content_upper = content.upper()
                resume_keywords = ['EXPERIENCE', 'EDUCATION', 'SKILLS', 'WORK HISTORY', 'EMPLOYMENT']
                match_count = sum(1 for kw in resume_keywords if kw in content_upper)
                
                if match_count >= 2:
                    return 'resume'
                
                return 'recruiter_notes'
            except Exception:
                pass

    # 3. Last resort fallback by extension
    if ext == '.csv':
        return 'recruiter_csv'
    elif ext in ('.pdf', '.docx'):
        return 'resume'
    elif ext == '.json':
        return 'ats_json'
    elif ext == '.txt':
        return 'recruiter_notes'
        
    return 'unknown'


