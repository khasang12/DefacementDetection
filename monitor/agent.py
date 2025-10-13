import os
import time
import docker
from selenium import webdriver
from selenium.webdriver.chrome.service import Service
from selenium.webdriver.chrome.options import Options
from selenium.webdriver.support.ui import WebDriverWait

# Paths for Chrome and ChromeDriver
chrome_path = '/usr/local/bin/chrome-linux64/chrome'
chromedriver_path = '/usr/local/bin/chromedriver-linux64/chromedriver'

# Ensure Chrome and ChromeDriver are executable
if os.path.exists(chromedriver_path):
    os.chmod(chromedriver_path, 0o755)
if os.path.exists(chrome_path):
    os.chmod(chrome_path, 0o755)


def capture_website_data(url: str):
    options = webdriver.ChromeOptions()
    
    # Basic options
    options.add_argument('--no-sandbox')
    options.add_argument('--disable-dev-shm-usage')
    options.add_argument('--disable-gpu')
    options.add_argument('--window-size=1920,1080')
    options.add_argument('--headless=new')
    options.add_argument('--disable-extensions')
    options.add_argument('--disable-software-rasterizer')
    options.add_argument('--remote-debugging-port=9222')
    options.add_argument('--disable-blink-features=AutomationControlled')
    options.add_argument('--disable-features=IsolateOrigins,site-per-process')
    options.add_argument('--disable-site-isolation-trials')
    options.add_argument('--disable-web-security')
    options.add_argument('--no-zygote')
    options.add_argument('--single-process')
    
    # Set binary location
    options.binary_location = chrome_path
    
    # Disable various automation flags
    options.add_experimental_option('excludeSwitches', ['enable-automation'])
    options.add_experimental_option('useAutomationExtension', False)
    
    max_retries = 3
    last_error = None
    
    for attempt in range(max_retries):
        driver = None
        try:
            # Set up ChromeDriver service with additional arguments
            service_args = [
                '--verbose',
                '--log-path=/tmp/chromedriver.log'
            ]
            
            service = Service(
                executable_path=chromedriver_path,
                service_args=service_args
            )
            
            # Initialize the WebDriver with additional options
            driver = webdriver.Chrome(
                service=service,
                options=options
            )
            
            # Additional settings to avoid detection
            driver.execute_cdp_cmd('Page.addScriptToEvaluateOnNewDocument', {
                'source': '''
                    Object.defineProperty(navigator, 'webdriver', {
                        get: () => undefined
                    })
                '''
            })
            driver.set_page_load_timeout(30)
            
            # Navigate to URL
            print(f"Attempting to navigate to {url} (attempt {attempt + 1})")
            driver.get(url)
            
            # Wait for the page to load
            WebDriverWait(driver, 10).until(
                lambda d: d.execute_script('return document.readyState') == 'complete'
            )
            
            # Get the page source
            html_content = driver.page_source
            print(f"Successfully retrieved content from {url}")
            return html_content
            
        except Exception as e:
            last_error = e
            print(f"Attempt {attempt + 1} failed: {str(e)}")
            if attempt == max_retries - 1:  # If this was the last attempt
                print(f"All {max_retries} attempts failed. Last error: {str(e)}")
            time.sleep(2)  # Wait before retrying
            
        finally:
            if driver:
                try:
                    driver.quit()
                except Exception as e:
                    print(f"Error while closing WebDriver: {str(e)}")
    
    print(f"Failed to retrieve content from {url} after {max_retries} attempts")
    if last_error:
        print(f"Last error: {str(last_error)}")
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
        container = client.containers.get(f"deface-detector_{container_name}_1")

        # Create the find command to get file hashes
        command = f"find {path} -type f -exec sha256sum {{}} \; 2>/dev/null || true"
        exit_code, output = container.exec_run(command)
        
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
        return None