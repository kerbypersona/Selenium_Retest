from selenium import webdriver
from selenium.webdriver.common.by import By
from selenium.webdriver.common.keys import Keys
from selenium.webdriver.common.action_chains import ActionChains
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC
from selenium.common.exceptions import (
    TimeoutException,
    ElementClickInterceptedException,
    WebDriverException,
)
import time

# ==========================================
# TC-TEL-06: SEND EMAIL WITH EMPTY REQUIRED FIELDS
# exp results: To check system behavior when attempting to send an email without filling required template fields.
# ==========================================

LOGIN_EMAIL = "nagmamahalivan@gmail.com"
LOGIN_PASSWORD = "ABCabc123!"

APP_URL = "https://sortrleaddistribution-client.onrender.com/"

DEFAULT_FROM = "nagmamahalivan@gmail.com"
DEFAULT_TO = "lead0416@demo-business0416.example"
DEFAULT_SUBJECT = "Congratulations! You're Eligible for a Free Hot Water System Upgrade"

# Each scenario leaves one field blank/unfilled in an automated loop
EMPTY_FIELD_LOOP = [
    {"label": "Leave 'From' empty",              "blank": "from"},
    {"label": "Leave 'To' empty",                "blank": "to"},
    {"label": "Leave 'Subject & Text' empty",    "blank": "subject_and_text"},
]

# ==========================================
# BROWSER SETUP
# ==========================================

options = webdriver.ChromeOptions()
options.add_argument("--start-maximized")
options.add_argument("--force-device-scale-factor=1")

driver = webdriver.Chrome(options=options)
wait = WebDriverWait(driver, 60)
short_wait = WebDriverWait(driver, 6)

results = []


# ==========================================
# HELPERS
# ==========================================

def safe_click(element):
    driver.execute_script("arguments[0].scrollIntoView({block: 'center'});", element)
    time.sleep(0.2)
    try:
        element.click()
    except ElementClickInterceptedException:
        driver.execute_script("arguments[0].click();", element)


def set_react_input_value(element, value):
    """Clear and update React-controlled inputs/textareas reliably."""
    safe_click(element)
    element.send_keys(Keys.CONTROL, "a")
    element.send_keys(Keys.BACKSPACE)
    if value:
        element.send_keys(value)
    # Trigger blur/change so React validation sees updated value
    driver.execute_script(
        """
        const el = arguments[0];
        const val = arguments[1];
        const proto = el.tagName === 'TEXTAREA'
            ? window.HTMLTextAreaElement.prototype
            : window.HTMLInputElement.prototype;
        const setter = Object.getOwnPropertyDescriptor(proto, 'value')?.set;
        if (setter) {
            setter.call(el, val);
        }
        el.dispatchEvent(new Event('input', { bubbles: true }));
        el.dispatchEvent(new Event('change', { bubbles: true }));
        el.dispatchEvent(new Event('blur', { bubbles: true }));
        """,
        element,
        value or "",
    )


def is_logged_out():
    return bool(driver.find_elements(By.CSS_SELECTOR, "input[type='email']"))


def login():
    print("\n[Setup] Logging in...")
    driver.get(APP_URL)
    wait.until(EC.visibility_of_element_located((By.CSS_SELECTOR, "input[type='email']"))).send_keys(LOGIN_EMAIL)
    driver.find_element(By.CSS_SELECTOR, "input[type='password']").send_keys(LOGIN_PASSWORD)
    safe_click(driver.find_element(By.XPATH, "//button[normalize-space()='Log In']"))
    wait.until(EC.visibility_of_element_located((By.XPATH, "//*[normalize-space()='DASHBOARD']")))
    print("[Setup] Logged in.")


def open_leads_page():
    print("\n[Setup] Navigating to Leads...")
    leads_nav = wait.until(EC.element_to_be_clickable((By.XPATH, "//*[normalize-space()='Leads']")))
    safe_click(leads_nav)
    wait.until(EC.visibility_of_element_located((By.XPATH, "//*[normalize-space()='ASSIGNED LEADS']")))
    time.sleep(0.8)


