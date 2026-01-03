"""
Mahabhulekh 7/12 Land Records Downloader
Automates downloading 7/12 records with CAPTCHA solving.
Saves result as PDF (print to PDF).
"""
import base64
import time
import os
import random
import json
from playwright.sync_api import sync_playwright, TimeoutError as PlaywrightTimeout
from captcha_resolver import solve_captcha_from_base64

# ================= CONFIGURATION =================

# 1. Survey Numbers to zero
SURVEY_NUMBERS_LIST = [294,293,292,291,290,289,288,287,286,285,284,283,282,281,280,279,278,277,276,275,274,273,272,271,270,269,268,267,266,265,264,263,262,261,260,259,258,257,256,255,254,253,252,251,250,249,248,247,246,245,244,243,242,241,240,239,238,237,236,235,234,233,232,231,230,229,228,227,226,225,224,223,222,221,220,219,218,217,216,215,214,213,212,211,210,209,208,207,206,205,204,203,202,201,200,199,198,197,196,195,194,193,192,191,190,189,188,187,186,185,184,183,182,181,180,179,178,177,176,175,174,173,172,171,170,169,168,167,166,165,164,163,162,161,160,159,158,157,156,155,154,153,152,151,150,149,148,147,146,145,144,143,142,141,140,139,138,137,136,135,134,133,132,131,130,129,128,127,126,125,124,123,122,121,120,119,118,117,116,115,114,113,112,111,110,109,108,107,106,105,104,103,102,101,100,99,98,97,96,95,94,93,92,91,90,89,88,87,86,85,84,83,82,81,80,79,78,77,76,75,74,73,72,71,70,69,68,67,66,65,64,63,62,61,60,59,58,57,56,55,54,53,52,51,50,49,48,47,46,45,44,43,42,41,40,39,38,37,36,35,34,33,32,31,30,29,28,27,26,25,24,23,22,21,20,19,18,17,16,15,14,13,12,11,10,9,8,7,6,5,4,3,2,1,0]  # Add more survey numbers as needed till 0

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
MAX_CAPTCHA_RETRIES = 10

# 7. Headless mode (required for PDF)
HEADLESS_MODE = True

# 8. Progress file (to resume on crash)
PROGRESS_FILE = "progress.json"

# 9. Network retry settings
MAX_NETWORK_RETRIES = 5
NETWORK_RETRY_DELAY = 10  # seconds

# =================================================

def get_random_mobile():
    return random.choice(MOBILE_NUMBERS_POOL)


def save_progress(survey_no, sub_index=0):
    """Save current progress to file."""
    progress = {"survey_no": survey_no, "sub_index": sub_index}
    with open(PROGRESS_FILE, "w") as f:
        json.dump(progress, f)


def load_progress():
    """Load progress from file. Returns (survey_no, sub_index) or (None, 0)."""
    if os.path.exists(PROGRESS_FILE):
        try:
            with open(PROGRESS_FILE, "r") as f:
                progress = json.load(f)
                return progress.get("survey_no"), progress.get("sub_index", 0)
        except:
            pass
    return None, 0


def clear_progress():
    """Clear progress file after successful completion."""
    if os.path.exists(PROGRESS_FILE):
        os.remove(PROGRESS_FILE)


def safe_goto(page, url, max_retries=MAX_NETWORK_RETRIES):
    """Navigate to URL with retry on network errors."""
    for attempt in range(max_retries):
        try:
            page.goto(url, timeout=90000)
            return True
        except Exception as e:
            error_msg = str(e).lower()
            if "net::err" in error_msg or "network" in error_msg or "timeout" in error_msg:
                print(f"   Network error (attempt {attempt + 1}/{max_retries}): {e}")
                if attempt < max_retries - 1:
                    print(f"   Waiting {NETWORK_RETRY_DELAY}s before retry...")
                    time.sleep(NETWORK_RETRY_DELAY)
                continue
            else:
                raise e
    return False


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
    
    # Navigate fresh from scratch with retry
    if not safe_goto(page, PAGE_URL):
        print("   Failed to load page after retries")
        return False
    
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
        if not safe_goto(page, PAGE_URL):
            return False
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
    """Main function with resume capability."""
    # Load progress if exists
    resume_survey, resume_sub_idx = load_progress()
    if resume_survey is not None:
        print(f"Resuming from survey {resume_survey}, sub-index {resume_sub_idx}")
    
    skip_until_survey = resume_survey
    
    with sync_playwright() as p:
        # Headless mode required for PDF
        browser = p.chromium.launch(headless=HEADLESS_MODE)
        context = browser.new_context()
        page = context.new_page()
        page.set_default_timeout(60000)
        
        print("Starting...")
        
        for survey_no in SURVEY_NUMBERS_LIST:
            # Skip surveys until we reach the resume point
            if skip_until_survey is not None:
                if survey_no != skip_until_survey:
                    continue
                else:
                    skip_until_survey = None  # Found resume point, process from here
            
            print(f"\nProcessing Survey: {survey_no}")
            
            # Save progress at start of each survey
            save_progress(survey_no, 0)
            
            try:
                # First, get list of all sub-surveys
                if not safe_goto(page, PAGE_URL):
                    print("Failed to load page, saving progress and exiting...")
                    raise Exception("Network failure")
                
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
                    # Skip sub-surveys if resuming
                    if resume_survey == survey_no and idx < resume_sub_idx:
                        continue
                    
                    sub_text = sub['text']
                    sub_value = sub['value']
                    print(f"\n   [{idx+1}/{len(all_options)}] {sub_text}")
                    
                    # Save progress for each sub-survey
                    save_progress(survey_no, idx)
                    
                    # Check if already downloaded
                    safe_name = sub_text.replace("/", "_").replace(" ", "")
                    filepath = os.path.join(OUTPUT_FOLDER, f"Baner_{safe_name}.pdf")
                    if os.path.exists(filepath):
                        print(f"   Already exists, skipping...")
                        continue
                    
                    try:
                        if process_single_subsurvey(page, survey_no, sub_value, sub_text):
                            print(f"   Success!")
                        else:
                            print(f"   Failed")
                    except Exception as e:
                        error_msg = str(e).lower()
                        if "net::err" in error_msg or "network" in error_msg:
                            print(f"   Network error: {e}")
                            print(f"   Progress saved. Run again to resume.")
                            browser.close()
                            return  # Exit, will resume from saved progress
                        else:
                            print(f"   Error: {e}")
                    
                    time.sleep(1)
                
                # Reset resume_sub_idx after first survey is processed
                resume_sub_idx = 0
                
            except Exception as e:
                error_msg = str(e).lower()
                if "net::err" in error_msg or "network" in error_msg:
                    print(f"Network error: {e}")
                    print(f"Progress saved at survey {survey_no}. Run again to resume.")
                    browser.close()
                    return
                else:
                    print(f"Error processing survey {survey_no}: {e}")
                    continue
        
        # All done - clear progress file
        clear_progress()
        print("\nComplete!")
        browser.close()


if __name__ == "__main__":
    run()
