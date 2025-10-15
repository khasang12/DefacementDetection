import json
import os
import hashlib
from agent import capture_website_data, get_file_hashes


class AnalysisEngine:
    def __init__(self, baseline_dir: str):
        self.baseline_dir = baseline_dir
        if not os.path.exists(self.baseline_dir):
            os.makedirs(self.baseline_dir)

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

    def analyze(self, target: dict) -> (bool, list):
        url_id = target['id']
        url = target['url']

        baseline = self.load_baseline(url_id)
        if not baseline:
            return False, [f"Không tìm thấy baseline cho {url_id}."]

        reasons = []

        # 1. Phân tích DOM
        if target.get('monitor_dom', False) and 'dom_hash' in baseline:
            html = capture_website_data(url)
            if html:
                current_dom_hash = self.calculate_hash(html)
                print(current_dom_hash, baseline['dom_hash'])
                if current_dom_hash != baseline['dom_hash']:
                    reasons.append(f"Phát hiện thay đổi trong DOM/giao diện của trang.")
            else:
                reasons.append(f"Không thể truy cập URL để kiểm tra DOM.")

        # 2. Phân tích Tệp (FIM)
        if target.get('monitor_files', False) and 'file_hashes' in baseline:
            file_path = target.get('file_path')
            if file_path:
                current_hashes = get_file_hashes('vulnerable_app', file_path)
                if current_hashes:
                    baseline_hashes = baseline['file_hashes']

                    baseline_files = set(baseline_hashes.keys())
                    current_files = set(current_hashes.keys())

                    new_files = current_files - baseline_files
                    deleted_files = baseline_files - current_files
                    common_files = baseline_files.intersection(current_files)

                    if new_files:
                        for f in new_files:
                            reasons.append(f"Phát hiện tệp mới: {f}")
                    if deleted_files:
                        for f in deleted_files:
                            reasons.append(f"Phát hiện tệp bị xóa: {f}")

                    for f in common_files:
                        if baseline_hashes[f] != current_hashes[f]:
                            reasons.append(f"Phát hiện tệp bị sửa đổi: {f}")
                else:
                    reasons.append(f"Không thể lấy hash tệp hiện tại.")

        return reasons
