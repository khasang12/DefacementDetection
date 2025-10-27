"""
Diff calculation module for comparing HTML content.
"""

import difflib
from typing import Optional
from config import get_config
from logger import get_logger

class DiffCalculator:
    """Generates an HTML diff between two text strings."""

    def __init__(self, wrapcolumn: int = 80):
        """Initialize the diff calculator with wrap column."""
        self.wrapcolumn = wrapcolumn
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
        self.logger.info("Diff: Calculating difference...")
        if not old_content:
            return self._create_no_previous_diff(new_content)
        if not new_content:
            return self._create_no_current_diff(old_content)

        # Pre-process content to prevent recursion errors
        old_processed = self._preprocess_content(old_content)
        new_processed = self._preprocess_content(new_content)

        try:
            # Use wrapcolumn=0 to disable line wrapping which can cause recursion
            differ = difflib.HtmlDiff(wrapcolumn=0)
            diff = differ.make_file(
                old_processed.splitlines(keepends=True),
                new_processed.splitlines(keepends=True),
                fromdesc=from_desc,
                todesc=to_desc,
                context=True,
                numlines=3,
            )
            return diff
        except RecursionError:
            self.logger.warning("HtmlDiff recursion error, falling back to unified diff")
            return self._create_fallback_diff(old_processed, new_processed, from_desc, to_desc)
        except Exception as e:
            self.logger.error(f"Error generating HTML diff: {e}")
            return self._create_fallback_diff(old_processed, new_processed, from_desc, to_desc)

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
            return {
                "lines_added": len(new_content.splitlines()) if new_content else 0,
                "lines_removed": 0,
                "lines_changed": len(new_content.splitlines()) if new_content else 0,
                "similarity_ratio": 0.0,
            }

        if not new_content:
            return {
                "lines_added": 0,
                "lines_removed": len(old_content.splitlines()),
                "lines_changed": len(old_content.splitlines()),
                "similarity_ratio": 0.0,
            }

        old_lines = old_content.splitlines()
        new_lines = new_content.splitlines()

        matcher = difflib.SequenceMatcher(None, old_lines, new_lines)
        lines_added = 0
        lines_removed = 0
        lines_changed = 0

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
            "similarity_ratio": self.get_similarity_ratio(old_content, new_content),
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

    def _preprocess_content(self, content: str) -> str:
        """
        Pre-process content to prevent recursion errors in HtmlDiff.
        """
        if not content:
            return content

        # Split very long lines to prevent wrapping issues
        lines = content.splitlines()
        processed_lines = []

        for line in lines:
            # If line is extremely long (>10000 chars), split it
            if len(line) > 10000:
                # Split at logical HTML boundaries if possible
                if '>' in line:
                    # Split at HTML tag boundaries
                    parts = line.split('>')
                    current_chunk = ""
                    for part in parts:
                        test_chunk = current_chunk + part + '>'
                        if len(test_chunk) > 8000:  # Split before it gets too long
                            if current_chunk:
                                processed_lines.append(current_chunk)
                            current_chunk = part + '>'
                        else:
                            current_chunk = test_chunk
                    if current_chunk:
                        processed_lines.append(current_chunk)
                else:
                    # No HTML tags, split at fixed intervals
                    for i in range(0, len(line), 8000):
                        processed_lines.append(line[i:i+8000])
            else:
                processed_lines.append(line)

        return '\n'.join(processed_lines)

    def _create_fallback_diff(self, old_content: str, new_content: str, from_desc: str, to_desc: str) -> str:
        """
        Create a fallback diff when HtmlDiff fails.
        """
        # Use unified diff as fallback
        unified_diff = self.get_unified_diff(old_content, new_content, from_desc, to_desc)

        return f"""
        <html>
        <head><title>Diff (Fallback Mode)</title></head>
        <body>
        <h2>Diff Comparison (Simple Mode)</h2>
        <p><strong>Note:</strong> HTML diff encountered an error, showing unified text diff instead.</p>
        <table border="1" width="100%">
        <tr><th colspan="2">Text Differences</th></tr>
        <tr><td colspan="2"><pre>{unified_diff[:5000]}{'...' if len(unified_diff) > 5000 else ''}</pre></td></tr>
        </table>
        </body>
        </html>
        """
