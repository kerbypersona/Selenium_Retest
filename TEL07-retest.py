import os
import re
import sys
import time
from urllib.parse import parse_qs, unquote, urlparse

from selenium import webdriver
from selenium.webdriver.common.by import By
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC
from selenium.common.exceptions import (
    TimeoutException,
    ElementClickInterceptedException,
    NoAlertPresentException,
    StaleElementReferenceException,
)

# ==========================================
# TC-TEL-07: CALL BUTTON
# exp result: System redirects user to dial pad (MicroSIP) preloaded with the lead's phone number.
# ==========================================

# TEST ACCOUNT CREDENTIALS
EMAIL = os.getenv("TEST_EMAIL", "nagmamahalivan@gmail.com")
PASSWORD = os.getenv("TEST_PASSWORD", "ABCabc123!")

# TEST DATA
LEAD_NAME = "Northstar Storage Demo 0416"   # lead whose phone is the target
TARGET_PHONE = "61269310073"                # TC-TEL-07 Test Input: Target Lead Phone

WEBSITE = "https://sortrleaddistribution-client.onrender.com/"

# Optional: set True to also read the MicroSIP dial field with pywinauto
# (pip install pywinauto, Windows only). If the number cannot be read
# automatically, you are asked to check MicroSIP and answer y/n.
CHECK_MICROSIP_WINDOW = False

SCREENSHOT_FILE = "TC-TEL-07_after_call_click.png"

# MUI icon test ids that a "Call" action may use
CALL_ICON_TESTIDS = [
    "CallIcon",
    "PhoneIcon",
    "PhoneEnabledIcon",
    "PhoneInTalkIcon",
    "LocalPhoneIcon",
    "PhoneForwardedIcon",
]

# Inputs that belong to an in-app dial pad
DIALPAD_SELECTOR = (
    "input[type='tel'], [class*='dialpad' i] input, [class*='dialer' i] input, "
    "[data-testid*='dial' i] input, input[aria-label*='dial' i], "
    "input[placeholder*='dial' i]"
)

DIAL_SCHEME = re.compile(r"^(tel|sip|callto):", re.I)

# Records tel:/sip:/callto: links that the page opens from JavaScript,
# which never show up in driver.current_url
DIAL_HOOK_JS = """
window.__dialed = [];
if (window.__dialHook) return;
window.__dialHook = true;

const record = url => {
    const value = String(url || '');
    if (/^(tel|sip|callto):/i.test(value) && !window.__dialed.includes(value)) {
        window.__dialed.push(value);
    }
};

const originalOpen = window.open;
window.open = function (url, ...rest) {
    record(url);
    return originalOpen.call(this, url, ...rest);
};

const originalClick = HTMLAnchorElement.prototype.click;
HTMLAnchorElement.prototype.click = function () {
    record(this.getAttribute('href'));
    return originalClick.call(this);
};

document.addEventListener('click', event => {
    const link = event.target.closest && event.target.closest('a[href]');
    if (link) record(link.getAttribute('href'));
}, true);

if (window.navigation) {
    window.navigation.addEventListener('navigate', event => record(event.destination.url));
}
"""


# ==========================================
# HELPERS
# ==========================================

def xpath_literal(text):
    """Safely build an XPath string literal containing single and/or double quotes."""
    if "'" not in text:
        return f"'{text}'"
    if '"' not in text:
        return f'"{text}"'
    parts = text.split("'")
    return "concat(" + ", \"'\", ".join(f"'{p}'" for p in parts) + ")"


def digits_only(value: str) -> str:
    """Strip everything except digits (spaces, +, -, parentheses)."""
    return re.sub(r"\D", "", value or "")


def number_from_url(url: str):
    """
    Return the phone number carried by a URL, or None if it carries none.
    Handles tel:/sip:/callto: links and web dialer query parameters.
    """
    url = (url or "").strip()
    if DIAL_SCHEME.match(url):
        target = unquote(DIAL_SCHEME.sub("", url)).lstrip("/")
        # Drop the SIP domain and any parameters such as ;ext= or ?body=
        return digits_only(re.split(r"[@;?]", target)[0])

    query = parse_qs(urlparse(url).query)
    for key in ("phone", "number", "tel", "dial"):
        if key in query:
            return digits_only(query[key][0])
    return None


def is_logged_out(drv):
    """Detect if clicking an action unexpectedly redirected to the login screen."""
    return bool(drv.find_elements(By.CSS_SELECTOR, 'input[type="password"]'))


def find_call_control(row):
    """Return the clickable Call control (button/anchor) inside the lead row."""
    # 1) By MUI icon test id
    for testid in CALL_ICON_TESTIDS:
        icons = row.find_elements(By.CSS_SELECTOR, f'svg[data-testid="{testid}"]')
        if icons:
            for xp in ("./ancestor::a[1]", "./ancestor::button[1]"):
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


