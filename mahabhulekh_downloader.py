"""
Mahabhulekh 7/12 Land Records Downloader
Automates downloading 7/12 records with CAPTCHA solving.
Saves result as PDF (print to PDF).
"""
import base64
import time
import os
import random
from playwright.sync_api import sync_playwright, TimeoutError as PlaywrightTimeout
from captcha_resolver import solve_captcha_from_base64

# ================= CONFIGURATION =================

# 1. Survey Numbers to process
SURVEY_NUMBERS_LIST = [101]  # Test with one first

# 2. Pool of 50 random mobile numbers
MOBILE_NUMBERS_POOL = [
    "9765432101", "9712345678", "9798765432", "9756781234", "9723456789",
    "9787654321", "9734567890", "9776543210", "9745678901", "9701234567",
    "8745632109", "8712098765", "8798761234", "8756789012", "8723456701",
    "8787650123", "8734560987", "8776540321", "8745670198", "8701234560",
    "7256789012", "7223456789", "7298765432", "7245678901", "7212345670",
    "7287654321", "7234567098", "7276543210", "7245670123", "7201234567",
    "9856789012", "9823456789", "9898765432", "9845678901", "9812345670",
    "9887654321", "9834567098", "9876543210", "9845670123", "9801234567",
    "8256789012", "8223456789", "8298765432", "8245678901", "8212345670",
    "8287654321", "8234567098", "8276543210", "8245670123", "8201234567"
]

# 3. Location Configuration
DISTRICT_VALUE = "25"  # Pune
TALUKA_VALUE = "7"     # Haveli
VILLAGE_VALUE = "272500070311830000"  # Baner

# 4. Output folder
OUTPUT_FOLDER = "7_12_Records"

# 5. Page URL
PAGE_URL = "https://bhulekh.mahabhumi.gov.in/"

# 6. Max CAPTCHA retry attempts
MAX_CAPTCHA_RETRIES = 5

# 7. Headless mode (required for PDF)
HEADLESS_MODE = True

# =================================================

def get_random_mobile():
    return random.choice(MOBILE_NUMBERS_POOL)


def wait_for_dropdown(page, selector, timeout=30000):
    """Wait for dropdown to have more than 1 option."""
    try:
        page.wait_for_function(
            f"""() => {{
                const el = document.querySelector('{selector}');
                return el && el.options && el.options.length > 1;
            }}""",
            timeout=timeout
        )
        time.sleep(0.5)
        return True
    except PlaywrightTimeout:
        return False


def get_captcha_base64(page):
    try:
        captcha_img = page.locator("#ContentPlaceHolder1_captchaImage")
        captcha_img.wait_for(state="visible", timeout=5000)
        return captcha_img.get_attribute("src")
    except:
        return None


def refresh_captcha(page):
    try:
        page.click("#ContentPlaceHolder1_btnreferesh")
        time.sleep(1.5)
    except:
        pass


def solve_and_fill_captcha(page):
    """Solve CAPTCHA and fill it. Returns True if filled."""
    captcha_base64 = get_captcha_base64(page)
    
    if not captcha_base64:
        return False
    
    solved_text = solve_captcha_from_base64(captcha_base64)
    
    if not solved_text or len(solved_text) < 4:
        return False
    
    print(f"      CAPTCHA = '{solved_text}'")
    
    page.fill("#ContentPlaceHolder1_txtcaptcha", "")
    page.fill("#ContentPlaceHolder1_txtcaptcha", solved_text)
    return True


def select_location(page):
    """Select District, Taluka, Village."""
    page.wait_for_load_state("networkidle")
    time.sleep(3)  # Longer wait for headless
    
    # District
    print("   Selecting District...")
    if not wait_for_dropdown(page, "#ContentPlaceHolder1_ddlMainDist", timeout=60000):
        print("   District dropdown not loaded")
        return False
    page.select_option("#ContentPlaceHolder1_ddlMainDist", value=DISTRICT_VALUE)
    time.sleep(3)
    
    # Taluka
    print("   Selecting Taluka...")
    if not wait_for_dropdown(page, "#ContentPlaceHolder1_ddlTalForAll"):
        print("   Taluka dropdown not loaded")
        return False
    page.select_option("#ContentPlaceHolder1_ddlTalForAll", value=TALUKA_VALUE)
    time.sleep(3)
    
    # Village
    print("   Selecting Village...")
    if not wait_for_dropdown(page, "#ContentPlaceHolder1_ddlVillForAll"):
        print("   Village dropdown not loaded")
        return False
    page.select_option("#ContentPlaceHolder1_ddlVillForAll", value=VILLAGE_VALUE)
    time.sleep(2)
    
    print("   Location: Pune -> Haveli -> Baner")
    return True


