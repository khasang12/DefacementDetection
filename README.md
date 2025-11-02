# Website Defacement Monitoring System

This project is a website defacement monitoring system that continuously checks a web application for unauthorized changes. It monitors both the Document Object Model (DOM) of a webpage and the integrity of the underlying files, sending alerts if any modifications are detected.

## Features

*   **DOM Monitoring:** Captures the HTML content of a webpage and compares it against a baseline to detect any changes in the website's appearance.
*   **File Integrity Monitoring (FIM):** Recursively scans a directory within the target web application's container, comparing file hashes against a baseline to detect new, modified, or deleted files.
*   **Alerting:** Sends alerts via SMS (using Twilio) and email (using SendGrid) when defacement is detected.
*   **Containerized:** The entire system runs in Docker containers, making it easy to set up and deploy.

## Architecture

The system consists of two main services orchestrated by Docker Compose:

1.  **`vulnerable_app`:** A target web application to be monitored. In this demo, it's the Damn Vulnerable Web Application (DVWA).
2.  **`monitor_app`:** The monitoring application itself. It contains the following components:
    *   **Agent:** Interacts with the target application to gather data. It uses Selenium to capture the DOM and the Docker API to calculate file hashes within the `vulnerable_app` container.
    *   **Analysis Engine:** Compares the collected data against a stored baseline to identify any discrepancies.
    *   **Alerter:** Sends notifications when the engine detects changes.
    *   **Monitor:** The main script that orchestrates the monitoring process.

## Prerequisites

