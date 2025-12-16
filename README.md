# Fishing Detector

A Python program that monitors your screen to detect whether your character is fishing in-game. Features automatic notifications via Discord/Telegram and smart pause/resume functionality.

## Features

- 🎣 Real-time fishing status detection using OCR
- 📢 Discord and Telegram notifications
- ⏸️ **Auto-pause when fishing stops** - waits for your `/start` command to resume
- 🔄 Automatic resume when you fix your character
- 🖼️ Screenshot saving for debugging

## Setup

1. Install Python dependencies:
```bash
pip install -r requirements.txt
```

2. Create a `.env` file with your notification settings:
```env
# Discord Webhook (optional)
DISCORD_WEBHOOK_URL=https://discord.com/api/webhooks/YOUR_WEBHOOK_URL

# Telegram Bot (optional)
TELEGRAM_BOT_TOKEN=YOUR_BOT_TOKEN
TELEGRAM_CHAT_ID=YOUR_CHAT_ID
```

### Getting Notification Credentials

**Discord:**
1. Go to Server Settings → Integrations → Webhooks
2. Create a webhook and copy the URL

**Telegram:**
1. Talk to [@BotFather](https://t.me/BotFather) to create a bot and get the token
2. Talk to [@userinfobot](https://t.me/userinfobot) to get your chat ID

## Usage

Run the detector:
```bash
python fishing_detector.py
```

### How It Works

1. **Monitoring Phase**: Continuously checks if character is fishing
2. **Detection**: When "NOT FISHING" is detected:
   - 📤 Sends notification to Discord/Telegram
   - ⏸️ Pauses all fishing checks
   - 💬 Waits for you to send `/start` command
3. **Resume**: When you send `/start`:
   - ✅ Resumes fishing detection
   - 🔄 Continues monitoring

This saves system resources and prevents spam - the program only checks when your character should be fishing!

### Commands

- **`/start`** - Resume monitoring after fixing your character (send in Discord/Telegram)
- **`Ctrl+C`** - Stop the program

## Configuration

Edit the `DetectorConfig` in `fishing_detector.py`:

```python
config = DetectorConfig(
    region_left_pct=0.37,      # Screen region to monitor
    region_top_pct=0.05,
    region_right_pct=0.63,
    region_bottom_pct=0.08,
    check_interval=10.0,        # Seconds between checks
    save_screenshots=True,      # Save screenshots for debugging
    show_detected_text=True,    # Show OCR text in console
)
```

## Text Patterns

### NOT Fishing:
- "Press SPACE near a body of water to start fishing"

### Fishing:
- "You are currently fishing"
- "You got a bite"
- "Press SPACE to start reeling"

## Testing

Test notification setup:
```bash
python test_notifications.py
```

Test command polling (send `/start` to test):
```bash
python test_command_polling.py
```

## Notes

- **Discord Limitation**: Discord webhooks cannot read channel messages. For Discord command support, you would need to implement a full Discord bot. **Use Telegram for chat commands**.
- **Telegram Recommended**: For the pause/resume feature, Telegram is recommended as it fully supports chat polling.
- Program will still work without notifications, but won't pause/resume automatically.
