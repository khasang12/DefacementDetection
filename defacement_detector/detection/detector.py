"""
Defacement detection module for analyzing content and images.

This module implements security-focused detection heuristics to identify
potential website defacement attempts through text and image analysis.
"""

import math
import re
from collections import Counter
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
        self.config = config or get_config()
        self.logger = get_logger("detector")

    def detect(
        self,
        new_text_content: str,
        new_screenshot_bytes: bytes,
        old_text_content: Optional[str] = None,
        watch_uuid: Optional[str] = None,
        watch_url: Optional[str] = None,
    ) -> Tuple[bool, List[str]]:
        """
        Runs all detection heuristics.
        Returns: (is_defaced, detection_reasons)
        """
        self.logger.info(f"Analyzing content for defacement - Watch: {watch_uuid or 'unknown'}")
        detection_reasons = []

        # Run all detection modules in sequence
        detection_modules = [
            ("Text Analysis", lambda: self.detect_text(new_text_content, old_text_content)),
            ("Pattern Analysis", lambda: self.detect_patterns(new_text_content)),
        ]

        # Only run structural changes if old content is available
        if old_text_content:
            detection_modules.append(
                ("Structural Changes", lambda: self.detect_structural_changes(old_text_content, new_text_content))
            )

        # Execute each detection module
        for module_name, detection_func in detection_modules:
            try:
                self.logger.info(f"Running detection module: {module_name}...")
                module_reasons = detection_func()
                if module_reasons:
                    detection_reasons.extend(module_reasons)
                    self.logger.info(f"{module_name} detected: {module_reasons}")
            except Exception as e:
                self.logger.error(f"Error in {module_name} detection: {e}")

        is_defaced = len(detection_reasons) > 0

        if is_defaced:
            self.logger.critical(f"DEFACEMENT DETECTED - Watch: {watch_uuid or 'unknown'} - Reasons: {detection_reasons}")
            if watch_uuid and watch_url:
                log_defacement_alert(watch_uuid, watch_url, detection_reasons, "medium")
        else:
            self.logger.info(f"No defacement detected - Watch: {watch_uuid or 'unknown'}")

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
        
        # Enhanced Vietnamese gambling detection
        vietnamese_gambling_reasons = self._detect_vietnamese_gambling_content(text_content)
        reasons.extend(vietnamese_gambling_reasons)

        # Check for common defacement phrases
        for phrase in self.defacement_phrases:
            if phrase in text_lower:
                reasons.append(f"Defacement phrase found: '{phrase}'")

        # Additional text analysis
        text_analysis_reasons = self._advanced_text_analysis(text_content)
        reasons.extend(text_analysis_reasons)

        return reasons

    def _detect_vietnamese_gambling_content(self, text_content: str) -> List[str]:
        """Detect Vietnamese gambling content patterns."""
        reasons = []
        text_lower = text_content.lower()
        self.logger.info("Analyzing for Vietnamese gambling content patterns...")
        
        # Vietnamese gambling patterns (already in config but checking for combinations)
        vietnamese_gambling_indicators = [
            r'game[-_\s]*bài',  # Matches game-bài, game bài, game_bài
            r'cược[-_\s]*trực[-_\s]*tuyến',
            r'nhà[-_\s]*cái[-_\s]*uy[-_\s]*tín',
            r'casino[-_\s]*trực[-_\s]*tuyến',
            r'live[-_\s]*casino',
            r'xì[-_\s]*dách',  # Matches xì dách, xì_dách, xì-dách
            r'xì[-_\s]*dzach',
            r'tài[-_\s]*xỉu',
            r'xóc[-_\s]*đĩa',
            r'nổ[-_\s]*hũ',
            r'quay[-_\s]*hũ',
            r'lô[-_\s]*đề',
            r'vietlott|mega[-_\s]*6/45|max[-_\s]*4d|power[-_\s]*6/55',
        ]
        
        # Check for each pattern and add reasons
        for pattern in vietnamese_gambling_indicators:
            matches = re.findall(pattern, text_lower, re.IGNORECASE)
            if matches:
                reasons.append(f"Vietnamese gambling pattern detected: {pattern} (found {len(matches)} occurrences)")
        
        # Check for combinations of keywords that might indicate gambling sites
        gambling_combinations = [
            ('game', 'bài'),
            ('cược', 'trực tuyến'),
            ('nhà cái', 'uy tín'),
            ('casino', 'trực tuyến'),
            ('đăng ký', 'cược'),
            ('tỷ lệ', 'cược'),
            ('game bài', 'đổi thưởng'),
            ('casino', 'online'),
            ('đánh', 'bài'),
            ('đánh', 'bạc'),
            ('game', 'đổi thưởng'),
        ]
        
        for word1, word2 in gambling_combinations:
            if word1 in text_lower and word2 in text_lower:
                # Check if they appear close to each other in the text
                if self._are_words_close(text_lower, word1, word2, max_distance=100):
                    reasons.append(f"Vietnamese gambling combination detected: '{word1}' and '{word2}' found together")
        
        # Check for gambling-related phone numbers or bank accounts in context
        # These are often added in defacement attacks
        phone_patterns = [
            r'(?:tel|phone|sdt|điện thoại)[:\s]*[0-9\s\-\+]{10,}',
            r'[0-9\s\-\+]{10,}.*(?:cược|game|gửi|chuyển|bank)',
            r'(?:stk|số tài khoản|tài khoản bank|ngân hàng)[:\s]*[0-9\s\-\+]{6,}',
        ]
        
        for pattern in phone_patterns:
            matches = re.findall(pattern, text_lower, re.IGNORECASE)
            if matches:
                reasons.append(f"Vietnamese gambling contact pattern detected: {pattern} (found {len(matches)} occurrences)")
        
        return reasons

    def _are_words_close(self, text: str, word1: str, word2: str, max_distance: int = 50) -> bool:
        """Check if two words appear within max_distance characters of each other."""
        # Find all positions of word1
        pos1 = [m.start() for m in re.finditer(re.escape(word1), text)]
        pos2 = [m.start() for m in re.finditer(re.escape(word2), text)]
        
        for p1 in pos1:
            for p2 in pos2:
                if abs(p1 - p2) <= max_distance:
                    return True
        return False

    def _advanced_text_analysis(self, text_content: str) -> List[str]:
        """Perform advanced text analysis for defacement detection."""
        reasons = []
        self.logger.info("Performing advanced text analysis...")
        # Check for excessive special characters (common in defacements)
        special_char_ratio = self._calculate_special_character_ratio(text_content)
        if special_char_ratio > 0.3:  # More than 30% special characters
            reasons.append(f"High special character ratio: {special_char_ratio:.1%}")

        # Check for suspicious character patterns
        suspicious_patterns = self._find_suspicious_character_patterns(text_content)
        reasons.extend(suspicious_patterns)

        # Check for excessive repetition
        repetition_reasons = self._check_text_repetition(text_content)
        reasons.extend(repetition_reasons)

        # Enhanced Vietnamese content analysis
        vietnamese_content_reasons = self._analyze_vietnamese_content(text_content)
        reasons.extend(vietnamese_content_reasons)

        return reasons

    def _detect_vietnamese_gambling_patterns(self, text_content: str) -> List[str]:
        """Detect sophisticated Vietnamese gambling patterns that may be missed by basic keyword matching."""
        reasons = []
        text_lower = text_content.lower()
        
        # Advanced patterns for Vietnamese gambling that use special characters to avoid detection
        advanced_vn_patterns = [
            # Patterns that use special characters to avoid keyword detection
            r'g[4@áàảãạâấầẩẫậăắằẳẵặ]m[-_\s]*b[4@áàảãạâấầẩẫậăắằẳẵặ]i',  # game bài with special chars
            r'c[4@áàảãạâấầẩẫậăắằẳẵặ] c[4@áàảãạâấầẩẫậăắằẳẵặ][-\s]*tr[4@áàảãạâấầẩẫậăắằẳẵặ]c[-_\s]*tuy[4@áàảãạâấầẩẫậăắằẳẵặ]n',  # cược trực tuyến
            r'n[4@áàảãạâấầẩẫậăắằẳẵặ] c[4@áàảãạâấầẩẫậăắằẳẵặ]i[-_\s]*uy[-_\s]*t[i1íìỉĩị][4@áàảãạâấầẩẫậăắằẳẵặ]',  # nhà cái uy tín
            r't[4@áàảãạâấầẩẫậăắằẳẵặ]i[-_\s]*x[7]u',  # tài xỉu
            r'x[0]c[-_\s]*d[9]',  # xóc đĩa
            r'n[7] h[7]',  # nổ hũ
            r'qu[4@áàảãạâấầẩẫậăắằẳẵặ]y[-_\s]*h[7]',  # quay hũ
            r'l[0] d[8]',  # lô đề
        ]
        
        for pattern in advanced_vn_patterns:
            matches = re.findall(pattern, text_lower, re.IGNORECASE | re.IGNORECASE)
            if matches:
                reasons.append(f"Advanced Vietnamese gambling pattern detected: {pattern} (found {len(matches)} occurrences)")
        
        # Suspicious gambling link patterns
        gambling_link_patterns = [
            # Suspicious gambling links with Vietnamese terms
            r'<a[^>]+>([^<]*)(?:game|cược|casino|bet|nổ|hũ|slot|xèng|đánh)[-_\s\w]*([^<]*)</a>',
            # Links with Vietnamese gambling terms in URL
            r'<a[^>]+href=["\'][^"\']*(?:game|cược|casino|bet|nổ|hũ|slot|xèng|đánh)[^"\']*["\'][^>]*>',
            # Button links to gambling sites
            r'<(?:button|input|div)[^>]*(?:onclick|href|src)=["\'][^"\']*'
            r'(?:[^\s]*\.(?:vn|com|net)/)'
            r'(?:[^\s]*)(?:game|cược|casino|bet|nổ|hũ|slot)[^\s]*["\'][^>]*>',
        ]
        
        for pattern in gambling_link_patterns:
            matches = re.findall(pattern, text_content, re.IGNORECASE)
            if matches:
                reasons.append(f"Suspicious Vietnamese gambling link pattern: {len(matches)} matches found")
        
        # Check for iframes or objects loading Vietnamese gambling content
        embed_patterns = [
            r'<iframe[^>]*src\s*=\s*["\'][^"\']*(?:game|cược|casino|bet|nổ|hũ|slot|vn)[^"\']*["\'][^>]*>',
            r'<object[^>]*data\s*=\s*["\'][^"\']*(?:game|cược|casino|bet|nổ|hũ|slot|vn)[^"\']*["\'][^>]*>',
            r'<embed[^>]*src\s*=\s*["\'][^"\']*(?:game|cược|casino|bet|nổ|hũ|slot|vn)[^"\']*["\'][^>]*>',
        ]
        
        for pattern in embed_patterns:
            matches = re.findall(pattern, text_content, re.IGNORECASE)
            if matches:
                reasons.append(f"Embedded Vietnamese gambling content detected: {len(matches)} embedded elements")
        
        return reasons

    def _analyze_vietnamese_content(self, text_content: str) -> List[str]:
        """Analyze Vietnamese-specific content patterns that might indicate defacement."""
        reasons = []
        text_lower = text_content.lower()
        self.logger.info("Analyzing Vietnamese-specific content patterns...")
        return reasons

    def _calculate_special_character_ratio(self, text: str) -> float:
        """Calculate ratio of special characters to total characters."""
        import string
        text_chars = len(text)
        if text_chars == 0:
            return 0.0

        special_chars = sum(1 for char in text if char in string.punctuation + " ")
        return special_chars / text_chars

    def _find_suspicious_character_patterns(self, text: str) -> List[str]:
        """Find suspicious character patterns."""
        reasons = []
        self.logger.info("Checking for suspicious character patterns...")
        # Check for long sequences of repeated characters
        repeated_char_pattern = r'(.)\1{10,}'  # 10+ repeated characters
        if re.search(repeated_char_pattern, text):
            match = re.search(repeated_char_pattern, text)
            reasons.append(f"Suspicious character repetition: {match.group()}")

        # Check for base64-like patterns
        base64_like_pattern = r'[A-Za-z0-9+/]{20,}={0,2}'
        matches = re.findall(base64_like_pattern, text)
        if matches:
            reasons.append(f"Potential base64-like content found: {len(matches)} matches")

        return reasons

    def _check_text_repetition(self, text: str) -> List[str]:
        """Check for text repetition that might indicate defacement."""
        self.logger.info("Checking for text repetition...")
        reasons = []

        # Find repeated phrases or sentences
        sentences = re.split(r'[.!?]+', text)
        sentence_counts = Counter([s.strip() for s in sentences if s.strip()])
        
        repeated_sentences = [sentence for sentence, count in sentence_counts.items() if count > 3]
        if repeated_sentences:
            reasons.append(f"Repeated sentences detected: {len(repeated_sentences)} patterns")

        # Check for repeated word patterns (more than 5 occurrences might be suspicious)
        words = [w.lower() for w in re.findall(r'\b\w+\b', text)]
        word_counts = Counter(words)
        
        repeated_words = [word for word, count in word_counts.items() if count > 10 and len(word) > 3]
        if repeated_words:
            reasons.append(f"Suspicious word repetition: {', '.join(repeated_words[:5])}")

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

        # Enhanced Vietnamese gambling pattern detection
        vietnamese_gambling_reasons = self._detect_vietnamese_gambling_patterns(text_content)
        reasons.extend(vietnamese_gambling_reasons)

        return reasons

    def _normalize_content(self, text_content: str) -> str:
        """
        Normalize content for more consistent analysis.
        Removes extra whitespace and normalizes encoding issues.
        """
        # Remove extra whitespace
        normalized = re.sub(r'\s+', ' ', text_content)
        # Remove comments (may reveal hidden content)
        normalized = re.sub(r'<!--.*?-->', '', normalized, flags=re.DOTALL)
        return normalized.strip()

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

        # Count HTML tags for basic structural analysis
        old_tag_count = self._count_html_tags(old_content)
        new_tag_count = self._count_html_tags(new_content)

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

        # Analyze structural similarity using tags distribution
        structural_changes = self._analyze_structural_similarity(old_content, new_content)
        reasons.extend(structural_changes)

        return reasons

    def _count_html_tags(self, content: str) -> int:
        """Count HTML tags in content."""
        return len(re.findall(r"<[^>]+>", content))

    def _analyze_structural_similarity(self, old_content: str, new_content: str) -> List[str]:
        """Analyze structural similarity between two HTML contents."""
        reasons = []

        # Analyze distribution of tag types
        old_tag_distribution = self._get_tag_distribution(old_content)
        new_tag_distribution = self._get_tag_distribution(new_content)

        # Calculate structural differences
        if old_tag_distribution and new_tag_distribution:
            similarity_score = self._calculate_tag_distribution_similarity(
                old_tag_distribution, new_tag_distribution
            )
            
            if similarity_score < self.config.HTML_STRUCTURE_REDUCTION_THRESHOLD:
                reasons.append(f"Structural layout change detected: {similarity_score:.1%} similarity")

        # Check for complete layout change
        old_layout_elements = self._extract_layout_elements(old_content)
        new_layout_elements = self._extract_layout_elements(new_content)
        
        if old_layout_elements and new_layout_elements:
            layout_similarity = len(set(old_layout_elements) & set(new_layout_elements)) / len(set(old_layout_elements))
            
            if layout_similarity < self.config.HTML_STRUCTURE_REDUCTION_THRESHOLD:
                reasons.append(f"Significant layout element change: {layout_similarity:.1%} similarity")

        return reasons

    def _get_tag_distribution(self, content: str) -> Dict[str, int]:
        """Extract distribution of HTML tags."""
        tags = re.findall(r"<(\w+)", content.lower())
        return Counter(tags)

    def _calculate_tag_distribution_similarity(self, dist1: Dict[str, int], dist2: Dict[str, int]) -> float:
        """Calculate similarity between two tag distributions."""
        all_tags = set(dist1.keys()) | set(dist2.keys())
        if not all_tags:
            return 1.0

        total_diff = 0
        total_tags = sum(dist1.values()) + sum(dist2.values())
        
        for tag in all_tags:
            count1 = dist1.get(tag, 0)
            count2 = dist2.get(tag, 0)
            total_diff += abs(count1 - count2)
        
        return 1.0 - (total_diff / total_tags if total_tags > 0 else 0)

    def _extract_layout_elements(self, content: str) -> List[str]:
        """Extract layout-related HTML elements."""
        layout_tags = [
            'div', 'section', 'header', 'footer', 'nav', 'main', 'aside', 
            'article', 'table', 'tr', 'td', 'th', 'ul', 'ol', 'li'
        ]
        layout_elements = []
        
        for tag in layout_tags:
            matches = re.findall(rf"<{tag}[^>]*>", content.lower())
            layout_elements.extend([f"{tag}:{match}" for match in matches])
        
        return layout_elements
        """
        Perform more advanced image analysis for defacement detection.
        """
        reasons = []
        
        # Analyze image dimensions - extremely small or large images might be suspicious
        width, height = img.size
        total_pixels = width * height
        
        if total_pixels < 100:  # Too small for normal content
            reasons.append(f"Extremely small image: {width}x{height}")
        
        if total_pixels > 10000000:  # Too large (10MP)
            reasons.append(f"Extremely large image: {width}x{height}")
        
        # Check for single color images (common in defacements)
        # But only flag if it's a large area, not just small icons
        if img.mode in ('RGB', 'RGBA'):
            pixels = list(img.getdata())
            if len(pixels) > 10000:  # Only check if image is significantly large (>100x100px)
                # If all pixels are the same color
                first_pixel = pixels[0]
                is_single_color = all(pixel == first_pixel for pixel in pixels[:5000])  # Check up to first 5000 pixels
                if is_single_color and len(set(pixels)) == 1:  # Actually all same color
                    reasons.append("Image is solid color, potentially defacement")
        
        # Check aspect ratio - extremely wide or tall images might be suspicious
        aspect_ratio = width / height if height > 0 else float('inf')
        if aspect_ratio > 10 or aspect_ratio < 0.1:  # Very extreme aspect ratios
            reasons.append(f"Extreme aspect ratio detected: {aspect_ratio:.2f}")
        
        # Check image format consistency
        if img.format not in ['JPEG', 'PNG', 'GIF']:
            reasons.append(f"Unusual image format: {img.format}")
        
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
