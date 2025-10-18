import os
import time
import docker
import requests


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
        print(response.text)
        return response.text
    except requests.exceptions.RequestException as e:
        print(f"Error capturing website data: {e}")
        return None


def get_file_hashes(container_name: str, path: str) -> dict:
    """
    Get SHA256 hashes of all files in the specified path within a container.
    
    Args:
        container_name: Name of the container to check
        path: Path within the container to scan for files
        
    Returns:
        dict: Dictionary mapping file paths to their SHA256 hashes
    """
    try:
        print(f"Getting file hashes from container {container_name} at path {path}")
        client = docker.from_env()
        container = client.containers.get(f"defacement-demo_{container_name}_1")

        # Create the find command to get file hashes
        command = f"find {path} -type f -exec sha256sum {{}} \; 2>/dev/null || true"
        print(f"Executing command in container: {command}")
        exit_code, output = container.exec_run(command)
        
        print(f"Command exit code: {exit_code}")
        print(f"Command output: {output.decode('utf-8')}")

        if exit_code != 0:
            print(f"Error executing command in container. Exit code: {exit_code}")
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
                print(f"Error parsing line: {line}. Error: {str(e)}")
                
        print(f"Found {len(file_hashes)} files in {path}")
        return file_hashes
        
    except docker.errors.NotFound:
        print(f"Container '{container_name}' not found. Make sure docker-compose is running.")
        return {}
    except docker.errors.APIError as e:
        print(f"Docker API error: {str(e)}")
        return {}
    except Exception as e:
        print(f"Unexpected error in get_file_hashes: {str(e)}")
        return {}