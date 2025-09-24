# Facebook Messenger + Telegram Automation

## 🚀 What It Does

- Sends 100 personalized messages per day to hotel Facebook pages (5 batches × 20)
- Monitors for replies and saves screenshots as evidence
- Sends reply screenshots to your Telegram automatically or on demand

## ⚡ Quick Start

1. **Install requirements:**
   ```powershell
   pip install -r requirements.txt
   ```
2. **Add your hotel data:**
   - Place your CSV or XLSX in the `csv/` folder
   - Format: Column 1 = Facebook URL, Column 2 = Hotel Name
3. **Configure Telegram:**
   - Edit `config.py` with your Telegram bot token and chat ID
4. **Run the system:**
   ```powershell
   python main.py
   ```
   - The bot will prompt you to log in to Facebook (GUI confirmation, no timer) happens only once
   - Nake sure you login loccally into your facebbo account first before deploying it to cloud so that system will automatically save your details for next login in cloud.
   - set HEADLESS_MODE to true in config.py before deploying to cloud
   - All messaging, reply checking, and Telegram notifications are automatic

## 🤖 Telegram Bot Commands

- `/replies` — Sends all reply screenshots to your Telegram
- `/status` — Shows current stats
- `/help` — Shows available commands

## 📂 Output Files

| File          | Purpose                        |
| ------------- | ------------------------------ |
| sends.csv     | All sent messages              |
| replies.csv   | All received replies           |
| processed.csv | Completed URLs (no duplicates) |
| user1.pkl     | Facebook login cookies         |

## 📝 Notes

- No manual message entry: message template is set in `config.py`
- XLSX files are auto-converted to CSV
- System runs for ~8-10 hours per 100 messages
- Telegram bot runs in the background and can be used anytime

## 💡 Example Daily Use

1. Start with `python main.py`
2. Log in to Facebook when prompted
3. Let the system run — check Telegram for reply screenshots
4. Review results in `sends.csv` and `replies.csv`

---

**Simple. Automated. Telegram-ready.**