def dialpad_values(drv):
    """Return {element id: value} for visible, filled dial pad inputs."""
    values = {}
    for field in drv.find_elements(By.CSS_SELECTOR, DIALPAD_SELECTOR):
        try:
            value = field.get_attribute("value") or ""
            if field.is_displayed() and digits_only(value):
                values[field.id] = value
        except StaleElementReferenceException:
            continue
    return values


def read_microsip_dial_field():
    """Try to read the number typed in MicroSIP's dial box (Windows + pywinauto)."""
    try:
        from pywinauto import Desktop
    except ImportError:
        print("pywinauto is not installed, skipping the automatic MicroSIP check.")
        return None

    try:
        window = Desktop(backend="uia").window(title_re=".*MicroSIP.*")
        window.wait("exists", timeout=10)
        # MicroSIP's dial box is usually a ComboBox, so check both control types
        for control_type in ("ComboBox", "Edit"):
            for control in window.descendants(control_type=control_type):
                text = (control.window_text() or "").strip()
                if len(digits_only(text)) >= 6:
                    return text
    except Exception as err:
        print("Could not read MicroSIP window:", type(err).__name__, err)

    return None


def confirm_manually():
    """Ask the tester to check MicroSIP. Return True only on an explicit yes."""
    print("------------------------------------------")
    print("Could not read the dialed number automatically.")
    print("Check the MicroSIP window now.")
    try:
        answer = input(f"Does MicroSIP show {TARGET_PHONE}? (y/n): ")
    except EOFError:
        raise Exception("Unable to capture the dialed number, and no manual answer was given.")
    return answer.strip().lower() in ("y", "yes")


# ==========================================
# TEST EXECUTION
# ==========================================

driver = None
exit_code = 1

