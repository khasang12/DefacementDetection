import json
import os
import hashlib
from bs4 import BeautifulSoup
from agent import capture_website_data, get_file_hashes


class AnalysisEngine:
    def __init__(self, baseline_dir: str):
        self.baseline_dir = baseline_dir
        if not os.path.exists(self.baseline_dir):
            os.makedirs(self.baseline_dir)

    def get_dom_structure(self, soup):
        """Recursively traverses the DOM and returns a string representation of the structure."""
        structure = ""
        for tag in soup.find_all(True, recursive=False):
            structure += tag.name
            if tag.find_all(True, recursive=False):
                structure += "(" + self.get_dom_structure(tag) + ")"
        return structure

    def calculate_hash(self, content: str) -> str:
        return hashlib.sha256(content.encode('utf-8')).hexdigest()

    def create_baseline(self, url_id: str, data: dict):
        baseline_path = os.path.join(self.baseline_dir, f"{url_id}_baseline.json")
        with open(baseline_path, 'w') as f:
            json.dump(data, f, indent=2)

    def load_baseline(self, url_id: str) -> dict:
        baseline_path = os.path.join(self.baseline_dir, f"{url_id}_baseline.json")
        if not os.path.exists(baseline_path):
            return None
        with open(baseline_path, 'r') as f:
            return json.load(f)

    def analyze_dom(self, target: dict) -> list:
        url_id = target['id']
        url = target['url']

        baseline = self.load_baseline(url_id)
        if not baseline:
            return [f"Baseline not found for {url_id}."]

        reasons = []

        if target.get('monitor_dom', False) and 'dom_structure_hash' in baseline:
            html = capture_website_data(url)
            if html:
                soup = BeautifulSoup(html, 'html.parser')
                current_structure = self.get_dom_structure(soup)
                current_structure_hash = self.calculate_hash(current_structure)

                if current_structure_hash != baseline['dom_structure_hash']:
                    reasons.append(f"Change detected in the DOM structure of the page.")
            else:
                reasons.append(f"Could not access URL to check DOM.")
        return reasons

    def analyze_fim(self, target: dict) -> dict:
        url_id = target['id']
        url = target['url']

        baseline = self.load_baseline(url_id)
        if not baseline:
            return {"error": f"Baseline not found for {url_id}."}

        reasons = {}

        if target.get('monitor_files', False) and 'file_hashes' in baseline:
            file_path = target.get('file_path')
            if file_path:
                current_hashes = get_file_hashes('vulnerable_app', file_path)
                if current_hashes:
                    baseline_hashes = baseline['file_hashes']
                    print(f"Baseline hashes: {baseline_hashes}")
                    print(f"Current hashes: {current_hashes}")

                    baseline_files = set(baseline_hashes.keys())
                    current_files = set(current_hashes.keys())

                    new_files = current_files - baseline_files
                    deleted_files = baseline_files - current_files
                    common_files = baseline_files.intersection(current_files)

                    print(f"New files: {new_files}")
                    print(f"Deleted files: {deleted_files}")
                    print(f"Common files: {common_files}")

                    if new_files:
                        reasons["added"] = new_files
                    if deleted_files:
                        reasons["removed"] = deleted_files

                    modified_files = [f for f in common_files if baseline_hashes[f] != current_hashes[f]]
                    if modified_files:
                        reasons["modified"] = modified_files
                else:
                    reasons["error"] = "Could not get current file hashes."

        return reasons
