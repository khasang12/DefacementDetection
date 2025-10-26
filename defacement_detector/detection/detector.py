"""
Defacement detection module for analyzing content and images.

This module implements security-focused detection heuristics to identify
potential website defacement attempts through text and image analysis.
"""

import re
from typing import Tuple, Optional, List, Dict, Any
from PIL import Image
import io

from logger import get_logger, log_defacement_alert
from config import get_config, Config


class DefacementDetector:
    """
    Analyzes text and images for signs of defacement.

    This detector uses multiple heuristics:
    - Keyword-based text detection
    - Pattern-based HTML/JavaScript analysis
    - Structural change detection
    - Basic image analysis for suspicious content
    """

    def __init__(self, config: Optional[Config] = None):
        """
        Initialize the detector with configuration.

        Args:
            config: Configuration object. If None, uses default config.
        """
        self.config = config if config is not None else get_config()
        self.logger = get_logger("detector")

        # Initialize detection lists from configuration
        self.keyword_list = [kw.lower() for kw in self.config.DEFACEMENT_KEYWORDS]
        self.pattern_list = [
            re.compile(pattern, re.IGNORECASE)
            for pattern in self.config.SUSPICIOUS_PATTERNS
        ]
        self.defacement_phrases = [
            phrase.lower() for phrase in self.config.DEFACEMENT_PHRASES
        ]
        self.suspicious_scripts = self.config.SUSPICIOUS_SCRIPTS
        self.common_html_elements = self.config.COMMON_HTML_ELEMENTS

    def detect(
        self,
        new_text_content: str,
        new_screenshot_bytes: bytes,
        old_text_content: Optional[str] = None,
    ) -> Tuple[bool, List[str]]:
        """
        Runs all detection heuristics.
        Returns: (is_defaced, detection_reasons)
        """
        self.logger.info("Analyzing content for defacement...")
        detection_reasons = []

        # 1. Text-based detection
        text_reasons = self.detect_text(new_text_content, old_text_content)
        if text_reasons:
            detection_reasons.extend(text_reasons)
            self.logger.warning(f"Defacement keywords detected: {text_reasons}")

        # 2. Pattern-based detection
        pattern_reasons = self.detect_patterns(new_text_content)
        if pattern_reasons:
            detection_reasons.extend(pattern_reasons)
            self.logger.warning(f"Suspicious patterns detected: {pattern_reasons}")

        # 3. Structural changes detection
        if old_text_content:
            structure_reasons = self.detect_structural_changes(
                old_text_content, new_text_content
            )
            if structure_reasons:
                detection_reasons.extend(structure_reasons)
                self.logger.info(f"Structural changes detected: {structure_reasons}")

        # 4. Image-based detection (basic)
        image_reasons = self.detect_image(new_screenshot_bytes)
        if image_reasons:
            detection_reasons.extend(image_reasons)
            self.logger.warning(f"Suspicious image content detected: {image_reasons}")

        is_defaced = len(detection_reasons) > 0

        if is_defaced:
            self.logger.critical(f"DEFACEMENT DETECTED - Reasons: {detection_reasons}")
        else:
            self.logger.info("No defacement detected")

        return is_defaced, detection_reasons

    def detect_text(
        self, text_content: str, old_content: Optional[str] = None
    ) -> List[str]:
        """Checks for suspicious keywords in the text."""
        reasons = []
        text_lower = text_content.lower()

        for keyword in self.keyword_list:
            if keyword in text_lower:
                reasons.append(f"Keyword found: '{keyword}'")

        # Check for excessive capitalization (common in defacements)
        words = text_content.split()
        if words:
            caps_count = sum(1 for word in words if word.isupper() and len(word) > 3)
            caps_ratio = caps_count / len(words)
            if caps_ratio > self.config.CAPITALIZATION_THRESHOLD:
                reasons.append(f"High capitalization ratio: {caps_ratio:.2%}")

        # Check for common defacement phrases
        for phrase in self.defacement_phrases:
            if phrase in text_lower:
                reasons.append(f"Defacement phrase found: '{phrase}'")

        return reasons

    def detect_patterns(self, text_content: str) -> List[str]:
        """Checks for suspicious HTML/JavaScript patterns."""
        reasons = []

        # Check configured patterns
        for pattern in self.pattern_list:
            if pattern.search(text_content):
                reasons.append(f"Suspicious pattern detected: {pattern.pattern}")

        # Check for suspicious script content
        for script in self.suspicious_scripts:
            if script in text_content:
                reasons.append(f"Suspicious script content: '{script}'")

        # Enhanced obfuscated JavaScript detection
        obfuscation_reasons = self.detect_obfuscated_javascript(text_content)
        reasons.extend(obfuscation_reasons)

        # Check for suspicious redirects
        redirect_reasons = self.detect_suspicious_redirects(text_content)
        reasons.extend(redirect_reasons)

        return reasons

    def detect_obfuscated_javascript(self, text_content: str) -> List[str]:
        """
        Detects obfuscated JavaScript patterns commonly used in defacements.

        This method identifies various obfuscation techniques including:
        - eval-based obfuscation
        - String manipulation obfuscation
        - Character encoding obfuscation
        - Array-based obfuscation
        """
        reasons = []

        # Common obfuscation patterns
        obfuscation_patterns = [
            # Dean Edwards packer style (like the sample)
            r'eval\s*\(\s*function\s*\([p,a,c,k,e,d]+\)',
            r'function\s*\([p,a,c,k,e,d]+\)',
            r'\.split\s*\(\s*[\"\\]\|[\"\\]\s*\)',
            r'String\.fromCharCode\s*\(',
            r'toString\s*\(\s*36\s*\)',
            r'parseInt\s*\([^,]+,\s*[0-9]+\s*\)',
            r'while\s*\(\s*[a-z]--\s*\)',
            r'new\s+RegExp\s*\(\s*[\"\\]\\\\b[\"\\]',
            r'\\\\b\+\w+\+\\\\b',
            r'replace\s*\(\s*new\s+RegExp.*?\,\s*["\'][^"\']*["\']\s*\)',

            # Common obfuscation indicators
            r'\\[xu][0-9a-fA-F]{2,4}',  # Hex/Unicode escapes
            r'[\"\\][0-9]+[\"\\]\s*\.\s*split\s*\(',  # Number-based splits
            r'\[\s*["\'][^"\']*["\']\s*\]\s*\.\s*join\s*\(',  # Array join obfuscation
            r'\\d+\s*\+\s*["\'][^"\']*["\']',  # String concatenation with numbers

            # High entropy strings (often obfuscated)
            r'[\"\\][a-zA-Z0-9+/]{50,}={0,2}[\"\\]',  # Base64-like strings

            # Suspicious variable names in obfuscation
            r'\b(?:_0x[a-f0-9]+|_[a-f0-9]{4,}|\\$[a-f0-9]+)\b',

            # eval with complex expressions
            r'eval\s*\(\s*[^)]*\+\s*[^)]*\+\s*[^)]*\s*\)',
            r'eval\s*\(\s*String\s*\.\s*fromCharCode\s*\(',
        ]

        for pattern in obfuscation_patterns:
            matches = re.findall(pattern, text_content, re.IGNORECASE | re.MULTILINE)
            if matches:
                reasons.append(f"Obfuscation pattern detected: {pattern[:50]}...")

        # Check for high entropy in script content
        high_entropy_scripts = self._detect_high_entropy_content(text_content)
        reasons.extend(high_entropy_scripts)

        # Check for suspicious encoded content
        encoded_content = self._detect_suspicious_encoding(text_content)
        reasons.extend(encoded_content)

        return reasons

    def detect_suspicious_redirects(self, text_content: str) -> List[str]:
        """
        Detects suspicious redirect mechanisms commonly used in defacements.

        This method identifies various redirect techniques including:
        - window.location manipulation
        - document.location changes
        - meta refresh tags
        - iframe redirects
        """
        reasons = []

        # Redirect patterns
        redirect_patterns = [
            # Direct location changes
            r'window\.location\s*=\s*["\'][^"\']*["\']',
            r'window\.location\.href\s*=\s*["\'][^"\']*["\']',
            r'document\.location\s*=\s*["\'][^"\']*["\']',
            r'document\.location\.href\s*=\s*["\'][^"\']*["\']',
            r'location\.replace\s*\(',
            r'location\.assign\s*\(',

            # Meta refresh tags
            r'<meta[^>]*http-equiv\s*=\s*["\']refresh["\'][^>]*url\s*=\s*',
            r'<meta[^>]*content\s*=\s*["\'][^"\']*url\s*=\s*',

            # Iframe redirects
            r'<iframe[^>]*src\s*=\s*["\'][^"\']*["\'][^>]*display\s*:\s*none',
            r'<iframe[^>]*style\s*=\s*["\'][^"\']*visibility\s*:\s*hidden',

            # Suspicious timing-based redirects
            r'setTimeout\s*\(\s*[^,]*,\s*[0-9]{1,4}\s*\)',
            r'setInterval\s*\(\s*[^,]*,\s*[0-9]{1,4}\s*\)',

            # onload redirects (like in the sample)
            r'window\.onload\s*=\s*function\s*\([^)]*\)\s*\{[^}]*location',
            r'onload\s*=\s*["\'][^"\']*location[^"\']*["\']',
            r'body\.onload\s*=\s*[^;]*location',
        ]

        for pattern in redirect_patterns:
            matches = re.findall(pattern, text_content, re.IGNORECASE | re.MULTILINE)
            if matches:
                # Check if redirect points to suspicious domains
                for match in matches:
                    if self._is_suspicious_redirect(match):
                        reasons.append(f"Suspicious redirect detected: {pattern[:50]}...")

        # Check for location manipulation in scripts
        script_tags = re.findall(r'<script[^>]*>(.*?)</script>', text_content, re.DOTALL | re.IGNORECASE)
        for script in script_tags:
            if 'location' in script.lower() and any(word in script.lower() for word in ['http', 'www', '.com', '.org', '.net']):
                reasons.append("Location manipulation detected in script tag")

        return reasons

    def _detect_high_entropy_content(self, text_content: str) -> List[str]:
        """
        Detects high entropy content that is often indicative of obfuscation.
        """
        reasons = []

        # Extract strings from content
        strings = re.findall(r'["\']([^"\']{20,})["\']', text_content)

        for string in strings:
            # Calculate Shannon entropy
            entropy = self._calculate_entropy(string)
            if entropy > 4.5:  # High entropy threshold
                reasons.append(f"High entropy string detected (entropy: {entropy:.2f})")

        return reasons

    def _detect_suspicious_encoding(self, text_content: str) -> List[str]:
        """
        Detects suspicious encoding patterns.
        """
        reasons = []

        # Base64 patterns
        base64_patterns = [
            r'[A-Za-z0-9+/]{50,}={0,2}',
            r'data:(?:text|application)\/[^;]+;base64,',
        ]

        for pattern in base64_patterns:
            if re.search(pattern, text_content):
                reasons.append(f"Base64 encoding pattern detected: {pattern[:30]}...")

        # Hex encoding patterns
        hex_patterns = [
            r'\\x[0-9a-fA-F]{2}',
            r'%[0-9a-fA-F]{2}',
            r'&#x[0-9a-fA-F]+;',
        ]

        for pattern in hex_patterns:
            matches = re.findall(pattern, text_content)
            if len(matches) > 5:  # Multiple hex encodings
                reasons.append(f"Multiple hex encodings detected: {len(matches)} occurrences")

        return reasons

    def _is_suspicious_redirect(self, redirect_match: str) -> bool:
        """
        Determines if a redirect is suspicious based on the target URL.
        """
        suspicious_indicators = [
            'happynewyear2',
            'tinyurl',
            'bit.ly',
            'goo.gl',
            't.co',
            'redirect',
            'bounce',
            'track',
            'count',
            'analytics',
            'stats',
            'pixel',
        ]

        redirect_lower = redirect_match.lower()
        return any(indicator in redirect_lower for indicator in suspicious_indicators)

    def _calculate_entropy(self, string: str) -> float:
        """
        Calculates Shannon entropy of a string.
        """
        import math
        from collections import Counter

        if not string:
            return 0.0

        counter = Counter(string)
        length = len(string)
        entropy = 0.0

        for count in counter.values():
            probability = count / length
            entropy -= probability * math.log2(probability)

        return entropy

    def detect_structural_changes(
        self, old_content: str, new_content: str
    ) -> List[str]:
        """Detects significant structural changes in HTML."""
        reasons = []

        # Count tags
        def count_tags(content):
            import re

            return len(re.findall(r"<[^>]+>", content))

        old_tag_count = count_tags(old_content)
        new_tag_count = count_tags(new_content)

        # Significant reduction in HTML tags might indicate defacement
        if old_tag_count > 0:
            tag_ratio = new_tag_count / old_tag_count
            if tag_ratio < self.config.HTML_STRUCTURE_REDUCTION_THRESHOLD:
                reasons.append(f"Significant HTML structure reduction: {tag_ratio:.1%}")

        # Check for removal of common elements
        removed_elements = []

        for element in self.common_html_elements:
            if element in old_content and element not in new_content:
                removed_elements.append(element)

        if removed_elements:
            reasons.append(f"Common elements removed: {', '.join(removed_elements)}")

        return reasons

    def detect_image(self, image_bytes: bytes) -> List[str]:
        """
        Basic image analysis for suspicious content.
        """
        reasons = []

        try:
            # Open the image
            img = Image.open(io.BytesIO(image_bytes))

            # Check if image is extremely dark (common in defacements)
            img_gray = img.convert("L")
            pixels = list(img_gray.getdata())
            avg_brightness = sum(pixels) / len(pixels)

            if avg_brightness < self.config.DARK_IMAGE_THRESHOLD:
                reasons.append(
                    f"Very dark image detected (avg brightness: {avg_brightness:.1f})"
                )

            # Check if image is extremely light
            if avg_brightness > self.config.BRIGHT_IMAGE_THRESHOLD:
                reasons.append(
                    f"Very bright image detected (avg brightness: {avg_brightness:.1f})"
                )

            # Check for very uniform color (might indicate simple defacement)
            unique_colors = len(set(pixels))
            total_pixels = len(pixels)
            color_diversity = unique_colors / total_pixels

            if color_diversity < self.config.COLOR_DIVERSITY_THRESHOLD:
                reasons.append(f"Low color diversity detected: {color_diversity:.2%}")

        except Exception as e:
            self.logger.error(f"Image analysis failed: {e}")

        return reasons

    def analyze_change_severity(
        self, old_content: str, new_content: str
    ) -> Dict[str, Any]:
        """
        Analyze the severity of changes between old and new content.

        Args:
            old_content: Previous HTML content
            new_content: Current HTML content

        Returns:
            Dictionary containing severity analysis metrics
        """
        if not old_content:
            return {
                "severity": self.config.SEVERITY_LEVELS["HIGH"],
                "reason": "New content with no previous baseline",
                "change_percentage": 100.0,
            }

        # Calculate similarity using difflib
        import difflib

        similarity = difflib.SequenceMatcher(None, old_content, new_content).ratio()
        change_percentage = (1 - similarity) * 100

        # Determine severity based on configuration thresholds
        if change_percentage > self.config.SEVERITY_CRITICAL_THRESHOLD:
            severity = self.config.SEVERITY_LEVELS["CRITICAL"]
        elif change_percentage > self.config.SEVERITY_HIGH_THRESHOLD:
            severity = self.config.SEVERITY_LEVELS["HIGH"]
        elif change_percentage > self.config.SEVERITY_MEDIUM_THRESHOLD:
            severity = self.config.SEVERITY_LEVELS["MEDIUM"]
        else:
            severity = self.config.SEVERITY_LEVELS["LOW"]

        return {
            "severity": severity,
            "change_percentage": change_percentage,
            "similarity_ratio": similarity,
        }
