import random
import string
from PIL import Image, ImageDraw, ImageFont
import io
import os
from django.conf import settings
from django.core.cache import cache
import hashlib
import time

def generate_captcha_text(length=5):
    """Generate random alphanumeric string of specified length"""
    characters = string.ascii_uppercase + string.digits  # A-Z and 0-9
    return ''.join(random.choice(characters) for _ in range(length))

def generate_captcha_image(text):
    """Generate CAPTCHA image with the given text"""
    # Image dimensions
    width = 200
    height = 80
    
    # Create image with white background
    image = Image.new('RGB', (width, height), color='white')
    draw = ImageDraw.Draw(image)
    
    # Try to load a font, fallback to default if not available
    try:
        # Create fonts directory if it doesn't exist
        font_dir = os.path.join(settings.BASE_DIR, 'static', 'fonts')
        os.makedirs(font_dir, exist_ok=True)
        
        # You can download arial.ttf and place it in static/fonts/
        font_path = os.path.join(font_dir, 'arial.ttf')
        if os.path.exists(font_path):
            font = ImageFont.truetype(font_path, 40)
        else:
            font = ImageFont.load_default()
    except:
        font = ImageFont.load_default()
    
    # Add noise - random lines
    for _ in range(5):
        x1 = random.randint(0, width)
        y1 = random.randint(0, height)
        x2 = random.randint(0, width)
        y2 = random.randint(0, height)
        draw.line([(x1, y1), (x2, y2)], fill=random_color(), width=2)
    
    # Add noise - random dots
    for _ in range(100):
        x = random.randint(0, width)
        y = random.randint(0, height)
        draw.point((x, y), fill=random_color())
    
    # Draw each character with random rotation and position
    x_position = 20
    for char in text:
        # Random color for each character
        char_color = random_color(dark=True)
        
        # Random rotation (simulated by drawing at slightly different y positions)
        y_offset = random.randint(-10, 10)
        
        # Draw character
        draw.text((x_position, 20 + y_offset), char, fill=char_color, font=font)
        
        # Move to next position with some random spacing
        x_position += random.randint(30, 35)
    
    # Save image to bytes
    image_bytes = io.BytesIO()
    image.save(image_bytes, format='PNG')
    image_bytes.seek(0)
    
    return image_bytes

def random_color(dark=False):
    """Generate random RGB color"""
    if dark:
        # Darker colors for text
        return (random.randint(0, 100), 
                random.randint(0, 100), 
                random.randint(0, 100))
    else:
        # Brighter colors for noise
        return (random.randint(100, 255), 
                random.randint(100, 255), 
                random.randint(100, 255))

def generate_captcha_id():
    """Generate unique ID for CAPTCHA"""
    timestamp = str(time.time()).encode('utf-8')
    random_part = str(random.random()).encode('utf-8')
    return hashlib.md5(timestamp + random_part).hexdigest()[:16]

def store_captcha(captcha_text, timeout=300):
    """Store CAPTCHA text in cache with unique ID"""
    captcha_id = generate_captcha_id()
    # Store in cache for 5 minutes (300 seconds)
    cache.set(f'captcha_{captcha_id}', captcha_text, timeout)
    return captcha_id

def verify_captcha(captcha_id, user_input):
    """Verify user input against stored CAPTCHA"""
    if not captcha_id or not user_input:
        return False
    
    stored_text = cache.get(f'captcha_{captcha_id}')
    if stored_text:
        # Case-insensitive comparison
        if stored_text.upper() == user_input.upper():
            # Delete used CAPTCHA to prevent reuse
            cache.delete(f'captcha_{captcha_id}')
            return True
    return False