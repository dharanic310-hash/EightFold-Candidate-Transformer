import os
import re
import logging
from typing import List, Dict, Any
from src.extractors.base import BaseExtractor

logger = logging.getLogger(__name__)

class ResumeExtractor(BaseExtractor):
    """
    Extracts candidate records from unstructured resume files.
    Reads TXT format natively and handles PDF/DOCX if libraries are installed.
    Uses regex and rule-based heuristics to structure experience, education, and skills.
    """
    def extract(self) -> List[List[Dict[str, Any]]]:
        candidates = []
        try:
            content = ""
            _, ext = os.path.splitext(self.file_path.lower())
            
            if ext == '.txt':
                with open(self.file_path, 'r', encoding='utf-8') as f:
                    content = f.read()
            elif ext == '.pdf':
                try:
                    import pypdf
                    reader = pypdf.PdfReader(self.file_path)
                    content = "".join([page.extract_text() or "" for page in reader.pages])
                except ImportError:
                    logger.warning(f"pypdf not installed. Skipping PDF parse for {self.file_path}.")
            elif ext == '.docx':
                try:
                    import docx
                    doc = docx.Document(self.file_path)
                    content = "\n".join([p.text for p in doc.paragraphs])
                except ImportError:
                    logger.warning(f"python-docx not installed. Skipping DOCX parse for {self.file_path}.")
            else:
                logger.warning(f"Unsupported resume extension {ext} for {self.file_path}")
                
            if not content or not content.strip():
                return candidates

            candidate_fields = []
            
            # 1. Emails
            emails = re.findall(r'[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}', content)
            if emails:
                candidate_fields.append({"field": "emails", "value": emails, "source": self.source_name, "method": "resume_regex_emails"})
                
            # 2. Phones
            raw_phones = re.findall(r'\+?\d[\d\s\(\).-]{7,}\d', content)
            valid_phones = []
            for p in raw_phones:
                digits = re.sub(r'\D', '', p)
                if 7 <= len(digits) <= 15:
                    valid_phones.append(p.strip())
            if valid_phones:
                candidate_fields.append({"field": "phones", "value": valid_phones, "source": self.source_name, "method": "resume_regex_phones"})


            # 3. Name (heuristic: first line not containing symbols or digits of a phone/email)
            lines = [line.strip() for line in content.split('\n') if line.strip()]
            name = None
            for line in lines:
                if '@' in line:
                    continue
                if any(c.isdigit() for c in line) and len(re.sub(r'\D', '', line)) >= 7:
                    continue
                if line.upper() in ['EXPERIENCE', 'EDUCATION', 'SKILLS', 'SUMMARY', 'OBJECTIVE']:
                    continue
                if len(line) < 50:
                    name = line
                    break
            if name:
                candidate_fields.append({"field": "name", "value": name, "source": self.source_name, "method": "resume_heuristic_name"})

            # 4. Extract sections
            sections = self._parse_sections(content)
            
            # 5. Skills
            if 'skills' in sections and sections['skills']:
                skills_list = [s.strip() for s in re.split(r'[,\n;]', sections['skills']) if s.strip()]
                if skills_list:
                    candidate_fields.append({"field": "skills", "value": skills_list, "source": self.source_name, "method": "resume_section_skills"})
                
            # 6. Experience
            if 'experience' in sections and sections['experience']:
                experience_list = self._parse_experience_section(sections['experience'])
                if experience_list:
                    candidate_fields.append({"field": "experience", "value": experience_list, "source": self.source_name, "method": "resume_section_experience"})
                    
            # 7. Education
            if 'education' in sections and sections['education']:
                education_list = self._parse_education_section(sections['education'])
                if education_list:
                    candidate_fields.append({"field": "education", "value": education_list, "source": self.source_name, "method": "resume_section_education"})

            if candidate_fields:
                candidates.append(candidate_fields)

        except Exception as e:
            logger.warning(f"Failed to extract candidate data from resume {self.file_path}: {e}")

        return candidates

    def _parse_sections(self, content: str) -> Dict[str, str]:
        """Splits the text into logical blocks based on headers."""
        headers = ['EXPERIENCE', 'EDUCATION', 'SKILLS', 'SUMMARY', 'OBJECTIVE', 'WORK HISTORY', 'EMPLOYMENT']
        header_positions = []
        for h in headers:
            for match in re.finditer(r'\b' + re.escape(h) + r'\b', content, re.IGNORECASE):
                header_positions.append((match.start(), match.end(), h.lower()))
        
        header_positions.sort(key=lambda x: x[0])
        
        sections = {}
        for i in range(len(header_positions)):
            start_pos = header_positions[i][1]
            end_pos = header_positions[i+1][0] if i + 1 < len(header_positions) else len(content)
            section_name = header_positions[i][2]
            
            if section_name in ['work history', 'employment']:
                section_name = 'experience'
                
            sections[section_name] = content[start_pos:end_pos].strip()
            
        return sections

    def _parse_experience_section(self, text: str) -> List[Dict[str, Any]]:
        """Parses experience block into individual roles."""
        blocks = [b.strip() for b in text.split('\n\n') if b.strip()]
        exp_items = []
        for block in blocks:
            lines = [l.strip() for l in block.split('\n') if l.strip()]
            if not lines:
                continue
            
            title_comp = lines[0]
            company = None
            title = None
            for sep in [' - ', ' | ', ' at ', ', ']:
                if sep in title_comp:
                    parts = title_comp.split(sep, 1)
                    if sep == ' at ':
                        title, company = parts[0].strip(), parts[1].strip()
                    else:
                        company, title = parts[0].strip(), parts[1].strip()
                    break
            
            if not company and not title:
                company = title_comp
                title = "Employee"

            start_date = None
            end_date = None
            
            date_line_idx = 1
            if len(lines) > 1:
                # Look for patterns like YYYY-MM or YYYY-MM-DD or YYYY
                date_match = re.search(r'(\d{4}(?:-\d{2})?)\s+(?:to|[-–])\s+(\d{4}(?:-\d{2})?|Present)', lines[1], re.IGNORECASE)
                if date_match:
                    start_date, end_date = date_match.group(1), date_match.group(2)
                    date_line_idx = 2
                else:
                    date_match = re.search(r'(\d{4}(?:-\d{2})?)\s+(?:to|[-–])\s+(\d{4}(?:-\d{2})?|Present)', title_comp, re.IGNORECASE)
                    if date_match:
                        start_date, end_date = date_match.group(1), date_match.group(2)
                        date_line_idx = 1
            
            summary = "\n".join(lines[date_line_idx:])
            
            exp_items.append({
                "company": company,
                "title": title,
                "start": start_date,
                "end": end_date if end_date and end_date.lower() != "present" else None,
                "summary": summary
            })
            
        return exp_items

    def _parse_education_section(self, text: str) -> List[Dict[str, Any]]:
        """Parses education block into individual degree entries."""
        blocks = [b.strip() for b in text.split('\n\n') if b.strip()]
        edu_items = []
        for block in blocks:
            lines = [l.strip() for l in block.split('\n') if l.strip()]
            if not lines:
                continue
            
            institution = lines[0]
            degree = None
            field = None
            end_year = None
            
            text_block = " ".join(lines)
            year_match = re.search(r'\b(19\d{2}|20\d{2})\b', text_block)
            if year_match:
                end_year = int(year_match.group(1))
                
            degree_match = re.search(r'\b(B\.?S\.?|B\.?A\.?|M\.?S\.?|M\.?A\.?|Ph\.?D\.?|Bachelor|Master|Doctor)\b[^,\n]*', text_block, re.IGNORECASE)
            if degree_match:
                degree = degree_match.group(0).strip()
                if ' in ' in degree:
                    degree, field = degree.split(' in ', 1)
                    degree = degree.strip()
                    field = field.strip()
                    if end_year:
                        field = field.replace(str(end_year), '').strip(', ')
            
            edu_items.append({
                "institution": institution,
                "degree": degree,
                "field": field,
                "end_year": end_year
            })
        return edu_items
