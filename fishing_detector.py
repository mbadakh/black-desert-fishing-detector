"""
Fishing Detector - Object-Oriented Implementation
Monitors screen to detect fishing status in game
"""
import os
import time
from PIL import ImageGrab, Image
import re
import easyocr
import numpy as np
from typing import Tuple, List, Optional
from dataclasses import dataclass
from dotenv import load_dotenv
from notify import NotificationManager, NotificationConfig
import pygetwindow as gw
import win32gui
from windows_capture import WindowsCapture, Frame, InternalCaptureControl

# Load environment variables
load_dotenv()


@dataclass
class DetectorConfig:
    """Configuration for the fishing detector"""
    # Window capture settings
    window_title: Optional[str] = None  # Window title to capture (None = use screen region)
    
    # Screen region percentages (0.0 to 1.0) - used when window_title is None
    region_left_pct: float = 0.37
    region_top_pct: float = 0.05
    region_right_pct: float = 0.63
    region_bottom_pct: float = 0.08
    
    # Detection interval
    check_interval: float = 1.0
    
    # OCR settings
    ocr_language: str = 'en'
    ocr_gpu: bool = False
    
    # Patterns
    not_fishing_patterns: List[str] = None
    fishing_patterns: List[str] = None
    
    # Debug settings
    save_screenshots: bool = True
    show_detected_text: bool = True
    
    # Notification settings
    notification_config: Optional[NotificationConfig] = None
    
    def __post_init__(self):
        if self.not_fishing_patterns is None:
            self.not_fishing_patterns = [
                r"press\s+space.*to\s+start\s+fishing",
            ]
        
        if self.fishing_patterns is None:
            self.fishing_patterns = [
                r"you\s+are\s+currently\s+fishing",
                r"you\s+got\s+a\s+bite",
                r"press\s+space.*reeling",
            ]


