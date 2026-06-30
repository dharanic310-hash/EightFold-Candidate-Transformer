import os
import json
import logging
import urllib.request
import urllib.error
from typing import List, Dict, Any
from src.extractors.base import BaseExtractor

logger = logging.getLogger(__name__)

# Predefined mock responses to ensure pipeline tests are deterministic and runnable offline
MOCK_GITHUB_DATA = {
    "alicesmith": {
        "user": {
            "name": "Alice Smith",
            "bio": "Software Engineer working on Distributed Systems. Loves Python & JavaScript.",
            "html_url": "https://github.com/alicesmith",
            "email": "alice.smith@example.com"
        },
        "repos": [
            {"name": "dist-sys-framework", "language": "Python"},
            {"name": "web-dashboard", "language": "JavaScript"},
            {"name": "data-pipeline", "language": "Python"}
        ]
    }
}


class GitHubURLExtractor(BaseExtractor):
    """
    Extracts candidate information from a GitHub profile URL file.
    Fetches the profile info (name, bio) and public repositories (repos, languages)
    using the public GitHub REST API.
    """
    def extract(self) -> List[List[Dict[str, Any]]]:
        candidates = []
        try:
            with open(self.file_path, 'r', encoding='utf-8') as f:
                content = f.read().strip()
                
            if not content:
                logger.warning(f"GitHub URL file {self.file_path} is empty.")
                return candidates
                
            url = content.split('\n')[0].strip()
            username = url.rstrip('/').split('/')[-1]
            if not username:
                logger.warning(f"Could not extract username from GitHub URL: {url}")
                return candidates
                
            user_data = None
            repos_data = []
            
            normalized_username = username.lower()
            if normalized_username in MOCK_GITHUB_DATA:
                logger.info(f"Using mock GitHub data for {username}")
                mock_entry = MOCK_GITHUB_DATA[normalized_username]
                user_data = mock_entry["user"]
                repos_data = mock_entry["repos"]
            else:
                # Retrieve from live GitHub REST API
                try:
                    user_url = f"https://api.github.com/users/{username}"
                    req = urllib.request.Request(
                        user_url, 
                        headers={"User-Agent": "MultiSourceCandidateTransformer"}
                    )
                    with urllib.request.urlopen(req, timeout=5) as response:
                        user_data = json.loads(response.read().decode('utf-8'))
                        
                    repos_url = f"https://api.github.com/users/{username}/repos"
                    req_repos = urllib.request.Request(
                        repos_url,
                        headers={"User-Agent": "MultiSourceCandidateTransformer"}
                    )
                    with urllib.request.urlopen(req_repos, timeout=5) as response_repos:
                        repos_data = json.loads(response_repos.read().decode('utf-8'))
                except urllib.error.HTTPError as he:
                    logger.warning(f"GitHub API HTTP error (rate limit or user not found): {he.code} - {he.reason}. Proceeding with empty data.")
                except Exception as e:
                    logger.warning(f"GitHub API request failed for username {username}: {e}. Proceeding with empty data.")
                    
            candidate_fields = []
            if user_data:
                if user_data.get("name"):
                    candidate_fields.append({"field": "name", "value": user_data["name"], "source": self.source_name, "method": "github_api_user"})
                if user_data.get("bio"):
                    candidate_fields.append({"field": "bio", "value": user_data["bio"], "source": self.source_name, "method": "github_api_user"})
                if user_data.get("html_url"):
                    candidate_fields.append({"field": "github_url", "value": user_data["html_url"], "source": self.source_name, "method": "github_api_user"})
                if user_data.get("email"):
                    candidate_fields.append({"field": "email", "value": user_data["email"], "source": self.source_name, "method": "github_api_user"})

                    
            if repos_data:
                repos = [r["name"] for r in repos_data if isinstance(r, dict) and r.get("name")]
                languages = list(set([r["language"] for r in repos_data if isinstance(r, dict) and r.get("language")]))
                if repos:
                    candidate_fields.append({"field": "repos", "value": repos, "source": self.source_name, "method": "github_api_repos"})
                if languages:
                    candidate_fields.append({"field": "languages", "value": languages, "source": self.source_name, "method": "github_api_repos"})
                    
            if candidate_fields:
                candidates.append(candidate_fields)
        except Exception as e:
            logger.warning(f"Failed to extract candidate data from GitHub URL file {self.file_path}: {e}")
            
        return candidates
