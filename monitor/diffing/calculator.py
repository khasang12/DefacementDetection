"""
Simple diff calculation module for comparing HTML content.
"""

import difflib
from typing import Dict
from config import get_config
from logger import get_logger


class DiffCalculator:
    """Simple and fast HTML diff generator using SequenceMatcher."""

    def __init__(self):
        """Initialize the diff calculator."""
        self.config = get_config()
        self.logger = get_logger("diff_calculator")

    def get_diff(
        self,
        old_content: str,
        new_content: str,
        from_desc: str = "Previous Version",
        to_desc: str = "Current Version",
    ) -> str:
        """
        Compares two strings and returns a side-by-side HTML diff.
        Returns: str (HTML)
        """
        self.logger.info("Diff: Calculating difference ...")
        if not old_content:
            return self._create_no_previous_diff(new_content)
        if not new_content:
            return self._create_no_current_diff(old_content)

        try:
            return self._create_simple_diff(
                old_content, new_content, from_desc, to_desc
            )
        except Exception as e:
            self.logger.error(f"Error generating diff: {e}")
            return self._create_fallback_diff(old_content, new_content)

    def get_unified_diff(
        self,
        old_content: str,
        new_content: str,
        from_desc: str = "Previous",
        to_desc: str = "Current",
    ) -> str:
        """
        Returns a unified diff in text format.
        """
        if not old_content:
            return f"--- {from_desc}\n+++ {to_desc}\n{new_content}"
        if not new_content:
            return f"--- {from_desc}\n+++ {to_desc}\n"

        diff = difflib.unified_diff(
            old_content.splitlines(keepends=True),
            new_content.splitlines(keepends=True),
            fromfile=from_desc,
            tofile=to_desc,
            lineterm="",
            n=3,
        )
        return "".join(diff)

    def get_similarity_ratio(self, old_content: str, new_content: str) -> float:
        """
        Calculate similarity ratio between two content strings.
        Returns: float between 0.0 and 1.0
        """
        if not old_content or not new_content:
            return 0.0

        return difflib.SequenceMatcher(None, old_content, new_content).ratio()

    def get_change_summary(self, old_content: str, new_content: str) -> dict:
        """
        Generate a summary of changes between two content strings.
        Returns: dict with keys: lines_added, lines_removed, lines_changed, similarity_ratio
        """
        if not old_content:
            new_lines = len(new_content.splitlines()) if new_content else 0
            return {
                "lines_added": new_lines,
                "lines_removed": 0,
                "lines_changed": new_lines,
                "similarity_ratio": 0.0,
            }

        if not new_content:
            old_lines = len(old_content.splitlines())
            return {
                "lines_added": 0,
                "lines_removed": old_lines,
                "lines_changed": old_lines,
                "similarity_ratio": 0.0,
            }

        matcher = difflib.SequenceMatcher(
            None, old_content.splitlines(), new_content.splitlines()
        )
        lines_added = lines_removed = lines_changed = 0

        for tag, i1, i2, j1, j2 in matcher.get_opcodes():
            if tag == "replace":
                lines_changed += max(i2 - i1, j2 - j1)
                lines_added += j2 - j1
                lines_removed += i2 - i1
            elif tag == "delete":
                lines_removed += i2 - i1
                lines_changed += i2 - i1
            elif tag == "insert":
                lines_added += j2 - j1
                lines_changed += j2 - j1

        return {
            "lines_added": lines_added,
            "lines_removed": lines_removed,
            "lines_changed": lines_changed,
            "similarity_ratio": matcher.ratio(),
        }

    def _create_no_previous_diff(self, new_content: str) -> str:
        """Create diff when no previous content exists."""
        preview = self._escape_html(new_content[:1000])
        truncated = "..." if len(new_content) > 1000 else ""

        return f"""<html>
<head><title>Initial Version</title></head>
<body>
<h2>Initial Version - No previous content to compare</h2>
<table border="1" width="100%">
<tr><th>Current Version</th></tr>
<tr><td><pre>{preview}{truncated}</pre></td></tr>
</table>
</body>
</html>"""

    def _create_no_current_diff(self, old_content: str) -> str:
        """Create diff when no current content exists."""
        preview = self._escape_html(old_content[:1000])
        truncated = "..." if len(old_content) > 1000 else ""

        return f"""<html>
<head><title>Content Removed</title></head>
<body>
<h2>Content Removed - No current content available</h2>
<table border="1" width="100%">
<tr><th>Previous Version</th></tr>
<tr><td><pre>{preview}{truncated}</pre></td></tr>
</table>
</body>
</html>"""

    def _create_simple_diff(
        self, old_content: str, new_content: str, from_desc: str, to_desc: str
    ) -> str:
        """
        Create a simple HTML diff using SequenceMatcher.
        """
        old_lines = old_content.splitlines()
        new_lines = new_content.splitlines()

        matcher = difflib.SequenceMatcher(None, old_lines, new_lines)

        html = f"""<html>
<head>
<title>Diff: {from_desc} vs {to_desc}</title>
<style>
.diff {{ font-family: monospace; font-size: 12px; }}
.add {{ background-color: #e6ffed; }}
.del {{ background-color: #ffecec; }}
.change {{ background-color: #fff3cd; }}
table {{ border-collapse: collapse; width: 100%; }}
td, th {{ border: 1px solid #ccc; padding: 4px; vertical-align: top; }}
th {{ background-color: #f0f0f0; }}
.line-num {{ text-align: right; width: 50px; background-color: #f5f5f5; }}
</style>
</head>
<body>
<h2>Changes: {from_desc} → {to_desc}</h2>
<p><strong>Similarity:</strong> {matcher.ratio():.1%}</p>
<table class="diff">
<tr><th>Line</th><th>Previous</th><th>Line</th><th>Current</th></tr>"""

        old_line_num = new_line_num = 1
        changes_shown = 0

        for tag, i1, i2, j1, j2 in matcher.get_opcodes():
            if changes_shown >= 50:  # Limit output
                html += f'<tr><td colspan="4" style="text-align: center; font-style: italic;">... more changes truncated for performance ...</td></tr>'
                break

            if tag == "equal":
                # Show only a few equal lines for context
                if i2 - i1 <= 3:  # Show all if few lines
                    for i in range(i2 - i1):
                        line = self._escape_html(old_lines[i1 + i][:100])
                        html += f'<tr><td class="line-num">{old_line_num + i}</td><td>{line}</td><td class="line-num">{new_line_num + i}</td><td>{line}</td></tr>'
                else:  # Show first and last, skip middle
                    line = self._escape_html(old_lines[i1][:100])
                    html += f'<tr><td class="line-num">{old_line_num}</td><td>{line}</td><td class="line-num">{new_line_num}</td><td>{line}</td></tr>'
                    html += f'<tr><td colspan="4" style="text-align: center; color: #666;">... {i2 - i1 - 2} equal lines ...</td></tr>'
                    line = self._escape_html(old_lines[i2 - 1][:100])
                    html += f'<tr><td class="line-num">{old_line_num + i2 - i1 - 1}</td><td>{line}</td><td class="line-num">{new_line_num + j2 - j1 - 1}</td><td>{line}</td></tr>'
                old_line_num += i2 - i1
                new_line_num += j2 - j1

            elif tag == "delete":
                changes_shown += 1
                for i in range(min(5, i2 - i1)):  # Max 5 lines
                    line = self._escape_html(old_lines[i1 + i][:100])
                    html += f'<tr class="del"><td class="line-num">{old_line_num + i}</td><td>{line}</td><td>-</td><td></td></tr>'
                if i2 - i1 > 5:
                    html += f'<tr><td colspan="4" style="text-align: center; font-style: italic;">... {i2 - i1 - 5} more deleted lines ...</td></tr>'
                old_line_num += i2 - i1

            elif tag == "insert":
                changes_shown += 1
                for j in range(min(5, j2 - j1)):  # Max 5 lines
                    line = self._escape_html(new_lines[j1 + j][:100])
                    html += f'<tr class="add"><td>-</td><td></td><td class="line-num">{new_line_num + j}</td><td>{line}</td></tr>'
                if j2 - j1 > 5:
                    html += f'<tr><td colspan="4" style="text-align: center; font-style: italic;">... {j2 - j1 - 5} more inserted lines ...</td></tr>'
                new_line_num += j2 - j1

            elif tag == "replace":
                changes_shown += 1
                max_lines = min(5, max(i2 - i1, j2 - j1))
                for k in range(max_lines):
                    old_line = (
                        self._escape_html(old_lines[i1 + k][:100])
                        if k < i2 - i1
                        else ""
                    )
                    new_line = (
                        self._escape_html(new_lines[j1 + k][:100])
                        if k < j2 - j1
                        else ""
                    )
                    old_num = old_line_num + k if k < i2 - i1 else "-"
                    new_num = new_line_num + k if k < j2 - j1 else "-"
                    html += f'<tr class="change"><td class="line-num">{old_num}</td><td>{old_line}</td><td class="line-num">{new_num}</td><td>{new_line}</td></tr>'
                old_line_num += i2 - i1
                new_line_num += j2 - j1

        html += "</table></body></html>"
        return html

    def _escape_html(self, text: str) -> str:
        """Escape HTML special characters."""
        if not text:
            return ""
        return text.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")

    def _create_fallback_diff(self, old_content: str, new_content: str) -> str:
        """Create a fallback diff when diff generation fails."""
        unified_diff = self.get_unified_diff(old_content, new_content)
        preview = self._escape_html(unified_diff[:2000])
        truncated = "..." if len(unified_diff) > 2000 else ""

        return f"""<html>
<head><title>Diff (Fallback Mode)</title></head>
<body>
<h2>Diff Comparison (Simple Mode)</h2>
<p><strong>Note:</strong> HTML diff generation failed, showing text diff instead.</p>
<pre>{preview}{truncated}</pre>
</body>
</html>"""