def open_email_modal():
    """Click the Email icon on a lead row and verify 'Send An Email' modal opens."""
    email_btn = wait.until(
        EC.element_to_be_clickable(
            (
                By.XPATH,
                "(//div[@role='presentation' or @role='dialog']//button[.//*[@data-testid='AttachEmailIcon']]"
                " | //table//tbody//tr//button[.//*[@data-testid='AttachEmailIcon']]"
                " | //*[@data-testid='AttachEmailIcon']/ancestor::button[1])[last()]",
            )
        )
    )
    safe_click(email_btn)

    short_wait.until(
        lambda d: is_logged_out()
        or d.find_elements(By.XPATH, "//*[normalize-space()='Send An Email']")
    )
    if is_logged_out():
        raise RuntimeError("Clicking Email icon logged the user out instead of opening 'Send An Email'.")

    wait.until(EC.visibility_of_element_located((By.XPATH, "//*[normalize-space()='Send An Email']")))
    time.sleep(0.3)


def get_modal_inputs():
    """Return (from_input, to_input, subject_combobox, text_textarea) inside the email modal."""
    dialog_xpath = "//div[@role='dialog' or contains(@class,'MuiModal-root')]"

    from_el = wait.until(
        EC.presence_of_element_located(
            (
                By.XPATH,
                f"({dialog_xpath}//label[normalize-space()='From']/following::input[1]"
                f" | {dialog_xpath}//input[contains(translate(@name,'FROM','from'),'from')])[1]",
            )
        )
    )
    to_el = wait.until(
        EC.presence_of_element_located(
            (
                By.XPATH,
                f"({dialog_xpath}//label[normalize-space()='To']/following::input[1]"
                f" | {dialog_xpath}//input[contains(translate(@name,'TO','to'),'to')])[1]",
            )
        )
    )
    subject_el = wait.until(
        EC.element_to_be_clickable(
            (
                By.XPATH,
                f"({dialog_xpath}//label[normalize-space()='Subject']/following::*[@role='combobox'][1]"
                f" | {dialog_xpath}//*[@role='combobox'])[1]",
            )
        )
    )
    text_el = wait.until(
        EC.presence_of_element_located(
            (
                By.XPATH,
                f"({dialog_xpath}//label[normalize-space()='Text']/following::textarea[1]"
                f" | {dialog_xpath}//textarea)[1]",
            )
        )
    )
    return from_el, to_el, subject_el, text_el


def select_subject_and_wait_autofill(subject_el, text_el, subject_value):
    """Select a Subject option so the Text field auto-populates."""
    safe_click(subject_el)
    listbox = wait.until(EC.visibility_of_element_located((By.XPATH, "//*[@role='listbox']")))
    time.sleep(0.2)

    options_els = listbox.find_elements(By.XPATH, ".//*[@role='option']")
    chosen = None
    for opt in options_els:
        txt = (driver.execute_script("return arguments[0].textContent;", opt) or "").strip()
        if subject_value.lower() in txt.lower():
            chosen = opt
            break

    if chosen is None:
        non_empty = [
            o for o in options_els
            if (driver.execute_script("return arguments[0].textContent;", o) or "").strip() != ""
        ]
        if non_empty:
            chosen = non_empty[0]

    if chosen is None:
        ActionChains(driver).send_keys(Keys.ESCAPE).perform()
        raise RuntimeError("No Subject options available in dropdown.")

    safe_click(chosen)

    # Wait until the Text field auto-fills after choosing Subject
    try:
        short_wait.until(lambda d: bool((text_el.get_attribute("value") or "").strip()))
    except TimeoutException:
        time.sleep(0.5)


def fill_form_with_one_blank(blank_key):
    """Fill all fields except `blank_key` ('from', 'to', or 'subject_and_text')."""
    from_el, to_el, subject_el, text_el = get_modal_inputs()

    from_val = "" if blank_key == "from" else DEFAULT_FROM
    to_val = "" if blank_key == "to" else DEFAULT_TO

    set_react_input_value(from_el, from_val)
    set_react_input_value(to_el, to_val)

    if blank_key == "subject_and_text":
        # Leave Subject unselected and Text empty
        set_react_input_value(text_el, "")
        print("    -> Left 'Subject & Text' empty.")
    else:
        select_subject_and_wait_autofill(subject_el, text_el, DEFAULT_SUBJECT)
        auto_text = (text_el.get_attribute("value") or "").strip()
        print(f"    -> Selected Subject; Text auto-filled ({len(auto_text)} chars).")


