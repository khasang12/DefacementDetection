"""
Diff calculation module for comparing HTML content.
"""

import difflib
from typing import Optional


class DiffCalculator:
    """Generates an HTML diff between two text strings."""

    def __init__(self, wrapcolumn: int = 80):
        """Initialize the diff calculator with wrap column."""
        self.wrapcolumn = wrapcolumn

    def get_diff(self, old_content: str, new_content: str,
                 from_desc: str = "Previous Version",
                 to_desc: str = "Current Version") -> str:
        """
        Compares two strings and returns a side-by-side HTML diff.
        Returns: str (HTML)
        """
        print("Diff: Calculating difference...")
        if not old_content:
            return self._create_no_previous_diff(new_content)
        if not new_content:
            return self._create_no_current_diff(old_content)

        differ = difflib.HtmlDiff(wrapcolumn=self.wrapcolumn)
        diff = differ.make_file(
            old_content.splitlines(keepends=True),
            new_content.splitlines(keepends=True),
            fromdesc=from_desc,
            todesc=to_desc,
            context=True,
            numlines=3
        )
        return diff

    def get_unified_diff(self, old_content: str, new_content: str,
                         from_desc: str = "Previous",
                         to_desc: str = "Current") -> str:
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
            lineterm='',
            n=3
        )
        return ''.join(diff)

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
            return {
                'lines_added': len(new_content.splitlines()) if new_content else 0,
                'lines_removed': 0,
                'lines_changed': len(new_content.splitlines()) if new_content else 0,
                'similarity_ratio': 0.0
            }

        if not new_content:
            return {
                'lines_added': 0,
                'lines_removed': len(old_content.splitlines()),
                'lines_changed': len(old_content.splitlines()),
                'similarity_ratio': 0.0
            }

        old_lines = old_content.splitlines()
        new_lines = new_content.splitlines()

        matcher = difflib.SequenceMatcher(None, old_lines, new_lines)
        lines_added = 0
        lines_removed = 0
        lines_changed = 0

        for tag, i1, i2, j1, j2 in matcher.get_opcodes():
            if tag == 'replace':
                lines_changed += max(i2 - i1, j2 - j1)
                lines_added += j2 - j1
                lines_removed += i2 - i1
            elif tag == 'delete':
                lines_removed += i2 - i1
                lines_changed += i2 - i1
            elif tag == 'insert':
                lines_added += j2 - j1
                lines_changed += j2 - j1

        return {
            'lines_added': lines_added,
            'lines_removed': lines_removed,
            'lines_changed': lines_changed,
            'similarity_ratio': self.get_similarity_ratio(old_content, new_content)
        }

    def _create_no_previous_diff(self, new_content: str) -> str:
        """Create diff when no previous content exists."""
        return f"""
        <html>
        <head><title>Initial Version</title></head>
        <body>
        <h2>Initial Version - No previous content to compare</h2>
        <table border="1" width="100%">
        <tr><th>Current Version</th></tr>
        <tr><td><pre>{new_content[:1000]}{'...' if len(new_content) > 1000 else ''}</pre></td></tr>
        </table>
        </body>
        </html>
        """

    def _create_no_current_diff(self, old_content: str) -> str:
        """Create diff when no current content exists."""
        return f"""
        <html>
        <head><title>Content Removed</title></head>
        <body>
        <h2>Content Removed - No current content available</h2>
        <table border="1" width="100%">
        <tr><th>Previous Version</th></tr>
        <tr><td><pre>{old_content[:1000]}{'...' if len(old_content) > 1000 else ''}</pre></td></tr>
        </table>
        </body>
        </html>
        """