*   [Docker](https://docs.docker.com/get-docker/)
*   [Docker Compose](https://docs.docker.com/compose/install/)

## Getting Started

### 1. Clone the Repository

```bash
git clone https://github.com/your-username/defacement-demo.git
cd defacement-demo
```

### 2. Configure Environment Variables

Create a `.env` file in the `monitor/` directory by copying the example file:

```bash
cp monitor/.env.example monitor/.env
```

Now, edit `monitor/.env` and fill in the required values:

```ini
# The URLs to monitor, in the format id:url, separated by commas
MONITOR_URLS=vulnerable_app:http://vulnerable_app/login.php

# The directory inside the container to monitor for file changes
FIM_PATH_vulnerable_app=/var/www/html

# SMS and Email Alerting (optional)
ENABLE_SMS=true
TWILIO_ACCOUNT_SID=your_twilio_account_sid
TWILIO_AUTH_TOKEN=your_twilio_auth_token
TWILIO_FROM_NUMBER=+1234567890
SMS_RECIPIENT=+0987654321

ENABLE_EMAIL=true
SENDGRID_API_KEY=your_sendgrid_api_key
SENDGRID_FROM_EMAIL=from@example.com
EMAIL_RECIPIENT=to@example.com

# Monitoring interval in seconds
MONITOR_INTERVAL_SECONDS=60
```

### 3. Build and Run the Services

Start the `vulnerable_app` and `monitor_app` services using Docker Compose:

```bash
docker compose up -d --build
```

### 3. Add log tracker to vul_container

Add access.log (with body) to vulnerable_app container (make sure vul_app is running)

```bash
docker compose exec vulnerable_app bash -lc 'cp /var/www/html/vulnerabilities/exec/index.php /tmp/index.php.bak && sed -i "1i <?php include \"/var/www/html/monitor_post_logger.php\"; ?>" /var/www/html/vulnerabilities/exec/index.php && echo "included"'
```

### 4. Create the Baseline

Before you can monitor for changes, you need to create a baseline of the current state of the website. 

Go to vul_app, login with:
- username: admin
- password: password
Click `Create/Reset Database`
Login again

Run the monitor in `baseline` mode:

```bash
docker compose exec monitor_app python monitor.py --mode baseline
```

This will create a `..._baseline.json` file in the `monitor/baselines/` directory containing the DOM hash and file hashes of the target application.

#### Note: the baseline before and after login are different, if you build baseline before login and then you login -> always cause errors

### 5. Start Monitoring

Once the baseline is created, you can start the monitoring process with this command:

```bash
docker compose exec monitor_app python monitor.py --mode monitor --interval 300
```

The monitor will now run continuously, checking for changes every 60 seconds (or as configured in `.env` or terminal command). If any changes are detected, it will print a warning to the console and send alerts if configured.

## Attack Scenarios

The system includes several attack scenarios to test the monitoring capabilities. Each scenario simulates a different type of website defacement or security breach:

1. **New Malicious File** - Creates a new PHP file (`my_shell.php`) in the web root, simulating an attacker uploading a web shell.
2. **Modify .htaccess** - Appends malicious rewrite rules to the `.htaccess` file, potentially redirecting all traffic to a malicious site.
3. **XSS in Login** - Injects a client-side script into the login page that modifies the page content, demonstrating a stored XSS attack.
4. **Replace Index** - Completely replaces the main `index.php` with a defaced version, simulating a complete website takeover.

### Running Attack Scenarios

To test the monitoring system with these attack scenarios:

1. First, ensure the monitoring system is running in monitor mode:
   ```bash
   docker compose exec monitor_app python monitor.py --mode monitor --interval 60
   ```

2. In a separate terminal, run the attack scenarios:
   ```bash
   # Navigate to the attack scenarios directory
   cd monitor/attack_scenarios/
   
   # Make scripts executable if needed
   chmod +x *.sh
   
   # Run individual attack scenarios
   ./001_new_malicious_file.sh  # Creates a new malicious PHP file
   # Wait for monitoring to detect the change (up to 60 seconds)
   
   # Reset the environment before next test
   docker compose restart vulnerable_app
   
   ./002_modify_htaccess.sh     # Modifies .htaccess file
   # Wait for monitoring to detect the change
   
   # Reset the environment before next test
   docker compose restart vulnerable_app
   
   ./003_xss_login.sh          # Injects XSS in login form
   # Wait for monitoring to detect the change
   
   # Reset the environment before next test
   docker compose restart vulnerable_app
   
   ./004_replace_index.sh       # Replaces index.php with defaced version
   # Wait for monitoring to detect the change
   ```

3. After each attack, the monitoring system should detect the changes and trigger alerts if configured. Check the console output and any configured notification channels (email/SMS) for alerts.

### Verifying Detection

To verify that the monitoring system is working correctly:

1. Check the monitor container logs:
   ```bash
   docker compose logs -f monitor_app
   ```

2. Look for log entries indicating detection of changes, such as:
   - `File change detected: /var/www/html/my_shell.php`
   - `DOM change detected for URL: http://vulnerable_app/login.php`
   - `Alert sent: [ALERT] Website defacement detected!`

3. If email/SMS alerts are configured, you should receive notifications for each detected change.

## Project Structure

```
.
├── docker-compose.yml           # Docker Compose configuration
├── monitor/                     # Main monitoring application
│   ├── agent.py                 # Core agent for interacting with target application
│   ├── alerter.py               # Handles alert notifications (email/SMS)
│   ├── app.py                   # Web interface for the monitoring system
│   ├── config/                  # Configuration files
│   │   └── config.yaml          # Main configuration file
│   ├── crawler_worker.py        # Web crawler worker for monitoring multiple pages
│   ├── crawling/                # Web crawling related modules
│   │   ├── __init__.py
│   │   └── crawler.py
│   ├── datastore/               # Data storage and persistence
│   │   ├── __init__.py
│   │   └── models.py
│   ├── detection/               # Detection algorithms and logic
│   │   ├── __init__.py
│   │   └── detector.py
│   ├── detection_worker.py      # Worker for running detection tasks
│   ├── detector_webapp.py       # Web interface for detector
│   ├── diffing/                 # File and content diffing utilities
│   │   ├── __init__.py
│   │   └── differ.py
│   ├── engine.py                # Core detection engine
│   ├── entrypoint.sh            # Docker entrypoint script
│   ├── fetching/                # Content fetching utilities
│   │   ├── __init__.py
│   │   └── fetcher.py
│   ├── log_monitor.py           # Log monitoring component
│   ├── logger/                  # Logging configuration
│   │   └── logger.py
│   ├── notification/            # Notification services
│   │   ├── __init__.py
│   │   └── notifier.py
│   ├── monitor.py               # Main monitoring script
│   ├── monitor_post_logger.php  # PHP script for logging POST requests
│   ├── requirements.txt         # Python dependencies
│   ├── screenshots/             # Stores screenshots for visual comparison
│   ├── webui/                   # Web user interface components
│   │   ├── static/              # Static files (CSS, JS, images)
│   │   └── templates/           # HTML templates
│   ├── .dockerignore
│   ├── .env.example             # Example environment variables
│   ├── Dockerfile               # Docker configuration
│   ├── attack_scenarios/        # Test attack scenarios
│   │   ├── 001_new_malicious_file.sh
│   │   ├── 002_modify_htaccess.sh
│   │   ├── 003_xss_login.sh
│   │   └── 004_replace_index.sh
│   ├── baselines/               # Baseline snapshots (git-ignored)
│   └── logs/                    # Log files (git-ignored)
├── baselines/                   # Global baseline storage (git-ignored)
└── logs/                        # Global log storage (git-ignored)
```

## Troubleshooting

### Common Issues

1. **Baseline Mismatch After Login**
   - The baseline is different before and after login. Always create the baseline after authenticating to the application.
   - If you need to update the baseline, run:
     ```bash
     docker compose exec monitor_app python monitor.py --mode baseline
     ```

2. **Permission Issues with Scripts**
   - If you encounter permission denied errors when running attack scenarios:
     ```bash
     chmod +x monitor/attack_scenarios/*.sh
     ```

3. **Monitoring Not Detecting Changes**
   - Ensure the monitor is running in the correct mode:
     ```bash
     docker compose exec monitor_app python monitor.py --mode monitor --interval 60
     ```
   - Check the logs for any errors:
     ```bash
     docker compose logs monitor_app
     ```

4. **Resetting the Environment**
   - To completely reset the environment (including the vulnerable app):
     ```bash
     docker compose down -v
     docker compose up -d --build
     ```

## Contributing

Contributions to improve this project are welcome! Please follow these steps:

1. Fork the repository
2. Create a feature branch
3. Commit your changes
4. Push to the branch
5. Create a new Pull Request

## License

This project is licensed under the MIT License - see the [LICENSE](LICENSE) file for details.
