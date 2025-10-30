# network_monitor.py
import json
import os
import time
import ssl
import socket
import hashlib
import requests
from urllib.parse import urlparse
from logger import logger

# try to use existing alerter if available
try:
    from alerter import Alerter
    alerter = Alerter()
except Exception:
    alerter = None

BASELINE_DIR = os.getenv("BASELINE_DIR", "baselines")
os.makedirs(BASELINE_DIR, exist_ok=True)


def save_network_baseline(url_id: str, baseline: dict):
    path = os.path.join(BASELINE_DIR, f"{url_id}_network.json")
    try:
        with open(path, "w", encoding="utf-8") as f:
            json.dump(baseline, f, indent=2)
        logger.info(f"Saved network baseline for {url_id} -> {path}")
        return path
    except Exception as e:
        logger.error(f"Failed to save network baseline for {url_id}: {e}")
        return None


def load_network_baseline(url_id: str) -> dict:
    path = os.path.join(BASELINE_DIR, f"{url_id}_network.json")
    if not os.path.exists(path):
        return {}
    try:
        with open(path, "r", encoding="utf-8") as f:
            return json.load(f)
    except Exception as e:
        logger.error(f"Failed to load network baseline for {url_id}: {e}")
        return {}


def get_tls_fingerprint(hostname: str, port: int = 443, timeout: int = 5):
    """Return SHA256 fingerprint (hex) of certificate for hostname:port, or None on failure."""
    try:
        ctx = ssl.create_default_context()
        with socket.create_connection((hostname, port), timeout=timeout) as sock:
            with ctx.wrap_socket(sock, server_hostname=hostname) as ss:
                cert_bin = ss.getpeercert(True)
                return hashlib.sha256(cert_bin).hexdigest()
    except Exception as e:
        logger.debug(f"TLS fingerprint lookup failed for {hostname}:{port}: {e}")
        return None


def fetch_response(url: str, timeout: int = 10, headers: dict = None):
    """
    Perform an HTTP(S) GET and return the Response object or None.
    allow_redirects=True so resp.url is final URL after redirects.
    """
    try:
        resp = requests.get(url, headers=headers or {}, timeout=timeout, allow_redirects=True)
        return resp
    except Exception as e:
        logger.error(f"Network fetch error for {url}: {e}")
        return None


def build_network_snapshot(url: str, headers: dict = None):
    """
    Return snapshot dict containing:
      - orig_host, final_url, final_host, redirect_chain, server_header, status_code, tls_fingerprint, body_sample
    """
    resp = fetch_response(url, headers=headers)
    if not resp:
        logger.error(f"Failed to fetch response for {url}")
        return None

    orig_host = urlparse(resp.request.url).netloc
    final_url = resp.url
    final_host = urlparse(final_url).netloc

    # Build redirect chain entries (use Location header if present in history)
    chain = []
    for h in resp.history:
        loc = h.headers.get("Location") or h.url
        chain.append(loc)
    chain.append(resp.url)

    server_header = resp.headers.get("Server") or ""
    status_code = resp.status_code
    body = resp.text[:20000] if resp.text else ""

    tls_fp = None
    parsed = urlparse(final_url)
    if parsed.scheme == "https":
        host_for_cert = parsed.hostname
        tls_fp = get_tls_fingerprint(host_for_cert, port=parsed.port or 443)

    snapshot = {
        "orig_host": orig_host,
        "final_url": final_url,
        "final_host": final_host,
        "redirect_chain": chain,
        "server_header": server_header,
        "status_code": status_code,
        "tls_fingerprint": tls_fp,
        "body_sample": body
    }
    return snapshot


def create_network_baseline(url_id: str, target_url: str, headers: dict = None):
    """Create and save network baseline for a target URL."""
    snapshot = build_network_snapshot(target_url, headers=headers)
    if not snapshot:
        logger.error(f"Failed to create network baseline for {url_id}")
        return False
    baseline = {
        "target_url": target_url,
        "expected_host": snapshot["orig_host"],
        "final_host": snapshot["final_host"],
        "final_url": snapshot["final_url"],
        "server_header": snapshot["server_header"],
        "status_code": snapshot["status_code"],
        "tls_fingerprint": snapshot["tls_fingerprint"],
        "created_at": time.time()
    }
    save_network_baseline(url_id, baseline)
    return True


def analyze_network(target: dict, headers: dict = None, whitelist_servers: list = None):
    """
    Run network checks for a target:
      target = {"id": url_id, "url": "https://example.com"}
    Returns a dict with keys: error (optional) or reasons (list)
    """
    url_id = target.get("id")
    target_url = target.get("url")
    baseline = load_network_baseline(url_id)
    if not baseline:
        return {"error": f"Network baseline not found for {url_id}"}

    snapshot = build_network_snapshot(target_url, headers=headers)
    if not snapshot:
        return {"error": "Failed to fetch target during network analysis."}

    reasons = []

    # 1) Final host mismatch (client-facing host changed)
    if snapshot["final_host"] != baseline.get("final_host"):
        reasons.append({
            "type": "final_host_mismatch",
            "message": f"Final host differs: baseline={baseline.get('final_host')} current={snapshot['final_host']}",
            "baseline": baseline.get("final_host"),
            "current": snapshot['final_host']
        })

    # 2) Redirect chain contains unexpected host
    expected = baseline.get("final_host") or baseline.get("expected_host")
    for step in snapshot.get("redirect_chain", []):
        try:
            step_host = urlparse(step).netloc
        except Exception:
            step_host = ""
        if step_host and expected and step_host != expected:
            reasons.append({
                "type": "redirect_chain_suspicious",
                "message": f"Redirect step goes to unexpected host {step_host}",
                "step": step
            })
            break

    # 3) Server header changed (sensitivity: check whitelist)
    current_server = snapshot.get("server_header", "")
    baseline_server = baseline.get("server_header", "")
    if baseline_server and current_server and baseline_server != current_server:
        if whitelist_servers and current_server in whitelist_servers:
            logger.info(f"Server header changed but present in whitelist: {current_server}")
        else:
            reasons.append({
                "type": "server_header_changed",
                "message": f"Server header changed: baseline={baseline_server} current={current_server}",
                "baseline": baseline_server,
                "current": current_server
            })

    # 4) TLS fingerprint changed
    baseline_fp = baseline.get("tls_fingerprint")
    current_fp = snapshot.get("tls_fingerprint")
    if baseline_fp and current_fp and baseline_fp != current_fp:
        reasons.append({
            "type": "tls_fingerprint_changed",
            "message": f"TLS certificate fingerprint changed: baseline={baseline_fp} current={current_fp}",
            "baseline": baseline_fp,
            "current": current_fp
        })

    # 5) Unexpected server error
    if snapshot.get("status_code", 200) >= 500:
        reasons.append({"type": "http_5xx", "message": f"Server returned status {snapshot.get('status_code')}"})

    # If any reason, build evidence payload and alert
    if reasons:
        evidence = {
            "snapshot": snapshot,
            "baseline": baseline
        }
        msg = "; ".join([r["message"] for r in reasons])
        # send alert via alerter if available
        if alerter:
            try:
                alerter.alert(url_id, f"Network anomaly: {msg}")
            except Exception as e:
                logger.error(f"Failed to send alerter alert: {e}")
        else:
            logger.warning(f"Network anomaly for {url_id}: {msg}")
        return {"reasons": reasons, "evidence": evidence}

    return {"reasons": []}
