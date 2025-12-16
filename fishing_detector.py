"""
Fishing Detector - Monitors screen to detect fishing status in game
"""
import time
from PIL import ImageGrab
import re
import easyocr
import numpy as np

class FishingDetector:
    def __init__(self):
        # Text patterns that indicate NOT fishing
        self.not_fishing_patterns = [
            r"press\s+space.*fishing",  # "Press SPACE near a body of water to start fishing"
        ]
        
        # Text patterns that indicate FISHING
        self.fishing_patterns = [
            r"you\s+are\s+currently\s+fishing",  # "You are currently fishing. Please wait until you feel a bite."
            r"you\s+got\s+a\s+bite",  # "You got a bite. Press SPACE to start reeling it in."
        ]
        
        # Screen region to monitor - top center area where fishing text appears
        # Format: (left, top, right, bottom)
        # Get screen size and set region to top-center 60% width, top 15% height
        screen = ImageGrab.grab()
        screen_width, screen_height = screen.size
        
        left = int(screen_width * 0.2)    # Start at 20% from left
        top = 0                            # Top of screen
        right = int(screen_width * 0.8)   # End at 80% from left
        bottom = int(screen_height * 0.15) # Top 15% of screen
        
        self.monitor_region = (left, top, right, bottom)
        print(f"Monitoring region: {self.monitor_region}")
        
        self.is_fishing = False
        self.last_status_change = time.time()
        
        # Initialize EasyOCR reader (this may take a moment on first run)
        print("Initializing OCR engine...")
        self.reader = easyocr.Reader(['en'], gpu=False)
        print("OCR engine ready!")
        
    def capture_screen(self):
        """Capture the screen region"""
        if self.monitor_region:
            screenshot = ImageGrab.grab(bbox=self.monitor_region)
        else:
            screenshot = ImageGrab.grab()
        return screenshot
    
    def extract_text(self, image):
        """Extract text from image using OCR"""
        try:
            # Convert PIL image to numpy array for EasyOCR
            img_array = np.array(image)
            
            # Use EasyOCR to extract text
            results = self.reader.readtext(img_array, detail=0)
            
            # Combine all detected text
            text = ' '.join(results)
            return text.strip()
        except Exception as e:
            print(f"Error extracting text: {e}")
            return ""
    
    def check_fishing_status(self, text):
        """Determine if currently fishing based on detected text"""
        if not text:
            # No text = NOT fishing
            return False
        
        text_lower = text.lower()
        
        # Check for NOT fishing patterns
        for pattern in self.not_fishing_patterns:
            if re.search(pattern, text_lower, re.IGNORECASE):
                return False
        
        # Check for FISHING patterns
        for pattern in self.fishing_patterns:
            if re.search(pattern, text_lower, re.IGNORECASE):
                return True
        
        # If we have text but no patterns matched, assume not fishing
        return False
    
    def update_status(self, new_status):
        """Update fishing status and notify if changed"""
        if new_status != self.is_fishing:
            self.is_fishing = new_status
            self.last_status_change = time.time()
            
            # Print status change
            status_text = "FISHING" if self.is_fishing else "NOT FISHING"
            timestamp = time.strftime("%H:%M:%S")
            print(f"[{timestamp}] Status changed: {status_text}")
    
    def run(self, interval=1.0):
        """Main loop - continuously monitor screen"""
        print("Fishing Detector started!")
        print(f"Monitoring every {interval} seconds...")
        print("Press Ctrl+C to stop\n")
        
        try:
            while True:
                # Capture screen
                screenshot = self.capture_screen()
                
                # Extract text
                text = self.extract_text(screenshot)
                
                # Check fishing status
                current_status = self.check_fishing_status(text)
                
                # Update status
                self.update_status(current_status)
                
                # Optional: Show detected text for debugging (only if relevant)
                if text and len(text) > 10:
                    print(f"[DEBUG] Detected: {text[:80]}")
                
                # Wait before next check
                time.sleep(interval)
                
        except KeyboardInterrupt:
            print("\n\nFishing Detector stopped!")
            print(f"Final status: {'FISHING' if self.is_fishing else 'NOT FISHING'}")


if __name__ == "__main__":
    # Create detector instance
    detector = FishingDetector()
    
    # Run the detector (checks every 1 second)
    detector.run(interval=1.0)
