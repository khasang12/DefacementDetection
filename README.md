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

### 5. Create the Baseline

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

# Note: the baseline before and after login are different, if you build baseline before login and then you login -> always cause errors

### 6. Start Monitoring

Once the baseline is created, you can start the monitoring process with this command:

```bash
docker compose exec monitor_app python monitor.py --mode monitor --interval 300
```

The monitor will now run continuously, checking for changes every 60 seconds (or as configured in `.env` or terminal command). If any changes are detected, it will print a warning to the console and send alerts if configured.

## Project Structure

```
.
├── docker-compose.yml      # Defines the Docker services
├── monitor/
│   ├── agent.py            # Gathers data from the target
│   ├── engine.py           # Analyzes data for changes
│   ├── alerter.py          # Sends alerts
│   ├── monitor.py          # Main monitoring script
│   ├── app.py              # A simple, secondary monitoring script
│   ├── requirements.txt    # Python dependencies
│   ├── Dockerfile          # Dockerfile for the monitor app
│   ├── .env.example        # Example environment file
│   ├── baselines/          # Stores baseline files (ignored by git)
│   └── logs/               # Stores log files (ignored by git)
└── README.md               # This file
```