class ScreenRegion:
    """Handles screen region or window capture"""
    
    def __init__(self, config: DetectorConfig):
        self.config = config
        self.hwnd = None
        self.capture_engine = None  # Windows.Graphics.Capture engine
        self.latest_frame = None  # Store the latest captured frame
        
        if config.window_title:
            self._find_window()
        else:
            self._calculate_region()
    
    def _find_window(self) -> None:
        """Find window by title"""
        try:
            windows = gw.getWindowsWithTitle(self.config.window_title)
            if windows:
                # Get the window handle
                window = windows[0]
                self.hwnd = win32gui.FindWindow(None, window.title)
                print(f"Found window: '{window.title}' (Handle: {self.hwnd})")
                
                # Calculate region percentages for the window
                left, top, right, bottom = win32gui.GetWindowRect(self.hwnd)
                window_width = right - left
                window_height = bottom - top
                
                self.left = int(window_width * self.config.region_left_pct)
                self.top = int(window_height * self.config.region_top_pct)
                self.right = int(window_width * self.config.region_right_pct)
                self.bottom = int(window_height * self.config.region_bottom_pct)
                
                print(f"Monitoring region within window: ({self.left}, {self.top}, {self.right}, {self.bottom})")
                
                # Initialize Windows.Graphics.Capture for this window
                self._init_capture()
            else:
                raise ValueError(f"Window with title '{self.config.window_title}' not found!")
        except Exception as e:
            print(f"Error finding window: {e}")
            print("Falling back to screen region capture...")
            self.hwnd = None
            self._calculate_region()
    
    def _init_capture(self) -> None:
        """Initialize Windows.Graphics.Capture for the window"""
        try:
            parent_ref = self
            
            # Create capture class with callbacks
            class GameCapture(WindowsCapture):
                def __init__(self):
                    # Pass window_name to capture the specific window
                    super().__init__(
                        cursor_capture=False,
                        draw_border=False,
                        monitor_index=None,
                        window_name=parent_ref.config.window_title
                    )
                
                @self.capture_engine.event if hasattr(self, 'capture_engine') and self.capture_engine else (lambda x: x)
                def on_frame_arrived(self, frame: Frame, capture_control: InternalCaptureControl):
                    """Called when a new frame is captured"""
                    # Store the latest frame in the parent ScreenRegion
                    parent_ref.latest_frame = frame
                
                @self.capture_engine.event if hasattr(self, 'capture_engine') and self.capture_engine else (lambda x: x)
                def on_closed(self):
                    """Called when capture is closed"""
                    print("Window capture closed")
            
            # Create and configure capture instance
            self.capture_engine = WindowsCapture(
                cursor_capture=False,
                draw_border=False,
                monitor_index=None,
                window_name=self.config.window_title
            )
            
            # Set up event handlers
            @self.capture_engine.event
            def on_frame_arrived(frame: Frame, capture_control: InternalCaptureControl):
                """Called when a new frame is captured"""
                # Store the latest frame
                self.latest_frame = frame
            
            @self.capture_engine.event
            def on_closed():
                """Called when capture is closed"""
                print("Window capture closed")
            
            # Start capture in a separate thread
            self.capture_engine.start_free_threaded()
            
            # Give it a moment to capture the first frame
            time.sleep(0.5)
            
            print("✅ Windows.Graphics.Capture initialized - can capture even when window is covered!")
            
        except Exception as e:
            print(f"⚠️  Could not initialize Windows.Graphics.Capture: {e}")
            import traceback
            traceback.print_exc()
            self.capture_engine = None
    
    def _calculate_region(self) -> None:
        """Calculate screen region from percentages"""
        screen = ImageGrab.grab()
        screen_width, screen_height = screen.size
        
        self.left = int(screen_width * self.config.region_left_pct)
        self.top = int(screen_height * self.config.region_top_pct)
        self.right = int(screen_width * self.config.region_right_pct)
        self.bottom = int(screen_height * self.config.region_bottom_pct)
        
        self.bbox = (self.left, self.top, self.right, self.bottom)
        print(f"Monitoring screen region: {self.bbox}")
    
    def capture(self) -> Image.Image:
        """Capture the defined region (window or screen)"""
        if self.hwnd and self.capture_engine and self.latest_frame:
            try:
                # Check if window is minimized
                if win32gui.IsIconic(self.hwnd):
                    print("⚠️  Game window is minimized!")
                    return Image.new('RGB', (self.right - self.left, self.bottom - self.top), color='black')
                
                # Convert the captured frame to PIL Image
                # The frame is already the window content, not the screen!
                frame_array = self.latest_frame.frame_buffer
                
                # Create PIL Image from the numpy array (BGRA format from Windows.Graphics.Capture)
                # Convert BGRA to RGB
                img = Image.fromarray(frame_array[:, :, :3])  # Take only RGB channels, skip Alpha
                
                # Crop to the monitoring region within the window
                cropped = img.crop((self.left, self.top, self.right, self.bottom))
                return cropped
                    
            except Exception as e:
                print(f"Error capturing with Windows.Graphics.Capture: {e}")
                import traceback
                traceback.print_exc()
        
        # Fallback to screen capture
        if hasattr(self, 'bbox'):
            return ImageGrab.grab(bbox=self.bbox)
        elif self.hwnd:
            # Calculate screen region from window
            left, top, right, bottom = win32gui.GetWindowRect(self.hwnd)
            abs_left = left + self.left
            abs_top = top + self.top
            abs_right = left + self.right
            abs_bottom = top + self.bottom
            bbox = (abs_left, abs_top, abs_right, abs_bottom)
            return ImageGrab.grab(bbox=bbox)
        
        return Image.new('RGB', (100, 100), color='black')
    
    def get_dimensions(self) -> Tuple[int, int]:
        """Get width and height of the region"""
        width = self.right - self.left
        height = self.bottom - self.top
        return (width, height)


class OCREngine:
    """Handles text extraction from images"""
    
    def __init__(self, config: DetectorConfig):
        self.config = config
        print("Initializing OCR engine...")
        self.reader = easyocr.Reader([config.ocr_language], gpu=config.ocr_gpu)
        print("OCR engine ready!")
    
    def extract_text(self, image: Image.Image) -> str:
        """Extract text from image using OCR"""
        try:
            img_array = np.array(image)
            results = self.reader.readtext(img_array, detail=0)
            text = ' '.join(results)
            return text.strip()
        except Exception as e:
            print(f"Error extracting text: {e}")
            return ""


