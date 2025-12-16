"""
Notification Module - Sends notifications when fishing status changes
Supports Discord and Telegram
"""
import os
import time
import requests
from abc import ABC, abstractmethod
from typing import Optional, Dict, Any
from dataclasses import dataclass
from enum import Enum
from dotenv import load_dotenv

# Load environment variables from .env file
load_dotenv()

class NotificationType(Enum):
    """Types of notifications"""
    STOPPED_FISHING = "stopped_fishing"
    STARTED_FISHING = "started_fishing"
    ERROR = "error"


@dataclass
class NotificationConfig:
    """Configuration for notifications"""
    # Discord settings
    discord_webhook_url: Optional[str] = None
    discord_enabled: bool = False
    
    # Telegram settings
    telegram_bot_token: Optional[str] = None
    telegram_chat_id: Optional[str] = None
    telegram_enabled: bool = False
    
    # General settings
    cooldown_seconds: float = 10.0  # Minimum time between notifications
    notify_on_start_fishing: bool = False  # Only notify when stopping fishing by default
    notify_on_stop_fishing: bool = True


class Notifier(ABC):
    """Abstract base class for all notifiers"""
    
    def __init__(self, config: NotificationConfig):
        self.config = config
        self.last_notification_time: float = 0
    
    def can_send(self) -> bool:
        """Check if enough time has passed since last notification"""
        current_time = time.time()
        if current_time - self.last_notification_time < self.config.cooldown_seconds:
            return False
        return True
    
    def update_last_sent(self) -> None:
        """Update the last notification timestamp"""
        self.last_notification_time = time.time()
    
    @abstractmethod
    def send(self, message: str, notification_type: NotificationType) -> bool:
        """Send a notification. Returns True if successful."""
        pass
    
    @abstractmethod
    def is_configured(self) -> bool:
        """Check if this notifier is properly configured"""
        pass
    
    @abstractmethod
    def check_for_command(self, command: str) -> bool:
        """Check if a specific command was received. Returns True if command found."""
        pass


class DiscordNotifier(Notifier):
    """Sends notifications to Discord via webhook"""
    
    def __init__(self, config: NotificationConfig):
        super().__init__(config)
        self.last_message_id: Optional[str] = None
    
    def is_configured(self) -> bool:
        """Check if Discord webhook is configured"""
        return bool(self.config.discord_webhook_url and self.config.discord_enabled)
    
    def send(self, message: str, notification_type: NotificationType) -> bool:
        """Send message to Discord webhook"""
        if not self.is_configured():
            return False
        
        if not self.can_send():
            print("  └─ Discord: Cooldown active, skipping notification")
            return False
        
        try:
            # Create Discord embed
            embed = self._create_embed(message, notification_type)
            
            payload = {
                "embeds": [embed]
            }
            
            response = requests.post(
                self.config.discord_webhook_url,
                json=payload,
                timeout=5
            )
            
            if response.status_code == 204:
                print(f"  └─ Discord: ✓ Notification sent")
                self.update_last_sent()
                return True
            else:
                print(f"  └─ Discord: ✗ Failed (Status: {response.status_code})")
                return False
                
        except Exception as e:
            print(f"  └─ Discord: ✗ Error: {e}")
            return False
    
    def _create_embed(self, message: str, notification_type: NotificationType) -> Dict[str, Any]:
        """Create a Discord embed"""
        # Choose color based on notification type
        colors = {
            NotificationType.STOPPED_FISHING: 0xFF5555,  # Red
            NotificationType.STARTED_FISHING: 0x55FF55,  # Green
            NotificationType.ERROR: 0xFFAA00,  # Orange
        }
        
        # Choose emoji based on notification type
        emojis = {
            NotificationType.STOPPED_FISHING: "⚠️",
            NotificationType.STARTED_FISHING: "🎣",
            NotificationType.ERROR: "❌",
        }
        
        color = colors.get(notification_type, 0x5865F2)
        emoji = emojis.get(notification_type, "📢")
        
        embed = {
            "title": f"{emoji} Fishing Status Alert",
            "description": message,
            "color": color,
            "timestamp": time.strftime("%Y-%m-%dT%H:%M:%S"),
            "footer": {
                "text": "Fishing Detector"
            }
        }
        
        return embed
    
    def check_for_command(self, command: str) -> bool:
        """Check Discord channel for specific command"""
        if not self.is_configured():
            return False
        
        try:
            # Extract channel_id and token from webhook URL
            # Format: https://discord.com/api/webhooks/{channel_id}/{token}
            parts = self.config.discord_webhook_url.split('/')
            if len(parts) < 2:
                return False
            
            channel_id = parts[-2]
            token = parts[-1]
            
            # Get recent messages from webhook
            # Note: Webhooks can't read messages directly, so this checks webhook's own messages
            # For full chat reading, would need a bot with proper permissions
            # This is a limitation - Discord webhooks can't read channel messages
            # Users would need to use Telegram or implement a Discord bot instead
            return False
            
        except Exception as e:
            print(f"  └─ Discord: Error checking for command: {e}")
            return False
    
    def clear_old_messages(self) -> None:
        """Clear old messages (no-op for Discord webhooks)"""
        pass


