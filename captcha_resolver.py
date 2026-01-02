"""
CAPTCHA Resolver for Mahabhulekh
Accepts base64 image and returns solved CAPTCHA text.
"""
import cv2
import numpy as np
import pytesseract
import base64
from collections import Counter

# WINDOWS: Path to tesseract.exe
pytesseract.pytesseract.tesseract_cmd = r'C:\Program Files\Tesseract-OCR\tesseract.exe'

# Allowed characters
ALLOW_LIST = "abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789"


def _decode_base64_image(base64_string):
    """Decode base64 string to OpenCV image."""
    # Remove data URL prefix if present
    if "data:image" in base64_string:
        base64_string = base64_string.split(",")[1]
    
    # Decode base64 to bytes
    img_bytes = base64.b64decode(base64_string)
    
    # Convert to numpy array
    nparr = np.frombuffer(img_bytes, np.uint8)
    
    # Decode to OpenCV image
    img = cv2.imdecode(nparr, cv2.IMREAD_COLOR)
    
    return img


def _color_extraction(img, threshold_value=100):
    """Extract dark text using HSV Value channel."""
    hsv = cv2.cvtColor(img, cv2.COLOR_BGR2HSV)
    v_channel = hsv[:, :, 2]
    _, thresh = cv2.threshold(v_channel, threshold_value, 255, cv2.THRESH_BINARY_INV)
    kernel = np.ones((2, 2), np.uint8)
    cleaned = cv2.morphologyEx(thresh, cv2.MORPH_CLOSE, kernel)
    return cleaned


def solve_captcha_from_base64(base64_string):
    """
    Solve CAPTCHA from base64 encoded image string.
    
    Args:
        base64_string: Base64 encoded image (with or without data URL prefix)
    
    Returns:
        Solved CAPTCHA text (6 characters typically)
    """
    img = _decode_base64_image(base64_string)
    
    if img is None:
        return ""
    
    config = f'--psm 8 -c tessedit_char_whitelist={ALLOW_LIST}'
    all_results = []
    
    # Try multiple combinations
    scales = [1.0, 1.5, 2.0]
    thresholds = [80, 90, 100, 110, 120, 130]
    
    for scale in scales:
        if scale == 1.0:
            scaled_img = img
        else:
            scaled_img = cv2.resize(img, None, fx=scale, fy=scale, interpolation=cv2.INTER_CUBIC)
        
        for thresh_val in thresholds:
            try:
                processed = _color_extraction(scaled_img, thresh_val)
                text = pytesseract.image_to_string(processed, config=config).strip()
                
                if 5 <= len(text) <= 8:
                    all_results.append(text)
            except:
                continue
    
    if not all_results:
        # Fallback: simple processing
        processed = _color_extraction(img, 100)
        text = pytesseract.image_to_string(processed, config=config).strip()
        return text
    
    # Prioritize 6-character results
    six_char = [r for r in all_results if len(r) == 6]
    
    if six_char:
        counter = Counter(six_char)
        return counter.most_common(1)[0][0]
    
    # Fallback to most common
    counter = Counter(all_results)
    return counter.most_common(1)[0][0]


def solve_captcha_from_file(image_path):
    """
    Solve CAPTCHA from image file path.
    
    Args:
        image_path: Path to the CAPTCHA image file
    
    Returns:
        Solved CAPTCHA text
    """
    img = cv2.imread(image_path)
    
    if img is None:
        return ""
    
    # Convert to base64 and use the main function
    _, buffer = cv2.imencode('.png', img)
    base64_string = base64.b64encode(buffer).decode('utf-8')
    
    return solve_captcha_from_base64(base64_string)