# AI Call Agent Error Recovery System - Let’s Handle the Chaos! 🚀

**Project Goal:** We built this system to make our AI Call Agent super reliable – even when things go wrong with the external services it uses.  Our focus is on preventing crashes and ensuring calls keep flowing smoothly.

**Version:** 1.0

*Date:* January 30, 2024



# How It Works - A Quick Overview 

Imagine our AI Call Agent talking to lots of different services – like ElevenLabs (for voice), an AI model, and a CRM system. Sometimes, these services get hiccups. This project’s job is to automatically recover when those hiccups happen, so the call doesn’t drop.

Here’s how we tackled it:

**Exception Hierarchy:** We’ve categorized errors (like “service unavailable” vs. “invalid data”) to handle them smartly.
**Retry Logic (with Patience):**  If a service is temporarily down, we’ll automatically try again a few times, waiting a little bit each time.
**Circuit Breaker:** If a service keeps failing, we quickly stop trying to use it to prevent a chain reaction of problems.
**Logging & Observability:** We track everything that happens in a detailed log (in both a file and a Google Sheet), so we can understand what's going on.
**Alerting:**  We'll send you a notification (via email, Telegram, or a custom webhook) if something really serious happens.

![System Architecture Diagram (Simple Flowchart)](https://i.imgur.com/your_diagram_url.png)
*(Replace this URL with a link to a simple flowchart illustrating the system flow – you can create one using diagrams.net or similar)*


# Key Components - What We Built 

*1. Exception Hierarchy:*
    We created a system of custom `Exception` classes that help us organize and categorize errors.
    This makes it easier to handle different types of failures in a specific way.

**2. Retry Logic:**
    We used "exponential backoff" - meaning the wait time between retries increases over time. This prevents overwhelming the failing service.
    The retry settings are stored as constants, so you can easily change them if needed.

**3. Circuit Breaker:**
    This component monitors the health of external services.
    If a service fails repeatedly, the circuit breaker “trips” (opens) to stop sending requests and prevent further issues.

**4. Logging & Observability:**
**Local File Logging:** We’re recording all activity in a JSON file for in-depth analysis.
**Google Sheets Logging:** This gives us a high-level view of how things are going. The log includes:
* Timestamp
* Service Name
* Error Category
* Retry Count
* Circuit Breaker Status

*5. Alerting:*
**Email:**  You’ll get an email notification about serious issues.
**Telegram:**  We’ll send alerts to a Telegram bot.
**Webhook:** We can trigger custom actions through a generic HTTP endpoint.

*6. Health Checks:*
We periodically check if each external service is still working correctly.

*7. Graceful Degradation:*
If a service is unavailable, the system intelligently skips the current call, tries contacting the next available contact, and uses fallback behavior when possible.



#  What We Did Right 💪

❌ We built this from scratch – no external libraries were used.
❌ We avoided a complex "try/catch everything" approach, keeping the code n and manageable.
✅ We prioritized clear separation of concerns – making the code easy to rstand and maintain.
✅ We designed the system to be configurable – you can easily adjust the y settings and other parameters.
✅ The code is well-documented and designed for easy testing.



## Running the Application 🚀

### Quick Start
```bash
# Install dependencies
pip install -r requirements.txt

# Configure your API keys in config.yaml
# Edit config.yaml with your actual API keys

# Run the application
python main.py
```

### 📸 Proof of Working

#### System in Action
![System Running](screenshots/system_running.png)
*Demonstrates error handling and graceful degradation*

#### Project Structure  
![Project Structure](screenshots/project_structure.png)
*Clean, organized codebase with clear separation of concerns*

#### Configuration
![Configuration](screenshots/config_file.png)
*Simple YAML configuration for all services and alerts*

#### Key Features Demonstrated
- ✅ **Error Detection**: Automatically detects API failures
- ✅ **Graceful Degradation**: System continues processing despite failures  
- ✅ **Health Monitoring**: Tracks system health status
- ✅ **Professional Logging**: Structured logs with timestamps
- ✅ **No External Libraries**: Built from scratch



# Contributing 🤝

If you spot a bug or have an idea for improvement, please fork this repository and submit a pull request!

