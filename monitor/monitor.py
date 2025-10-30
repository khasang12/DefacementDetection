import hashlib
import os
import time
import argparse
from dotenv import load_dotenv

from bs4 import BeautifulSoup
from agent import capture_website_data, get_file_hashes
from engine import AnalysisEngine
from alerter import Alerter
from logger import logger
from network_monitor import create_network_baseline

def parse_monitor_urls(urls_str: str):
    """Parse monitor URLs from environment variable.
    
    Args:
        urls_str: Comma-separated string of id:url pairs
        
    Returns:
        list: List of target configurations
    """
    targets = []
    if not urls_str:
        logger.warning("No monitor URLs configured in environment variables")
        return targets
        
    for item in urls_str.split(','):
        try:
            parts = item.strip().split(':', 1)
            if len(parts) == 2:
                url_id, url = parts
                url_id = url_id.strip()
                url = url.strip()
                
                if not url_id or not url:
                    logger.warning(f"Skipping invalid URL entry: {item}")
                    continue
                    
                target = {
                    "id": url_id,
                    "url": url,
                    "monitor_dom": True,
                    "monitor_files": False
                }
                
                # Check for FIM configuration
                fim_path = os.getenv(f"FIM_PATH_{url_id}")
                if fim_path:
                    target["monitor_files"] = True
                    target["file_path"] = fim_path
                    logger.info(f"Enabled file monitoring for {url_id} at {fim_path}")
                else:
                    logger.info(f"File monitoring not configured for {url_id}")
                    
                targets.append(target)
                logger.info(f"Added monitoring target: {url_id} -> {url}")
                
        except Exception as e:
            logger.error(f"Error parsing URL entry '{item}': {str(e)}")
            
    if not targets:
        logger.warning("No valid monitoring targets configured")
    return targets


def ensure_directories():
    """Ensure all required directories exist."""
    try:
        # Create baseline directory if it doesn't exist
        baseline_dir = os.getenv('BASELINE_DIR', 'baselines')
        os.makedirs(baseline_dir, exist_ok=True)
        
        # Create logs directory
        os.makedirs('logs', exist_ok=True)
        
        logger.info(f"Using baseline directory: {os.path.abspath(baseline_dir)}")
        return True
    except Exception as e:
        logger.error(f"Failed to create required directories: {str(e)}")
        return False


