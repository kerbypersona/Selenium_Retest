import re
import time
from urllib.parse import unquote

from selenium import webdriver
from selenium.webdriver.common.by import By
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC
from selenium.common.exceptions import (
    TimeoutException,
    ElementClickInterceptedException,
    NoAlertPresentException,
)

# ==========================================
# TC-TEL-07: CALL BUTTON
# exp result: System redirects user to dial pad (MicroSIP) preloaded with the lead's phone number.
# ==========================================

# TEST ACCOUNT CREDENTIALS
EMAIL = "nagmamahalivan@gmail.com"
PASSWORD = "ABCabc123!"

# TEST DATA
LEAD_NAME = "Northstar Storage Demo 0416"   # lead whose phone is the target
TARGET_PHONE = "61427100697"                # TC-TEL-07 Test Input: Target Lead Phone

WEBSITE = "https://sortrleaddistribution-client.onrender.com/"

# Optional: set True to also read the MicroSIP dial field with pywinauto
# (pip install pywinauto, Windows only). If False / not installed, the
# MicroSIP check is done manually at the end (screenshot + prompt).
CHECK_MICROSIP_WINDOW = False


# ==========================================
# STEP 1: CONFIGURE CHROME
# ==========================================

options = webdriver.ChromeOptions()
options.add_argument("--start-maximized")
options.add_argument("--force-device-scale-factor=1")

driver = webdriver.Chrome(options=options)
wait = WebDriverWait(driver, 60)
short_wait = WebDriverWait(driver, 10)


def xpath_literal(text):
    """Safely build an XPath string literal containing single and/or double quotes."""
    if "'" not in text:
        return f"'{text}'"
    if '"' not in text:
        return f'"{text}"'
    parts = text.split("'")
    return "concat(" + ", \"'\", ".join(f"'{p}'" for p in parts) + ")"


def digits_only(value: str) -> str:
    """Strip everything except digits (spaces, +, -, parentheses, tel:/sip: prefixes)."""
    return re.sub(r"\D", "", value or "")


def is_logged_out(drv):
    """Detect if clicking an action unexpectedly redirected to the login screen."""
    return bool(drv.find_elements(By.CSS_SELECTOR, 'input[type="email"]'))


# MUI icon test ids that a "Call" action may use
CALL_ICON_TESTIDS = [
    "CallIcon",
    "PhoneIcon",
    "PhoneEnabledIcon",
    "PhoneInTalkIcon",
    "LocalPhoneIcon",
    "PhoneForwardedIcon",
]


def find_call_control(row):
    """Return the clickable Call control (button/anchor) inside the lead row."""
    # 1) By MUI icon test id
    for testid in CALL_ICON_TESTIDS:
        icons = row.find_elements(By.CSS_SELECTOR, f'svg[data-testid="{testid}"]')
        if icons:
            for xp in ("./ancestor::button[1]", "./ancestor::a[1]"):
                found = icons[0].find_elements(By.XPATH, xp)
                if found:
                    return found[0]

    # 2) By aria-label / title / tel: link
    fallback_xpath = (
        ".//*[self::button or self::a]"
        "[contains(translate(@aria-label,'ABCDEFGHIJKLMNOPQRSTUVWXYZ',"
        "'abcdefghijklmnopqrstuvwxyz'),'call') "
        "or contains(translate(@title,'ABCDEFGHIJKLMNOPQRSTUVWXYZ',"
        "'abcdefghijklmnopqrstuvwxyz'),'call') "
        "or starts-with(@href,'tel:') or starts-with(@href,'sip:') "
        "or starts-with(@href,'callto:')]"
    )
    found = row.find_elements(By.XPATH, fallback_xpath)
    if found:
        return found[0]

    return None


def read_microsip_dial_field():
    """Try to read the number typed in MicroSIP's dial box (Windows + pywinauto)."""
    try:
        from pywinauto import Desktop
    except ImportError:
        return None

    try:
        window = Desktop(backend="uia").window(title_re=".*MicroSIP.*")
        window.wait("exists", timeout=10)
        for edit in window.descendants(control_type="Edit"):
            text = (edit.window_text() or "").strip()
            if text:
                return text
        # MicroSIP's dial box is usually a ComboBox
        for combo in window.descendants(control_type="ComboBox"):
            text = (combo.window_text() or "").strip()
            if text:
                return text
    except Exception as err:
        print("Could not read MicroSIP window:", type(err).__name__, err)

    return None