class TelegramNotifier(Notifier):
    """Sends notifications to Telegram via Bot API"""
    
    def __init__(self, config: NotificationConfig):
        super().__init__(config)
        self.last_update_id: int = 0
    
    def is_configured(self) -> bool:
        """Check if Telegram is configured"""
        return bool(
            self.config.telegram_bot_token and 
            self.config.telegram_chat_id and 
            self.config.telegram_enabled
        )
    
    def send(self, message: str, notification_type: NotificationType) -> bool:
        """Send message to Telegram"""
        if not self.is_configured():
            return False
        
        if not self.can_send():
            print("  └─ Telegram: Cooldown active, skipping notification")
            return False
        
        try:
            # Add emoji to message
            emojis = {
                NotificationType.STOPPED_FISHING: "⚠️",
                NotificationType.STARTED_FISHING: "🎣",
                NotificationType.ERROR: "❌",
            }
            emoji = emojis.get(notification_type, "📢")
            formatted_message = f"{emoji} *Fishing Status Alert*\n\n{message}"
            
            url = f"https://api.telegram.org/bot{self.config.telegram_bot_token}/sendMessage"
            
            payload = {
                "chat_id": self.config.telegram_chat_id,
                "text": formatted_message,
                "parse_mode": "Markdown"
            }
            
            response = requests.post(url, json=payload, timeout=5)
            
            if response.status_code == 200:
                print(f"  └─ Telegram: ✓ Notification sent")
                self.update_last_sent()
                return True
            else:
                print(f"  └─ Telegram: ✗ Failed (Status: {response.status_code})")
                return False
                
        except Exception as e:
            print(f"  └─ Telegram: ✗ Error: {e}")
            return False
    
    def check_for_command(self, command: str) -> bool:
        """Check Telegram chat for specific command"""
        if not self.is_configured():
            return False
        
        try:
            url = f"https://api.telegram.org/bot{self.config.telegram_bot_token}/getUpdates"
            
            payload = {
                "offset": self.last_update_id + 1,
                "timeout": 0,  # Don't use long polling, check immediately
                "allowed_updates": ["message"]
            }
            
            # Set request timeout higher than Telegram timeout
            response = requests.post(url, json=payload, timeout=5)
            
            if response.status_code == 200:
                data = response.json()
                if data.get("ok") and data.get("result"):
                    for update in data["result"]:
                        # Update last_update_id
                        self.last_update_id = max(self.last_update_id, update.get("update_id", 0))
                        
                        # Check if message is from correct chat and contains command
                        message = update.get("message", {})
                        chat_id = str(message.get("chat", {}).get("id", ""))
                        text = message.get("text", "").strip()
                        
                        # Check if message is from our chat and matches command
                        if chat_id == self.config.telegram_chat_id.lstrip('-') or chat_id == self.config.telegram_chat_id:
                            if text.lower() == command.lower():
                                print(f"  └─ Telegram: Received command '{command}'")
                                return True
            
            return False
            
        except Exception as e:
            # Silently fail for polling - don't spam console
            return False
    
    def clear_old_messages(self) -> None:
        """Clear all old messages so we only respond to new ones"""
        if not self.is_configured():
            return
        
        try:
            url = f"https://api.telegram.org/bot{self.config.telegram_bot_token}/getUpdates"
            payload = {"timeout": 0, "allowed_updates": ["message"]}
            
            response = requests.post(url, json=payload, timeout=5)
            
            if response.status_code == 200:
                data = response.json()
                if data.get("ok") and data.get("result"):
                    # Mark all existing messages as read
                    for update in data["result"]:
                        self.last_update_id = max(self.last_update_id, update.get("update_id", 0))
        except:
            pass