def save_as_pdf(page, filename):
    """Save the current page as PDF."""
    if not os.path.exists(OUTPUT_FOLDER):
        os.makedirs(OUTPUT_FOLDER)
    
    if not filename.endswith(".pdf"):
        filename = filename.rsplit(".", 1)[0] + ".pdf"
    
    filepath = os.path.join(OUTPUT_FOLDER, filename)
    
    try:
        # Click submit
        page.click("#ContentPlaceHolder1_btnmainsubmit")
        
        # Wait for page load
        page.wait_for_load_state("networkidle", timeout=30000)
        time.sleep(2)
        
        # Check if result image appeared
        try:
            page.wait_for_selector("#ContentPlaceHolder1_ImgPC", state="visible", timeout=10000)
            page.wait_for_function(
                """() => {
                    const img = document.getElementById('ContentPlaceHolder1_ImgPC');
                    return img && img.src && img.src.length > 1000;
                }""",
                timeout=10000
            )
            time.sleep(1)
            
            # Save as PDF
            page.pdf(path=filepath, format="A4", print_background=True)
            print(f"   Saved: {filename}")
            return True
        except:
            return False
        
    except Exception as e:
        print(f"   Error: {e}")
        return False


def process_single_subsurvey(page, survey_no, sub_value, sub_text):
    """Process a single sub-survey with fresh page load."""
    
    # Navigate fresh from scratch
    page.goto(PAGE_URL, timeout=90000)
    
    if not select_location(page):
        return False
    
    # Enter survey number
    page.fill("#ContentPlaceHolder1_txtcsno", str(survey_no))
    page.click("#ContentPlaceHolder1_btnsearchfind")
    
    # Wait for dropdown
    try:
        page.wait_for_function(
            """() => {
                const el = document.querySelector('#ContentPlaceHolder1_ddlsurveyno');
                return el && el.options && el.options.length > 1;
            }""",
            timeout=15000
        )
    except:
        return False
    
    time.sleep(1)
    
    # Select the sub-survey
    page.select_option("#ContentPlaceHolder1_ddlsurveyno", value=sub_value)
    time.sleep(0.5)
    
    # Fill mobile
    page.fill("#ContentPlaceHolder1_txtmobile1", get_random_mobile())
    
    # Try CAPTCHA multiple times
    for attempt in range(MAX_CAPTCHA_RETRIES):
        if not solve_and_fill_captcha(page):
            refresh_captcha(page)
            continue
        
        # Save as PDF
        safe_name = sub_text.replace("/", "_").replace(" ", "")
        filename = f"Baner_{safe_name}.pdf"
        
        if save_as_pdf(page, filename):
            return True
        
        # Failed - reload from scratch and try again
        page.goto(PAGE_URL, timeout=90000)
        if not select_location(page):
            return False
        
        page.fill("#ContentPlaceHolder1_txtcsno", str(survey_no))
        page.click("#ContentPlaceHolder1_btnsearchfind")
        
        try:
            page.wait_for_function(
                """() => {
                    const el = document.querySelector('#ContentPlaceHolder1_ddlsurveyno');
                    return el && el.options && el.options.length > 1;
                }""",
                timeout=15000
            )
        except:
            return False
        
        time.sleep(1)
        page.select_option("#ContentPlaceHolder1_ddlsurveyno", value=sub_value)
        time.sleep(0.5)
        page.fill("#ContentPlaceHolder1_txtmobile1", get_random_mobile())
    
    return False


def run():
    """Main function."""
    with sync_playwright() as p:
        # Headless mode required for PDF
        browser = p.chromium.launch(headless=HEADLESS_MODE)
        context = browser.new_context()
        page = context.new_page()
        page.set_default_timeout(60000)
        
        print("Starting...")
        
        for survey_no in SURVEY_NUMBERS_LIST:
            print(f"\nProcessing Survey: {survey_no}")
            
            # First, get list of all sub-surveys
            page.goto(PAGE_URL, timeout=90000)
            
            if not select_location(page):
                print("Failed to select location.")
                continue
            
            page.fill("#ContentPlaceHolder1_txtcsno", str(survey_no))
            page.click("#ContentPlaceHolder1_btnsearchfind")
            
            try:
                page.wait_for_function(
                    """() => {
                        const el = document.querySelector('#ContentPlaceHolder1_ddlsurveyno');
                        return el && el.options && el.options.length > 1;
                    }""",
                    timeout=15000
                )
            except:
                print(f"   No results for {survey_no}")
                continue
            
            time.sleep(1)
            
            # Get all options
            dropdown = page.locator("#ContentPlaceHolder1_ddlsurveyno")
            options_count = dropdown.locator("option").count()
            
            all_options = []
            for i in range(options_count):
                text = dropdown.locator("option").nth(i).text_content().strip()
                value = dropdown.locator("option").nth(i).get_attribute("value")
                if value and value != "--" and "निवडा" not in value:
                    all_options.append({"text": text, "value": value})
            
            print(f"   Found {len(all_options)} sub-surveys")
            
            # Process each sub-survey with fresh page load
            for idx, sub in enumerate(all_options):
                sub_text = sub['text']
                sub_value = sub['value']
                print(f"\n   [{idx+1}/{len(all_options)}] {sub_text}")
                
                # Check if already downloaded
                safe_name = sub_text.replace("/", "_").replace(" ", "")
                filepath = os.path.join(OUTPUT_FOLDER, f"Baner_{safe_name}.pdf")
                if os.path.exists(filepath):
                    print(f"   Already exists, skipping...")
                    continue
                
                if process_single_subsurvey(page, survey_no, sub_value, sub_text):
                    print(f"   Success!")
                else:
                    print(f"   Failed")
                
                time.sleep(1)
        
        print("\nComplete.")
        browser.close()


if __name__ == "__main__":
    run()
