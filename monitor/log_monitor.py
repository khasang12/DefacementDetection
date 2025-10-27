import re
import time
import os
import urllib.parse
from datetime import datetime
from threading import Thread
from typing import List

# Patterns to check log body
PATTERNS = {
    "SQL Injection": [
        r"union\s+select",
        r"\b1\s*=\s*1\b",
        r"\bor\s+1\s*=\s*1\b",
        r"sleep\(\s*\d+\s*\)",
        r"benchmark\(",
        r"(--|#)\s*$",
        r"(?i)'?\s*or\s*'?\d+'?\s*=\s*'?\d+'?",
        r"(?i)(?:'|%27).{0,20}(?:or|OR|Or).{0,20}(?:'|%27)",
    ],
    "Command Injection": [
        r"`[^`]+`",
        r"\$\([^)]*\)",
        r"(?:%3B|;)[\s+%20]*?(?:echo|cat|ls|whoami|id|wget|curl|nc|netcat|bash|sh|rm|chmod|chown)\b",
        r"(?:%7C|\|).{0,60}\b(?:nc|netcat|bash|sh|curl|wget)\b",
        r"(?:%26|&&|\|\|)[\s+%20]*?(?:echo|whoami|id|bash|sh)\b",
        r"(?:%60)",
        r"\b\d{1,3}(?:\.\d{1,3}){3}\s*(?:%3B|;)\s*(?:whoami|id|echo|ls|cat|wget|curl|nc|netcat|bash|sh)\b",
        r"(?:%3B|;)[\s%20]*(?:whoami|id|echo|ls|cat|wget|curl|nc|netcat)\b",
    ],
    "XSS": [
        r"<script\b",
        r"javascript:",
        r"onerror\s*=",
        r"onload\s*=",
        r"document\.cookie",
        r"eval\(",
    ],
    "Path Traversal": [
        r"\.\./",
        r"\.\.\\",
        r"/etc/passwd",
        r"boot.ini",
        r"windows\\win.ini",
    ],
}

# compile
COMPILED = {k: [re.compile(p, re.IGNORECASE) for p in v] for k, v in PATTERNS.items()}


def print_attack(attack_type, url, param=None, value=None, pattern=None):
    now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    print(f"\n[{now}] TẤN CÔNG: {attack_type}")
    print(f"   URL: {url}")
    if param:
        print(f"   param: {param} = {value!r}")
    elif value:
        print(f"   value: {value!r}")
    if pattern:
        print(f"   matched pattern: {pattern.pattern}\n")


def extract_request_from_log_line(line):
    try:
        parts = line.split('"')
        if len(parts) < 2:
            return None, None, None
        request_part = parts[1].strip()
        if not request_part:
            return None, None, None
        req_tokens = request_part.split()
        if len(req_tokens) < 2:
            return None, None, None
        method = req_tokens[0]
        url = req_tokens[1]
        referer = (
            parts[3].strip() if len(parts) >= 4 and parts[3].strip() != "-" else None
        )
        return method, url, referer
    except Exception:
        return None, None, None


def check_on_path(path, url):
    for attack_type in ("XSS", "Path Traversal"):
        for regex in COMPILED[attack_type]:
            if regex.search(path):
                print_attack(attack_type, url, value=path, pattern=regex)
                return attack_type
    return None


def check_on_params(qs_dict, url, debug=False):
    for key, values in qs_dict.items():
        for raw_val in values:
            val = urllib.parse.unquote_plus(raw_val).strip()
            if debug:
                print(f"DEBUG: param {key} = {val!r}")
            for attack_type in ("SQL Injection", "Command Injection"):
                for regex in COMPILED[attack_type]:
                    if regex.search(val):
                        print_attack(
                            attack_type, url, param=key, value=val, pattern=regex
                        )
                        return attack_type
            for attack_type in ("XSS", "Path Traversal"):
                for regex in COMPILED[attack_type]:
                    if regex.search(val):
                        print_attack(
                            attack_type, url, param=key, value=val, pattern=regex
                        )
                        return attack_type
    return None