class PatternMatcher:
    """Handles pattern matching for fishing status detection"""
    
    def __init__(self, config: DetectorConfig):
        self.config = config
    
    def is_fishing(self, text: str) -> bool:
        """Determine if currently fishing based on detected text"""
        if not text:
            return False
        
        text_lower = text.lower()
        
        # Check for NOT fishing patterns first
        for pattern in self.config.not_fishing_patterns:
            if re.search(pattern, text_lower, re.IGNORECASE):
                return False
        
        # Check for FISHING patterns
        for pattern in self.config.fishing_patterns:
            if re.search(pattern, text_lower, re.IGNORECASE):
                return True
        
        # No patterns matched
        return False


class FishingStatus:
    """Tracks and manages fishing status"""
    
    def __init__(self):
        self.is_fishing: bool = False
        self.last_change_time: float = time.time()
    
    def update(self, new_status: bool) -> bool:
        """Update status and return True if status changed"""
        if new_status != self.is_fishing:
            self.is_fishing = new_status
            self.last_change_time = time.time()
            return True
        return False
    
    def get_status_text(self) -> str:
        """Get formatted status text"""
        return "🎣 FISHING" if self.is_fishing else "❌ NOT FISHING"
    
    def get_status_plain(self) -> str:
        """Get plain status text"""
        return "FISHING" if self.is_fishing else "NOT FISHING"


class FishingDetector:
    """Main fishing detector orchestrator"""
    
    def __init__(self, config: Optional[DetectorConfig] = None):
        self.config = config or DetectorConfig()
        
        # Initialize components
        self.screen_region = ScreenRegion(self.config)
        self.ocr_engine = OCREngine(self.config)
        # Initialize notification manager if configured
        self.notification_manager = None
        if self.config.notification_config:
            self.notification_manager = NotificationManager(self.config.notification_config)
        
        self.pattern_matcher = PatternMatcher(self.config)
        self.status = FishingStatus()
        
        self.iteration = 0
        self.consecutive_not_fishing = 0  # Track consecutive NOT FISHING detections
    
    def _capture_and_analyze(self) -> Tuple[Image.Image, str, bool]:
        """Capture screen, extract text, and determine fishing status"""
        # Capture screen
        screenshot = self.screen_region.capture()
        
        # Save screenshot if enabled
        if self.config.save_screenshots:
            screenshot.save("monitor_region.png")
        
        # Extract text
        text = self.ocr_engine.extract_text(screenshot)
        
        # Check fishing status
        is_fishing = self.pattern_matcher.is_fishing(text)
        
        return screenshot, text, is_fishing
    
    def _print_status(self, text: str) -> None:
        """Print current status to console"""
        timestamp = time.strftime("%H:%M:%S")
        status_text = self.status.get_status_text()
        print(f"[{timestamp}] {status_text}")
        
        # Show detected text if enabled and available
        if self.config.show_detected_text and text and len(text) > 10:
            print(f"  └─ Text: {text[:60]}")
    
    def run(self) -> None:
        """Main loop - continuously monitor screen"""
        print("Fishing Detector started!")
        print(f"Monitoring every {self.config.check_interval} seconds...")
        print("Press Ctrl+C to stop\n")
        
        # Wait for initial /start command to begin monitoring
        if self.notification_manager and self.notification_manager.has_notifiers():
            print("⏸️  Waiting for /start command to begin monitoring...")
            print("Send /start in Discord or Telegram when ready.\n")
            
            if not self.notification_manager.wait_for_start_command():
                return
            
            print("\n✅ Starting monitoring...\n")
        
        try:
            while True:
                self.iteration += 1
                
                # Capture and analyze
                screenshot, text, is_fishing = self._capture_and_analyze()
                
                # Update status
                status_changed = self.status.update(is_fishing)
                
                # Track consecutive NOT FISHING detections
                if not is_fishing:
                    self.consecutive_not_fishing += 1
                else:
                    self.consecutive_not_fishing = 0  # Reset on successful fishing detection
                
                # Send notifications
                if self.notification_manager:
                    # Notify when starting fishing
                    if status_changed and self.status.is_fishing:
                        self.notification_manager.notify_started_fishing()
                    
                    # Notify when NOT fishing is confirmed (2nd consecutive detection)
                    if self.consecutive_not_fishing == 2:
                        self.notification_manager.notify_stopped_fishing()
                
                # Check if NOT fishing for 2 consecutive times
                if not self.status.is_fishing and self.consecutive_not_fishing >= 2 and self.notification_manager:
                    # PAUSE: Wait for /start command to resume
                    print("\\n⚠️ Character stopped fishing (confirmed after 2 checks)! Pausing monitoring...")
                    print("Fix your character and send /start to resume.\\n")
                    
                    if self.notification_manager.wait_for_start_command():
                        print("\\n✅ Received /start command! Resuming monitoring...\\n")
                        # Reset counters
                        self.status.is_fishing = False
                        self.consecutive_not_fishing = 0
                        continue
                elif not self.status.is_fishing and self.consecutive_not_fishing == 1:
                    # First failure - just log it
                    timestamp = time.strftime("%H:%M:%S")
                    print(f"[{timestamp}] ⚠️ NOT FISHING detected (1st time) - will verify on next check...")
                
                # Print status change notification
                if status_changed:
                    timestamp = time.strftime("%H:%M:%S")
                    print(f"[{timestamp}] Status changed: {self.status.get_status_plain()}")
                
                # Print current status
                self._print_status(text)
                
                # Wait before next check
                time.sleep(self.config.check_interval)
                
        except KeyboardInterrupt:
            print("\n\nFishing detector stopped by user.")
            print(f"Total checks: {self.iteration}")