def click_send_and_check():
    """Click SEND and verify whether the app blocks sending or accepts/sends it."""
    send_btn = wait.until(
        EC.element_to_be_clickable(
            (
                By.XPATH,
                "//button[@type='submit' and (normalize-space()='SEND' or normalize-space()='Send')]"
                " | //button[contains(@class,'MuiButton-containedPrimary') and @type='submit']",
            )
        )
    )
    safe_click(send_btn)
    time.sleep(1.0)

    # Check if a success toast/message appeared
    sent_msgs = driver.find_elements(
        By.XPATH,
        "//*[contains(translate(normalize-space(.),'ABCDEFGHIJKLMNOPQRSTUVWXYZ','abcdefghijklmnopqrstuvwxyz'),'email sent') "
        "or contains(translate(normalize-space(.),'ABCDEFGHIJKLMNOPQRSTUVWXYZ','abcdefghijklmnopqrstuvwxyz'),'successfully sent')]",
    )
    email_sent = any(m.is_displayed() for m in sent_msgs)

    modal_still_open = bool(driver.find_elements(By.XPATH, "//*[normalize-space()='Send An Email']"))
    error_els = driver.find_elements(
        By.XPATH,
        "//*[contains(@class,'Mui-error') or "
        "contains(translate(normalize-space(.),'ABCDEFGHIJKLMNOPQRSTUVWXYZ','abcdefghijklmnopqrstuvwxyz'),'required') or "
        "contains(translate(normalize-space(.),'ABCDEFGHIJKLMNOPQRSTUVWXYZ','abcdefghijklmnopqrstuvwxyz'),'empty') or "
        "contains(translate(normalize-space(.),'ABCDEFGHIJKLMNOPQRSTUVWXYZ','abcdefghijklmnopqrstuvwxyz'),'invalid') or "
        "contains(translate(normalize-space(.),'ABCDEFGHIJKLMNOPQRSTUVWXYZ','abcdefghijklmnopqrstuvwxyz'),'error')]",
    )
    visible_errors = [e.text.strip() for e in error_els if e.is_displayed() and e.text.strip()]
    html5_invalid = bool(driver.find_elements(By.CSS_SELECTOR, "input:invalid, textarea:invalid, select:invalid"))

    blocked = (not email_sent) and (modal_still_open or bool(visible_errors) or html5_invalid)
    return blocked, email_sent, visible_errors


def close_modal():
    if driver.find_elements(By.XPATH, "//*[normalize-space()='Send An Email']"):
        ActionChains(driver).send_keys(Keys.ESCAPE).perform()
        time.sleep(0.5)


# ==========================================
# AUTOMATED LOOP EXECUTION
# ==========================================

try:
    print("==========================================")
    print("TC-TEL-06: SEND EMAIL WITH EMPTY REQUIRED FIELDS")
    print("==========================================")

    login()
    open_leads_page()

    for idx, item in enumerate(EMPTY_FIELD_LOOP, start=1):
        label = item["label"]
        blank_key = item["blank"]
        print(f"\n[Loop {idx}/{len(EMPTY_FIELD_LOOP)}] {label}")

        try:
            open_email_modal()
            fill_form_with_one_blank(blank_key)
            blocked, email_sent, errors = click_send_and_check()

            if email_sent:
                print("  -> FAILED: Email was sent despite a required field being empty.")
                results.append((label, "FAILED", "Email sent with missing field."))
            elif blocked:
                detail = f"Blocked & errors shown: {errors}" if errors else "Blocked (modal remained open / field invalid)."
                print(f"  -> PASSED: {detail}")
                results.append((label, "PASSED", detail))
            else:
                print("  -> FAILED: Neither error/block nor clear sent confirmation observed.")
                results.append((label, "FAILED", "Unclear state after clicking SEND."))

        except Exception as err:
            print(f"  -> FAILED: {err}")
            results.append((label, "FAILED", str(err)))
        finally:
            close_modal()

    print("\n==========================================")
    print("TC-TEL-06 LOOP SUMMARY")
    print("==========================================")
    for label, status, detail in results:
        print(f"[{status}] {label} -> {detail}")

    failed = [r for r in results if r[1] != "PASSED"]
    print("------------------------------------------")
    print("OVERALL:", "FAILED" if failed else "PASSED")
    print("------------------------------------------")

except TimeoutException:
    print("\nTC-TEL-06: ERROR - Timed out waiting for an element.")
    print("Current URL:", driver.current_url)

except WebDriverException as err:
    print("\nTC-TEL-06: WEBDRIVER ERROR")
    print(err)

finally:
    input("\nPress Enter to close the browser...")
    driver.quit()