class NotificationManager:
    """Manages multiple notification providers"""
    
    def __init__(self, config: NotificationConfig):
        self.config = config
        self.notifiers = []
        
        # Initialize configured notifiers
        if config.discord_enabled:
            discord_notifier = DiscordNotifier(config)
            self.notifiers.append(discord_notifier)
            if discord_notifier.is_configured():
                print("Discord notifier enabled")
            else:
                print("Discord notifier: missing webhook URL")
        
        if config.telegram_enabled:
            telegram_notifier = TelegramNotifier(config)
            self.notifiers.append(telegram_notifier)
            if telegram_notifier.is_configured():
                print("Telegram notifier enabled")
            else:
                print("Telegram notifier: missing bot token or chat ID")
        
        if not any(n.is_configured() for n in self.notifiers):
            print("No notifiers configured")
    
    def notify_stopped_fishing(self) -> None:
        """Send notification that character stopped fishing"""
        if not self.config.notify_on_stop_fishing:
            return
        
        message = "⚠️ Character is NOT FISHING!\n\nYour character has stopped fishing."
        timestamp = time.strftime("%H:%M:%S")
        print(f"[{timestamp}] Sending NOT FISHING notifications...")
        
        for notifier in self.notifiers:
            if notifier.is_configured():
                notifier.send(message, NotificationType.STOPPED_FISHING)
    
    def notify_started_fishing(self) -> None:
        """Send notification that character started fishing"""
        if not self.config.notify_on_start_fishing:
            return
        
        message = "🎣 Character is FISHING\n\nYour character has started fishing."
        timestamp = time.strftime("%H:%M:%S")
        print(f"[{timestamp}] Sending FISHING notifications...")
        
        for notifier in self.notifiers:
            if notifier.is_configured():
                notifier.send(message, NotificationType.STARTED_FISHING)
    
    def notify_error(self, error_message: str) -> None:
        """Send error notification"""
        message = f"❌ Error\n\n{error_message}"
        timestamp = time.strftime("%H:%M:%S")
        print(f"[{timestamp}] Sending error notifications...")
        
        for notifier in self.notifiers:
            if notifier.is_configured():
                notifier.send(message, NotificationType.ERROR)
    
    def has_notifiers(self) -> bool:
        """Check if any notifiers are configured"""
        return any(n.is_configured() for n in self.notifiers)
    
    def wait_for_start_command(self, check_interval: float = 2.0) -> bool:
        """Poll configured notifiers for /start command. Returns True when received."""
        if not self.has_notifiers():
            print("No notifiers configured for command polling.")
            return False
        
        # Clear old messages first so we only respond to new commands
        for notifier in self.notifiers:
            if notifier.is_configured():
                notifier.clear_old_messages()
        
        print("\n⏸️  PAUSED: Waiting for /start command...")
        print("Send /start in Discord or Telegram to resume monitoring.\n")
        
        poll_count = 0
        while True:
            poll_count += 1
            print(f"[Poll #{poll_count}] Checking for /start command...", end='\r')
            
            for notifier in self.notifiers:
                if notifier.is_configured():
                    if notifier.check_for_command("/start"):
                        print("\n")  # New line after the polling message
                        return True
            
            time.sleep(check_interval)


# Example usage
if __name__ == "__main__":
    # Test configuration
    config = NotificationConfig(
        # Discord
        discord_webhook_url=os.environ.get("DISCORD_WEBHOOK_URL", ""),
        discord_enabled=True,  # Set to True and add webhook URL to test
        # Telegram
        telegram_bot_token=os.environ.get("TELEGRAM_BOT_TOKEN", ""),
        telegram_chat_id=os.environ.get("TELEGRAM_CHAT_ID", ""),
        telegram_enabled=True,  # Set to True and add credentials to test
        cooldown_seconds=5.0,
        notify_on_stop_fishing=True,
        notify_on_start_fishing=True,
    )

    # Create notification manager
    manager = NotificationManager(config)

    # Test notifications
    if manager.has_notifiers():
        print("\nTesting notifications...")
        manager.notify_stopped_fishing()
        time.sleep(2)
        manager.notify_started_fishing()
    else:
        print("\nNo notifiers configured. Please update the config above to test.")