def main():
    """Main entry point"""
    # Configure notifications from environment variables
    notification_config = NotificationConfig(
        # Discord - Get webhook from: Server Settings → Integrations → Webhooks
        discord_webhook_url=os.environ.get("DISCORD_WEBHOOK_URL"),
        discord_enabled=bool(os.environ.get("DISCORD_WEBHOOK_URL")),
        
        # Telegram - Get token from @BotFather, chat_id from @userinfobot
        telegram_bot_token=os.environ.get("TELEGRAM_BOT_TOKEN"),
        telegram_chat_id=os.environ.get("TELEGRAM_CHAT_ID"),
        telegram_enabled=bool(os.environ.get("TELEGRAM_BOT_TOKEN") and os.environ.get("TELEGRAM_CHAT_ID")),
        
        cooldown_seconds=float(os.environ.get("NOTIFICATION_COOLDOWN_SECONDS", 10.0)),  # Wait 10 seconds between notifications
        notify_on_stop_fishing=bool(os.environ.get("NOTIFY_ON_STOP_FISHING", "True").lower() == "true"),  # Notify when character stops fishing
        notify_on_start_fishing=bool(os.environ.get("NOTIFY_ON_START_FISHING", "False").lower() == "true")  # Notify when fishing starts
    )
    
    # Create detector configuration
    config = DetectorConfig(
        window_title=os.environ.get("GAME_WINDOW_TITLE"),  # e.g., "Roblox" or your game window title
        region_left_pct=float(os.environ.get("REGION_LEFT_PCT", 0.37)),
        region_top_pct=float(os.environ.get("REGION_TOP_PCT", 0.05)),
        region_right_pct=float(os.environ.get("REGION_RIGHT_PCT", 0.63)),
        region_bottom_pct=float(os.environ.get("REGION_BOTTOM_PCT", 0.08)),
        check_interval=float(os.environ.get("CHECK_INTERVAL", 10.0)),
        save_screenshots=bool(os.environ.get("SAVE_SCREENSHOTS", "True").lower() == "true"),
        show_detected_text=True,
        notification_config=notification_config
    )
    
    # Create and run detector
    detector = FishingDetector(config)
    detector.run()


if __name__ == "__main__":
    main()