def main():
    """Main entry point for the monitoring application."""
    try:
        # Load environment variables
        load_dotenv()
        
        # Setup argument parser
        parser = argparse.ArgumentParser(description="Defacement Monitoring System.")
        parser.add_argument('--mode', choices=['baseline', 'monitor'], required=True,
                          help="Operating mode: 'baseline' to create the initial state, 'monitor' to monitor.")
        parser.add_argument('--interval', type=int, default=300,
                          help="Interval between checks (seconds)")
        args = parser.parse_args()
        
        # Ensure required directories exist
        if not ensure_directories():
            return 1
            
        # Initialize components
        baseline_dir = os.getenv('BASELINE_DIR', 'baselines')
        engine = AnalysisEngine(baseline_dir)
        alerter = Alerter()
        
        # Parse monitor targets
        monitor_urls = os.getenv('MONITOR_URLS', '')
        monitor_targets = parse_monitor_urls(monitor_urls)
        
        if not monitor_targets:
            logger.error("No valid monitoring targets configured. Exiting.")
            return 1
            
        logger.info(f"Starting in {args.mode} mode with {len(monitor_targets)} targets")
        
        if args.mode == 'baseline':
            logger.info("--- BASELINE MODE ---")
            for target in monitor_targets:
                url_id = target['id']
                url = target['url']
                logger.info(f"Creating baseline for '{url_id}' at {url}")

                baseline_data = {}

                # Capture DOM content
                if target.get('monitor_dom'):
                    logger.info(f"Capturing DOM content for {url_id}")
                    html = capture_website_data(url)
                    if html:
                        soup = BeautifulSoup(html, 'html.parser')
                        structure = engine.get_dom_structure(soup)
                        structure_hash = engine.calculate_hash(structure)
                        baseline_data['dom_structure_hash'] = structure_hash
                        logger.info(f"Created DOM structure hash for {url_id}")

                # Capture file hashes if file monitoring is enabled
                if target.get('monitor_files'):
                    logger.info(f"Capturing file hashes for {url_id} at {target['file_path']}")
                    file_hashes = get_file_hashes('vulnerable_app', target['file_path'])
                    if file_hashes:
                        baseline_data['file_hashes'] = file_hashes
                        logger.info(f"Captured {len(file_hashes)} file hashes for {url_id}")
                    else:
                        logger.warning(f"No file hashes captured for {url_id}")

                # Save baseline data
                if baseline_data:
                    engine.create_baseline(url_id, baseline_data)
                    logger.info(f"Successfully saved baseline for {url_id}")
                else:
                    logger.error(f"Failed to create baseline for {url_id}: No data captured")

                try:
                    # from network_monitor import create_network_baseline
                    # create_network_baseline will save a separate baselines/<url_id>_network.json
                    create_network_baseline(url_id, url)
                    logger.info(f"Created network baseline for {url_id}")
                except Exception as e:
                    logger.error(f"Failed to create network baseline for {url_id}: {e}")

        elif args.mode == 'monitor':
            logger.info("--- MONITORING MODE ---")
            check_interval = args.interval
            logger.info(f"Starting monitoring with {check_interval} second interval")
            logger.info("Press Ctrl+C to stop monitoring")

            try:
                while True:
                    check_time = time.strftime('%Y-%m-%d %H:%M:%S')
                    logger.info(f"--- Starting monitoring cycle at {check_time} ---")

                    for target in monitor_targets:
                        url_id = target['id']
                        url = target['url']
                        logger.info(f"Checking {url_id} at {url}")

                        # Check for DOM changes
                        if target.get('monitor_dom'):
                            logger.debug(f"Checking DOM for {url_id}")
                            html = capture_website_data(url)
                            if html:
                                reasons = engine.analyze_dom(target)
                                if reasons:
                                    alert_msg = f"DOM changes detected: {', '.join(reasons)}"
                                    logger.warning(f"{url_id}: {alert_msg}")
                                    alerter.alert(url_id, alert_msg)
                                else:
                                    logger.info(f"No DOM changes detected for {url_id}")
                            else:
                                logger.error(f"Failed to capture DOM for {url_id}")

                        # Check for file changes
                        if target.get('monitor_files'):
                            logger.debug(f"Checking files for {url_id}")
                            file_changes = engine.analyze_fim(target)
                            
                            if any(file_changes.values()):
                                changes = []
                                if file_changes.get('error', False):
                                    logger.warning(f"{url_id}: Unable to track files")
                                    alerter.alert(url_id, "Unable to track files")
                                    return
                                if file_changes.get('added', False):
                                    added_files = [f"{file} in {target['file_path']}" for file in file_changes['added']]
                                    changes.append(f"Added: {len(file_changes['added'])} files ({', '.join(added_files)})")
                                    logger.warning(f"{url_id}: {len(file_changes['added'])} files added in {target['file_path']}")
                                if file_changes.get('modified', False):
                                    modified_files = [f"{file} in {target['file_path']}" for file in file_changes['modified']]
                                    changes.append(f"Modified: {len(file_changes['modified'])} files ({', '.join(modified_files)})")
                                    logger.warning(f"{url_id}: {len(file_changes['modified'])} files modified in {target['file_path']}")
                                if file_changes.get('removed', False):
                                    removed_files = [f"{file} in {target['file_path']}" for file in file_changes['removed']]
                                    changes.append(f"Removed: {len(file_changes['removed'])} files ({', '.join(removed_files)})")
                                    logger.warning(f"{url_id}: {len(file_changes['removed'])} files removed in {target['file_path']}")
                                
                                alert_msg = f"File changes detected: {', '.join(changes)}"
                                alerter.alert(url_id, alert_msg)
                            else:
                                logger.info(f"No file changes detected for {url_id}")

                        # Check for network changes
                        try:
                            from network_monitor import analyze_network
                            net_result = analyze_network(target)
                            if net_result.get("error"):
                                logger.warning(f"{url_id}: Network check error: {net_result['error']}")
                            else:
                                reasons = net_result.get("reasons", [])
                                if reasons:
                                    # build a readable message
                                    msgs = [r.get("message") for r in reasons]
                                    alert_msg = f"Network anomaly detected: {', '.join(msgs)}"
                                    logger.warning(f"{url_id}: {alert_msg}")
                                    alerter.alert(url_id, alert_msg)
                                else:
                                    logger.info(f"No network anomalies detected for {url_id}")
                        except Exception as e:
                            logger.error(f"Network analysis failed for {url_id}: {e}")

                    logger.info(f"Completed monitoring cycle. Next check in {check_interval} seconds")
                    time.sleep(check_interval)

            except KeyboardInterrupt:
                logger.info("\nMonitoring stopped by user")
            except Exception as e:
                logger.error(f"Error in monitoring loop: {str(e)}", exc_info=True)

    except Exception as e:
        logger.critical(f"Fatal error: {str(e)}", exc_info=True)
        return 1
    
    return 0


if __name__ == "__main__":
    main()