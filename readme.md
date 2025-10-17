# Instagram Auto Like & Comment Bot

Python based Instagram automation GUI tool for automatically liking and commenting on posts to multiple users.

This is because I prefer not to use CLI tools.

<div align="center">
    <img src="example.png" alt="IG Like Bot Screenshot" style="max-height: 300px; width: auto;"/>
</div>

## Features
| Feature                 | Description                                                |
| ----------------------- | ---------------------------------------------------------- |
| 🎨 **Multiple Themes**   | Choose from Midnight, Light, Dark Blue, and Vampire themes |
| 🔐 **Multiple Accounts** | Save and switch between Instagram accounts                 |
| ⏱️ **Smart Intervals**   | Custom intervals                                           |
| 📝 **Custom Comments**   | Define random multiple comment                             |
| 📅 **Date Filtering**    | Filter posts by date range for targeted engagement         |
| 🎯 **Post Selection**    | Choose newest, oldest, or random posts                     |
| 📊 **Activity Log**      | Real-time on screen logging with optional file logging     |
| 🖼️ **Post Preview**      | View current post images and details                       |

## Quick Start

### Installation

1. Clone the repository:
```bash
git clone https://github.com/jonesckevin/IG-Like-Bot.git
cd IG-Like-Bot
```

2. Run the setup script:

**Windows (PowerShell):**
```powershell
.\run.ps1
```

**Linux/macOS:**
```bash
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
python app/main.py
```

The script will automatically:
- Create a virtual environment
- Install all dependencies
- Launch the application

## 📁 Configuration

Settings are automatically saved to `credentials.toml`:

## ⚠️ Disclaimer

> This tool is for educational purposes only. Use at your own risk. Automated actions on Instagram may violate their Terms of Service. The authors are not responsible for any consequences resulting from the use of this tool.
