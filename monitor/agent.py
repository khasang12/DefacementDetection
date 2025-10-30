import docker
import requests
from logger import logger


def capture_website_data(url: str):
    try:
        headers = {
            'Host': 'localhost:8081',
            'User-Agent': 'Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/140.0.0.0 Safari/537.36',
            'Accept': 'text/html,application/xhtml+xml,application/xml;q=0.9,image/avif,image/webp,image/apng,*/*;q=0.8,application/signed-exchange;v=b3;q=0.7',
            'Accept-Language': 'en-US,en;q=0.9',
            'Accept-Encoding': 'gzip, deflate',
            'Connection': 'keep-alive'
        }
        response = requests.get(url, headers=headers, timeout=10)
        return response.text
    except requests.exceptions.RequestException as e:
        logger.error(f"Error capturing website data: {e}")
        return None


def get_file_hashes(service_name: str, path: str) -> dict:
    """
    Get SHA256 hashes of all files in the specified path within a container.
    
    Args:
        service_name: Name of the docker-compose service to check
        path: Path within the container to scan for files
        
    Returns:
        dict: Dictionary mapping file paths to their SHA256 hashes
    """
    try:
        logger.info(f"Getting file hashes from service {service_name} at path {path}")
        client = docker.from_env()
        
        # Find the container by service name label
        containers = client.containers.list(filters={"label": f"com.docker.compose.service={service_name}"})
        if not containers:
            logger.error(f"Container for service '{service_name}' not found. Make sure docker-compose is running.")
            return {}
        container = containers[0]

        # Create the find command to get file hashes
        command = f"sh -c \"find {path} -type f -exec sha256sum {{}} \; 2>/dev/null || true\""
        exit_code, output = container.exec_run(command)

        if exit_code != 0:
            logger.error(f"Error executing command in container. Exit code: {exit_code}")
            return {}
            
        # Parse the output into a dictionary of {file: hash}
        file_hashes = {}
        for line in output.decode('utf-8').split('\n'):
            line = line.strip()
            if not line:
                continue
                
            try:
                # Split into hash and filename, handling spaces in filenames
                parts = line.split('  ', 1)  # Split on double space to handle filenames with spaces
                if len(parts) == 2:
                    file_hash, file_path = parts
                    file_hashes[file_path.strip()] = file_hash.strip()
            except Exception as e:
                logger.error(f"Error parsing line: {line}. Error: {str(e)}")
                
        return file_hashes
    except Exception as e:
        logger.error(f"Unexpected error in get_file_hashes: {str(e)}")
        return {}
    

if __name__ == "__main__":
    # Example usage
    url = "http://127.0.0.1:8081/login.php"
    html_content = capture_website_data(url)
    if html_content:
        logger.info(f"Captured HTML content of length {len(html_content)}")

    service = "vulnerable_app"
    path = "/var/www/html"
    hashes = get_file_hashes(service, path)
    if hashes:
        logger.info(f"Captured {len(hashes)} file hashes from service '{service}'")