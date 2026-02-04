# MBA Internship Crawler

A macOS menu bar application that crawls job boards for MBA internship opportunities in Venture Capital and Product Management.

## Features

- **Multi-source crawling**: Lever, Greenhouse, Ashby, Simplify, BuiltIn, Work at a Startup, and more
- **Smart classification**: Automatically tags jobs by location, industry, and job type
- **macOS Menu Bar Widget**: Quick access to jobs with filters
- **Streamlit Dashboard**: Full-featured web interface for browsing jobs
- **Email Alerts**: Get notified when new jobs are found
- **Security Hardened**: SSL enforcement, input validation, sanitized logging

## Installation

```bash
# Clone the repository
git clone https://github.com/YOUR_USERNAME/mba-internship-crawler.git
cd mba-internship-crawler

# Create virtual environment
python3 -m venv venv
source venv/bin/activate

# Install dependencies
pip install -r requirements.txt
```

## Configuration

1. Copy the config and set up environment variables:

```bash
# Required for email alerts
export SMTP_USER="your-email@gmail.com"
export SMTP_PASS="your-app-password"
export EMAIL_RECIPIENT="recipient@example.com"
```

2. Edit `config.yaml` to enable/disable specific crawlers and configure job boards.

## Usage

### Run the Crawler

```bash
python run_crawler.py
```

### Start the Menu Bar Widget

```bash
python menubar.py &
```

### Start the Dashboard

```bash
streamlit run app.py
```

### Auto-start on Login (macOS)

```bash
# Load the launch agent
launchctl load ~/Library/LaunchAgents/com.mba-internship-crawler.menubar.plist
```

## Project Structure

```
mba-internship-crawler/
├── app.py                 # Streamlit dashboard
├── menubar.py             # macOS menu bar widget
├── run_crawler.py         # Main crawler script
├── config.yaml            # Configuration
├── requirements.txt       # Python dependencies
├── core/
│   ├── alerter.py         # Email alerts
│   ├── classifier.py      # Job classification
│   ├── config_loader.py   # Config parsing
│   ├── database.py        # SQLite database
│   ├── dedup.py           # Deduplication
│   └── logger.py          # Secure logging
└── crawlers/
    ├── base.py            # Base crawler class
    ├── lever.py           # Lever ATS
    ├── greenhouse.py      # Greenhouse ATS
    ├── ashby.py           # Ashby ATS
    ├── simplify.py        # Simplify aggregator
    ├── builtin.py         # BuiltIn
    └── ...
```

## Security Features

- SSL verification enforced on all requests
- Exponential backoff for rate limiting
- Input validation on all scraped data
- Sanitized error logging (no credentials leaked)
- File permissions restricted on logs and lock files
- Path traversal protection on database

## License

MIT
