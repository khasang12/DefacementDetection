from bs4 import BeautifulSoup
import requests
import time
import os


def check_website():
    try:
        # Target the DVWA application
        target_url = "http://localhost:8081/login.php"
        response = requests.get(target_url, timeout=10)
        
        # Simple check if the page looks like DVWA
        if "Damn Vulnerable Web Application" in response.text:
            return True, "DVWA is running normally"
        return False, "DVWA might be defaced or not running as expected"
    except Exception as e:
        return False, f"Error checking website: {str(e)}"


def main():
    print("Starting website monitoring service...")
    
    while True:
        status, message = check_website()
        timestamp = time.strftime("%Y-%m-%d %H:%M:%S")
        
        if status:
            print(f"[{timestamp}] {message}")
        else:
            print(f"[{timestamp}] WARNING: {message}")
        
        # Check every 60 seconds
        time.sleep(60)


if __name__ == "__main__":
    main()