def check_attack(line, debug=False):
    method, url, referer = extract_request_from_log_line(line)
    if not method or not url:
        return

    parsed = urllib.parse.urlparse(url)
    path = urllib.parse.unquote(parsed.path or "")
    qs = urllib.parse.parse_qs(parsed.query, keep_blank_values=True)

    if debug:
        print(f"DEBUG: {method=} {url=} {referer=}")
        print(f"DEBUG: path={path!r}, qs={qs!r}")

    if check_on_path(path, url):
        return
    if check_on_params(qs, url, debug=debug):
        return

    if referer:
        try:
            ref_parsed = urllib.parse.urlparse(referer)
            ref_path = urllib.parse.unquote(ref_parsed.path or "")
            ref_qs = urllib.parse.parse_qs(ref_parsed.query, keep_blank_values=True)
            if check_on_path(ref_path, referer):
                return
            if check_on_params(ref_qs, referer, debug=debug):
                return
        except Exception:
            pass

    full_decoded = urllib.parse.unquote_plus(
        parsed.path + ("?" + parsed.query if parsed.query else "")
    )
    for attack_type, regexes in COMPILED.items():
        for regex in regexes:
            if regex.search(full_decoded):
                print_attack(attack_type, url, value=full_decoded, pattern=regex)
                return


def process_post_log_line(line, debug=False):
    for attack_type, regexes in COMPILED.items():
        for regex in regexes:
            if regex.search(line):
                print_attack(attack_type, "(POST_BODY)", value=line, pattern=regex)
                return


def tail_file(filepath, callback, poll_interval=0.5, debug=False):
    last_size = 0
    file = None
    while True:
        try:
            if not os.path.exists(filepath):
                if debug:
                    print(f"Waiting for log file: {filepath}")
                time.sleep(1)
                continue

            if file is None:
                file = open(filepath, "r", encoding="utf-8", errors="ignore")
                file.seek(0, os.SEEK_END)
                last_size = os.path.getsize(filepath)

            line = file.readline()
            if not line:
                current_size = os.path.getsize(filepath)
                if current_size < last_size:
                    try:
                        file.close()
                    except Exception:
                        pass
                    file = None
                    last_size = 0
                    if debug:
                        print("Detected log rotation/truncate, reopening file...")
                    time.sleep(0.5)
                    continue
                last_size = current_size
                time.sleep(poll_interval)
                continue

            callback(line.rstrip("\n"))
        except KeyboardInterrupt:
            if file:
                try:
                    file.close()
                except Exception:
                    pass
            break
        except Exception as e:
            if debug:
                print(f"Error in tail_file: {e}")
            time.sleep(1)
            if file:
                try:
                    file.close()
                except Exception:
                    pass
                file = None


def start_log_monitor(
    access_log_path: str = "logs/access.log",
    post_log_path: str = "logs/access_with_body.log",
    poll_interval: float = 0.5,
    debug: bool = False,
) -> List[Thread]:
    """
    Start threads to monitor access_log and post_log.
    Returns list of Thread objects (daemon).
    """
    # Ensure post_log exists
    try:
        open(post_log_path, "a").close()
    except Exception:
        pass

    t1 = Thread(
        target=tail_file,
        args=(
            access_log_path,
            lambda l: check_attack(l, debug=debug),
            poll_interval,
            debug,
        ),
        daemon=True,
    )
    t2 = Thread(
        target=tail_file,
        args=(
            post_log_path,
            lambda l: process_post_log_line(l, debug=debug),
            poll_interval,
            debug,
        ),
        daemon=True,
    )

    t1.start()
    t2.start()

    if debug:
        print(f"Started log monitor threads for {access_log_path} and {post_log_path}")
    return [t1, t2]