try:
    print()
    print("==========================================")
    print("TC-TEL-07: CALL BUTTON")
    print("==========================================")

    # STEP 1: CONFIGURE CHROME
    options = webdriver.ChromeOptions()
    options.add_argument("--start-maximized")
    options.add_argument("--force-device-scale-factor=1")

    driver = webdriver.Chrome(options=options)
    wait = WebDriverWait(driver, 60, ignored_exceptions=[StaleElementReferenceException])

    # STEP 2: OPEN APPLICATION
    print("\nStep 1: Opening application...")
    driver.get(WEBSITE)

    # STEP 3: LOG IN
    print("\nStep 2: Logging in...")

    wait.until(
        EC.visibility_of_element_located((By.CSS_SELECTOR, 'input[type="email"]'))
    ).send_keys(EMAIL)

    driver.find_element(By.CSS_SELECTOR, 'input[type="password"]').send_keys(PASSWORD)
    wait.until(
        EC.element_to_be_clickable((By.XPATH, "//button[normalize-space()='Log In']"))
    ).click()

    wait.until(
        EC.visibility_of_element_located((By.XPATH, "//*[normalize-space()='DASHBOARD']"))
    )

    print("TEST PASSED: Login successful.")

    # STEP 4: NAVIGATE TO ASSIGNED LEADS
    print("\nStep 3: Navigating to Assigned Leads...")

    wait.until(
        EC.element_to_be_clickable((By.CSS_SELECTOR, 'a.ps-menu-button[href="/AgentLeads"]'))
    ).click()

    wait.until(
        EC.visibility_of_element_located((By.XPATH, "//*[normalize-space()='ASSIGNED LEADS']"))
    )

    print("TEST PASSED: List of leads displays.")

    # STEP 5: SEARCH FOR TARGET LEAD
    print("\nStep 4: Searching for target lead...")

    search_box = wait.until(
        EC.visibility_of_element_located((By.CSS_SELECTOR, 'input[placeholder="Search"]'))
    )
    search_box.clear()
    search_box.send_keys(LEAD_NAME)

    target_row_xpath = (
        "//*[@role='row' and " f".//*[normalize-space()={xpath_literal(LEAD_NAME)}]]"
    )

    wait.until(EC.visibility_of_element_located((By.XPATH, target_row_xpath)))
    time.sleep(1)  # let the filtered table finish re-rendering

    print("TEST PASSED: Target lead found.")

    # STEP 6: VERIFY PHONE SHOWN IN THE LEADS LIST
    print("\nStep 5: Verifying phone number shown in the lead row...")

    row_text = wait.until(lambda d: d.find_element(By.XPATH, target_row_xpath).text)

    if any(digits_only(line) == TARGET_PHONE for line in re.split(r"[\n\t]", row_text)):
        print("TEST PASSED: Lead row shows the target phone:", TARGET_PHONE)
    else:
        print("WARNING: Target phone not found in the lead row text.")
        print("Row text:", row_text.replace("\n", " | "))

    # STEP 7: LOCATE CALL ICON
    print("\nStep 6: Locating Call icon...")

    try:
        call_control = wait.until(
            lambda d: find_call_control(d.find_element(By.XPATH, target_row_xpath))
        )
    except TimeoutException:
        raise Exception("Could not find the Call icon/button in the target lead row.")

    print("Call icon located.")

    control_href = call_control.get_attribute("href") or ""

    # STEP 8: CLICK CALL ICON & CHECK FOR LOGOUT
    print("\nStep 7: Clicking Call icon...")

    original_handle = driver.current_window_handle
    handles_before = set(driver.window_handles)
    url_before = driver.current_url
    dialpad_before = dialpad_values(driver)

    driver.execute_script(DIAL_HOOK_JS)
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

    time.sleep(3)  # allow redirect / protocol handler / new tab to fire

    # Handle a possible JavaScript alert/confirm
    try:
        alert = driver.switch_to.alert
        print("Alert text:", alert.text)
        alert.accept()
        time.sleep(1)
    except NoAlertPresentException:
        pass

    # Guard against regression where a click logs the user out
    if is_logged_out(driver):
        raise Exception("Clicking the Call icon caused an unexpected logout.")

    # STEP 9: DETERMINE THE NUMBER SENT TO THE DIALER
    print("\nStep 8: Determining the number passed to the dialer...")

    found = []  # (source, number)

    def add_url(source, url):
        number = number_from_url(url)
        if number is not None:
            print(f"{source}: {url}")
            found.append((source, number))

    # a) href on the control itself
    add_url("Call control href", control_href)

    # b) tel:/sip: links opened from JavaScript
    for url in driver.execute_script("return window.__dialed || [];"):
        add_url("Link opened by the page", url)

    # c) a new tab/window
    for handle in set(driver.window_handles) - handles_before:
        driver.switch_to.window(handle)
        add_url("New tab", driver.current_url)
        driver.switch_to.window(original_handle)

    # d) same-tab redirect
    if driver.current_url != url_before:
        print("Redirected URL:", driver.current_url)
        add_url("Redirect", driver.current_url)

    # e) in-app dial pad that appeared or changed after the click
    for element_id, value in dialpad_values(driver).items():
        if dialpad_before.get(element_id) != value:
            print("Dial pad input value:", value)
            found.append(("Dial pad", digits_only(value)))

    # f) MicroSIP desktop window (optional)
    if CHECK_MICROSIP_WINDOW:
        microsip_text = read_microsip_dial_field()
        if microsip_text:
            print("MicroSIP dial field:", microsip_text)
            found.append(("MicroSIP", digits_only(microsip_text)))

    # STEP 10: VERIFY EXPECTED RESULT
    print("\nStep 9: Verifying preloaded phone number...")

    driver.save_screenshot(SCREENSHOT_FILE)
    print("Screenshot saved:", SCREENSHOT_FILE)

    if found:
        print("Expected number :", TARGET_PHONE)
        for source, number in found:
            print(f"Found ({source}): {number or '(empty)'}")

        mismatches = sorted({n or "(empty)" for _, n in found if n != TARGET_PHONE})
        if mismatches:
            raise Exception(
                f"Wrong phone number sent to dialer. Expected {TARGET_PHONE}, "
                f"got {', '.join(mismatches)}."
            )
        verification = "automatic"
    elif confirm_manually():
        verification = "manual"
    else:
        raise Exception(f"Tester reported that MicroSIP does not show {TARGET_PHONE}.")

    # STEP 11: FINAL SUMMARY


    print("\n===================================")
    print("TC-TEL-07 SUMMARY")
    print("===================================")
    print("\n==========================================")
    print("TC-TEL-07: TEST PASSED")
    print("Login successful.")
    print("Assigned leads list displayed.")
    print("Target lead found.")
    print("Call icon clicked.")
    print(f"Dialer number matches target lead phone ({verification} check).")
    if verification == "automatic":
        print("Also confirm visually in MicroSIP.")
    print("==========================================")
    exit_code = 0

except TimeoutException:
    print("\nTC-TEL-07: TEST FAILED")
    print("A required element did not appear in time.")
    if driver:
        print("Current URL:", driver.current_url)

except Exception as error:
    print("\nTC-TEL-07: TEST FAILED")
    print("Error type:", type(error).__name__)
    print("Error details:", error)

finally:
    if driver:
        try:
            input("\nPress Enter to close the browser...")
        except EOFError:
            pass
        driver.quit()

sys.exit(exit_code)