try:
    print()
    print("==========================================")
    print("TC-TEL-07: CALL BUTTON")
    print("==========================================")

    # ==========================================
    # STEP 2: OPEN APPLICATION
    # ==========================================

    print("\nStep 1: Opening application...")
    driver.get(WEBSITE)

    # ==========================================
    # STEP 3: LOG IN
    # ==========================================

    print("\nStep 2: Logging in...")

    wait.until(
        EC.visibility_of_element_located((By.CSS_SELECTOR, 'input[type="email"]'))
    ).send_keys(EMAIL)

    driver.find_element(By.CSS_SELECTOR, 'input[type="password"]').send_keys(PASSWORD)
    driver.find_element(By.XPATH, "//button[normalize-space()='Log In']").click()

    wait.until(
        EC.visibility_of_element_located(
            (By.XPATH, "//*[normalize-space()='DASHBOARD']")
        )
    )

    print("TEST PASSED: Login successful.")

    # ==========================================
    # STEP 4: NAVIGATE TO ASSIGNED LEADS
    # (Test Step 1: Navigate to Assigned Leads)
    # ==========================================

    print("\nStep 3: Navigating to Assigned Leads...")

    leads_link = wait.until(
        EC.element_to_be_clickable((By.XPATH, "//*[normalize-space()='Leads']"))
    )
    leads_link.click()

    wait.until(
        EC.visibility_of_element_located(
            (By.XPATH, "//*[normalize-space()='ASSIGNED LEADS']")
        )
    )

    print("TEST PASSED: List of leads displays.")

    # ==========================================
    # STEP 5: SEARCH FOR TARGET LEAD
    # ==========================================

    print("\nStep 4: Searching for target lead...")

    search_box = wait.until(
        EC.visibility_of_element_located(
            (By.CSS_SELECTOR, 'input[placeholder="Search"]')
        )
    )
    search_box.clear()
    search_box.send_keys(LEAD_NAME)

    target_row_xpath = (
        "//*[@role='row' and " f".//*[normalize-space()={xpath_literal(LEAD_NAME)}]]"
    )

    target_row = wait.until(
        EC.visibility_of_element_located((By.XPATH, target_row_xpath))
    )

    print("TEST PASSED: Target lead found.")

    # ==========================================
    # STEP 6: VERIFY PHONE SHOWN IN THE LEADS LIST
    # ==========================================

    print("\nStep 5: Verifying phone number shown in the lead row...")

    row_text = target_row.text
    row_digits = digits_only(row_text)

    if TARGET_PHONE in row_digits:
        print("TEST PASSED: Lead row shows the target phone:", TARGET_PHONE)
    else:
        print("WARNING: Target phone not found in the lead row text.")
        print("Row text:", row_text.replace("\n", " | "))

    # ==========================================
    # STEP 7: LOCATE CALL ICON
    # ==========================================

    print("\nStep 6: Locating Call icon...")

    call_control = find_call_control(target_row)

    if call_control is None:
        raise Exception("Could not find the Call icon/button in the target lead row.")

    print("Call icon located.")

    # Capture whatever the control exposes (tel:/sip: href, data attributes, etc.)
    control_href = call_control.get_attribute("href") or ""
    control_outer = call_control.get_attribute("outerHTML") or ""

    # ==========================================
    # STEP 8: CLICK CALL ICON & CHECK FOR LOGOUT
    # (Test Step 2: Click "Call" icon next to a selected lead)
    # ==========================================

    print("\nStep 7: Clicking Call icon...")

    handles_before = set(driver.window_handles)
    url_before = driver.current_url

    driver.execute_script(
        "arguments[0].scrollIntoView({block: 'center', inline: 'center'});",
        call_control,
    )
    wait.until(lambda d: call_control.is_displayed() and call_control.is_enabled())

    try:
        call_control.click()
    except ElementClickInterceptedException:
        driver.execute_script("arguments[0].click();", call_control)

    print("Call icon clicked.")

    time.sleep(2)  # allow redirect / protocol handler / new tab to fire

    # Handle a possible JS alert/confirm (e.g. "Open MicroSIP?")
    try:
        alert = driver.switch_to.alert
        print("Alert text:", alert.text)
        alert.accept()
    except NoAlertPresentException:
        pass

    # Guard against regression where a click logs the user out
    if is_logged_out(driver):
        raise Exception("Clicking the Call icon caused an unexpected logout.")

    # ==========================================
    # STEP 9: DETERMINE THE NUMBER SENT TO THE DIALER
    # ==========================================

    print("\nStep 8: Determining the number passed to the dialer...")

    dialed_candidates = []

    # a) href on the control itself (tel:, sip:, callto:)
    if control_href:
        print("Call control href:", control_href)
        if re.match(r"^(tel|sip|callto):", control_href, re.I):
            dialed_candidates.append(digits_only(unquote(control_href)))

    # b) a new tab/window that was opened (e.g. softphone web dialer / protocol URL)
    new_handles = set(driver.window_handles) - handles_before
    for handle in new_handles:
        driver.switch_to.window(handle)
        print("New tab URL:", driver.current_url)
        if re.match(r"^(tel|sip|callto):", driver.current_url, re.I):
            dialed_candidates.append(digits_only(unquote(driver.current_url)))
    if new_handles:
        driver.switch_to.window(list(handles_before)[0])

    # c) same-tab redirect to a tel:/sip: or dialer URL
    if driver.current_url != url_before:
        print("Redirected URL:", driver.current_url)
        dialed_candidates.append(digits_only(unquote(driver.current_url)))

    # d) in-app dial pad (modal/sidebar) with a pre-filled input
    dialpad_inputs = driver.find_elements(
        By.XPATH,
        "//*[contains(translate(normalize-space(.),'ABCDEFGHIJKLMNOPQRSTUVWXYZ',"
        "'abcdefghijklmnopqrstuvwxyz'),'dial')]//input | //input[@type='tel']",
    )
    for field in dialpad_inputs:
        value = field.get_attribute("value") or ""
        if digits_only(value):
            print("Dial pad input value:", value)
            dialed_candidates.append(digits_only(value))

    # e) MicroSIP desktop window (optional)
    microsip_text = None
    if CHECK_MICROSIP_WINDOW:
        microsip_text = read_microsip_dial_field()
        if microsip_text:
            print("MicroSIP dial field:", microsip_text)
            dialed_candidates.append(digits_only(microsip_text))

    # ==========================================
    # STEP 10: VERIFY EXPECTED RESULT
    # ==========================================

    print("\nStep 9: Verifying preloaded phone number...")

    driver.save_screenshot("TC-TEL-07_after_call_click.png")
    print("Screenshot saved: TC-TEL-07_after_call_click.png")

    if not dialed_candidates:
        print("------------------------------------------")
        print("Could not read the dialed number automatically.")
        print("Check the MicroSIP window now and compare it with:", TARGET_PHONE)
        print("------------------------------------------")
        raise Exception(
            "Unable to capture the number passed to the dialer "
            "(no tel:/sip: link, redirect, or dial pad input detected)."
        )

    mismatches = [d for d in dialed_candidates if d != TARGET_PHONE]

    print("Expected number :", TARGET_PHONE)
    print("Number(s) found :", ", ".join(dialed_candidates))

    if mismatches:
        raise Exception(
            f"Wrong phone number sent to dialer. Expected {TARGET_PHONE}, "
            f"got {', '.join(mismatches)}."
        )

    print("------------------------------------------")
    print("TEST PASSED: Dialer preloaded with the lead's phone number.")
    print("------------------------------------------")

    # ==========================================
    # STEP 11: FINAL SUMMARY
    # ==========================================

    print("\n==========================================")
    print("TC-TEL-07: AUTOMATION FINISHED")
    print("Login successful.")
    print("Assigned leads list displayed.")
    print("Target lead verified.")
    print("Call icon clicked.")
    print("Dialer number matches target lead phone.")
    print("Also confirm visually in MicroSIP.")
    print("==========================================")

except TimeoutException:
    print("\nTC-TEL-07: TEST FAILED")
    print("A required element did not appear in time.")
    print("Current URL:", driver.current_url)

except Exception as error:
    print("\nTC-TEL-07: TEST FAILED")
    print("Error type:", type(error).__name__)
    print("Error details:", error)

finally:
    input("\nPress Enter to close the browser...")
    driver.quit()