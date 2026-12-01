from pathlib import Path
import os
import re
import sys
import time

from selenium import webdriver
from selenium.webdriver.common.by import By
from selenium.webdriver.common.keys import Keys
from selenium.webdriver.common.action_chains import ActionChains
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC
from selenium.common.exceptions import (
    TimeoutException,
    ElementClickInterceptedException,
    StaleElementReferenceException,
    WebDriverException,
)

# ==========================================
# TC-TEL-06: EMAIL FORM WITH EMPTY REQUIRED FIELDS
# Opens the "Send An Email" modal, leaves required fields empty
# (including ALL fields empty) and verifies the form state.
# Send is clicked only after the empty fields are confirmed.
# The system should NOT send the email; it should block it / show validation.
# ==========================================

LOGIN_EMAIL = os.getenv("TEST_EMAIL", "nagmamahalivan@gmail.com")
LOGIN_PASSWORD = os.getenv("TEST_PASSWORD", "ABCabc123!")

APP_URL = "https://sortrleaddistribution-client.onrender.com/"

# Target lead used to open the "Send An Email" modal
LEAD_NAME = "Northstar Storage Demo 0416"

DEFAULT_FROM = "nagmamahalivan@gmail.com"
DEFAULT_TO = "lead0416@demo-business0416.example"

# Matched as a substring (avoids straight vs curly apostrophe issues)
SUBJECT_KEYWORD = "Free Hot Water System Upgrade"

SCREENSHOT_DIR = Path("tc_tel_06_screenshots")

# Each scenario lists which fields are left EMPTY.
#   from / to / subject / text -> field left blank
EMPTY_FIELD_LOOP = [
    {"label": "Leave 'From' empty",
     "blank": {"from"}},
    {"label": "Leave 'To' empty",
     "blank": {"to"}},
    {"label": "Leave 'Subject & Text' empty",
     "blank": {"subject", "text"}},
    {"label": "Leave 'Text' empty (Subject selected, message cleared)",
     "blank": {"text"}},
    {"label": "Leave ALL fields empty (From, To, Subject, Text)",
     "blank": {"from", "to", "subject", "text"}},
]

# ==========================================
# BROWSER SETUP
# ==========================================

options = webdriver.ChromeOptions()
options.add_argument("--start-maximized")
options.add_argument("--force-device-scale-factor=1")

driver = webdriver.Chrome(options=options)
# Ignore stale elements while waiting, because React re-renders the page
wait = WebDriverWait(driver, 60, ignored_exceptions=[StaleElementReferenceException])
short_wait = WebDriverWait(driver, 10, ignored_exceptions=[StaleElementReferenceException])

results = []


# ==========================================
# GENERIC HELPERS
# ==========================================

def xpath_literal(text):
    if "'" not in text:
        return f"'{text}'"
    if '"' not in text:
        return f'"{text}"'
    parts = text.split("'")
    return "concat(" + ", \"'\", ".join(f"'{p}'" for p in parts) + ")"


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
    driver.execute_script(
        """
        const el = arguments[0];
        const val = arguments[1];
        const proto = el.tagName === 'TEXTAREA'
            ? window.HTMLTextAreaElement.prototype
            : window.HTMLInputElement.prototype;
        const setter = Object.getOwnPropertyDescriptor(proto, 'value')?.set;
        if (setter) { setter.call(el, val); }
        el.dispatchEvent(new Event('input', { bubbles: true }));
        el.dispatchEvent(new Event('change', { bubbles: true }));
        el.dispatchEvent(new Event('blur', { bubbles: true }));
        """,
        element,
        value or "",
    )


def set_field(element, value):
    """Set a field to `value`. Return False if it must be emptied but is locked."""
    editable = element.is_enabled() and not element.get_attribute("readonly")
    if not editable:
        # A locked field with a prefilled value is fine unless it must be blank
        return bool(value) or not element.get_attribute("value")

    set_react_input_value(element, value)
    return True


def is_logged_out():
    # Check the password box: the email modal may also contain email-type inputs
    return bool(driver.find_elements(By.CSS_SELECTOR, "input[type='password']"))


def login():
    print("\n[Setup] Logging in...")
    driver.get(APP_URL)
    wait.until(
        EC.visibility_of_element_located((By.CSS_SELECTOR, "input[type='email']"))
    ).send_keys(LOGIN_EMAIL)
    driver.find_element(By.CSS_SELECTOR, "input[type='password']").send_keys(LOGIN_PASSWORD)
    safe_click(driver.find_element(By.XPATH, "//button[normalize-space()='Log In']"))
    wait.until(
        EC.visibility_of_element_located((By.XPATH, "//*[normalize-space()='DASHBOARD']"))
    )
    print("[Setup] Logged in.")


# ==========================================
# LEADS PAGE / MODAL NAVIGATION
# ==========================================

def ensure_leads_page():
    if is_logged_out():
        login()
    if "AgentLeads" not in driver.current_url:
        leads_nav = wait.until(
            EC.element_to_be_clickable((By.CSS_SELECTOR, 'a.ps-menu-button[href="/AgentLeads"]'))
        )
        safe_click(leads_nav)
    wait.until(
        EC.visibility_of_element_located((By.XPATH, "//*[normalize-space()='ASSIGNED LEADS']"))
    )
    time.sleep(0.5)


def find_target_row():
    search_box = wait.until(
        EC.visibility_of_element_located((By.CSS_SELECTOR, 'input[placeholder="Search"]'))
    )
    set_react_input_value(search_box, LEAD_NAME)

    row_xpath = (
        "//*[@role='row' and "
        f".//*[normalize-space()={xpath_literal(LEAD_NAME)}]]"
    )

    def row_with_email(d):
        for row in d.find_elements(By.XPATH, row_xpath):
            if row.is_displayed() and DEFAULT_TO.lower() in row.text.lower():
                return row
        return False

    try:
        return wait.until(row_with_email)
    except TimeoutException:
        raise RuntimeError(
            f"No row found for '{LEAD_NAME}' with the email {DEFAULT_TO}."
        )


def modal_is_open():
    try:
        return any(
            e.is_displayed()
            for e in driver.find_elements(By.XPATH, "//*[normalize-space()='Send An Email']")
        )
    except StaleElementReferenceException:
        return False


def get_modal_root():
    """Return the container element that holds the whole 'Send An Email' form."""
    heading = wait.until(
        EC.visibility_of_element_located((By.XPATH, "//*[normalize-space()='Send An Email']"))
    )
    root = driver.execute_script(
        """
        let el = arguments[0];
        while (el && el !== document.body) {
            if (el.querySelector('textarea') && el.querySelector('button[type="submit"]')) {
                return el;
            }
            el = el.parentElement;
        }
        return null;
        """,
        heading,
    )
    if root is None:
        raise RuntimeError("Could not locate the 'Send An Email' form container.")
    return root


def open_email_modal():
    """Find the target lead, click its Email icon and wait for the modal."""
    ensure_leads_page()
    row = find_target_row()

    email_btn = row.find_element(
        By.XPATH, ".//*[@data-testid='AttachEmailIcon']/ancestor::button[1]"
    )
    safe_click(email_btn)

    short_wait.until(lambda d: is_logged_out() or modal_is_open())
    if is_logged_out():
        raise RuntimeError(
            "Clicking Email icon logged the user out instead of opening 'Send An Email'."
        )
    time.sleep(0.4)


def get_modal_fields():
    """Return dict with root, from, to, subject (combobox) and text (textarea)."""
    root = get_modal_root()

    candidates = []
    for el in root.find_elements(By.CSS_SELECTOR, "input"):
        itype = (el.get_attribute("type") or "text").lower()
        if itype in ("hidden", "checkbox", "radio", "file", "submit", "button"):
            continue
        if el.get_attribute("aria-hidden") == "true" or el.get_attribute("role") == "combobox":
            continue
        if "nativeInput" in (el.get_attribute("class") or ""):
            continue
        candidates.append(el)

    from_el = to_el = None
    for el in candidates:
        label_text = driver.execute_script(
            "return Array.from(arguments[0].labels || []).map(l => l.textContent).join(' ');",
            el,
        ) or ""
        key = " ".join(
            [
                el.get_attribute("name") or "",
                el.get_attribute("id") or "",
                el.get_attribute("placeholder") or "",
                el.get_attribute("aria-label") or "",
                label_text,
            ]
        ).lower()
        if from_el is None and "from" in key:
            from_el = el
        elif to_el is None and re.search(r"(^|[^a-z])to([^a-z]|$)|recipient|toemail", key):
            to_el = el

    remaining = [e for e in candidates if e != from_el and e != to_el]
    if to_el is None:
        match = next(
            (e for e in remaining if (e.get_attribute("value") or "") == DEFAULT_TO), None
        )
        if match is not None:
            to_el = match
            remaining.remove(match)
    if from_el is None and remaining:
        from_el = remaining.pop(0)
    if to_el is None and remaining:
        to_el = remaining.pop(0)

    if from_el is None or to_el is None:
        raise RuntimeError("Could not identify the 'From' and 'To' inputs in the modal.")

    subject_el = root.find_element(By.CSS_SELECTOR, "[role='combobox']")
    text_el = root.find_element(By.CSS_SELECTOR, "textarea[name='text']")

    return {"root": root, "from": from_el, "to": to_el, "subject": subject_el, "text": text_el}


def field_value(fields, name):
    """Return the trimmed value of a field ('' when empty)."""
    if name == "subject":
        # MUI Select keeps the real value in a hidden input. The visible box may
        # show a placeholder or an invisible zero-width space when empty.
        native = fields["root"].find_elements(By.CSS_SELECTOR, "input.MuiSelect-nativeInput")
        if native:
            return (native[0].get_attribute("value") or "").strip()
        return (fields["subject"].text or "").replace("\u200b", "").strip()
    return (fields[name].get_attribute("value") or "").strip()


def select_subject_and_wait_autofill():
    """Pick a Subject option so the Text field auto-populates with the template."""
    fields = get_modal_fields()
    safe_click(fields["subject"])
    listbox = wait.until(EC.visibility_of_element_located((By.XPATH, "//*[@role='listbox']")))
    time.sleep(0.2)

    option_els = listbox.find_elements(By.XPATH, ".//*[@role='option']")

    def text_of(opt):
        return (driver.execute_script("return arguments[0].textContent;", opt) or "").strip()

    chosen = next((o for o in option_els if SUBJECT_KEYWORD.lower() in text_of(o).lower()), None)
    if chosen is None:
        chosen = next(
            (o for o in option_els if text_of(o).replace("\u200b", "")), None
        )
    if chosen is None:
        ActionChains(driver).send_keys(Keys.ESCAPE).perform()
        raise RuntimeError("No Subject options available in dropdown.")

    safe_click(chosen)
    short_wait.until(EC.invisibility_of_element_located((By.XPATH, "//*[@role='listbox']")))

    try:
        short_wait.until(lambda d: field_value(get_modal_fields(), "text"))
    except TimeoutException:
        raise RuntimeError("Text field did not auto-populate after selecting a Subject.")


def fill_form(scenario):
    """Fill the form for a scenario. Return the fields that could not be emptied."""
    blank = scenario["blank"]
    locked = set()

    fields = get_modal_fields()
    for name, default in (("from", DEFAULT_FROM), ("to", DEFAULT_TO)):
        if not set_field(fields[name], "" if name in blank else default):
            locked.add(name)

    if "subject" not in blank:
        select_subject_and_wait_autofill()

    # Re-fetch after possible re-render, then clear Text when required
    if "text" in blank:
        if not set_field(get_modal_fields()["text"], ""):
            locked.add("text")

    return locked


def verify_form(scenario, locked):
    """Check that blank fields are empty and all other fields are filled."""
    time.sleep(0.5)  # give the app a moment in case it restores a value
    fields = get_modal_fields()
    values = {n: field_value(fields, n) for n in ("from", "to", "subject", "text")}

    print(
        "    -> Form state: "
        f"From='{values['from']}', "
        f"To='{values['to']}', "
        f"Subject='{values['subject'] or '(none)'}', "
        f"Text={len(values['text'])} chars"
    )

    problems = []
    for name, value in values.items():
        if name in locked:
            continue
        if name in scenario["blank"] and value:
            problems.append(f"'{name}' should be empty but has a value")
        elif name not in scenario["blank"] and not value:
            problems.append(f"'{name}' should be filled but is empty")

    if problems:
        return "FAILED", "; ".join(problems)
    if locked:
        return "SKIPPED", (
            f"Read-only/disabled field(s) could not be emptied: {', '.join(sorted(locked))}"
        )
    return "PASSED", "Form set up as expected."


# ==========================================
# SEND + OBSERVE SYSTEM BEHAVIOR
# ==========================================

OBSERVE_JS = """
const root = arguments[0];
const visible = el => {
  const r = el.getBoundingClientRect();
  const s = getComputedStyle(el);
  return r.width > 0 && r.height > 0 && s.visibility !== 'hidden' && s.display !== 'none';
};
const sel = "[role='alert'], .MuiAlert-root, .MuiSnackbar-root, .Toastify__toast, " +
            ".swal2-popup, .MuiFormHelperText-root";
const messages = [];
document.querySelectorAll(sel).forEach(el => {
  if (!visible(el)) return;
  const t = (el.innerText || '').trim();
  if (t && t.length < 300 && !messages.includes(t)) messages.push(t);
});
const invalid = [];
let flagged = 0;
if (root) {
  root.querySelectorAll(':invalid').forEach(el => {
    if (el.validationMessage) {
      invalid.push((el.name || el.id || el.tagName) + ': ' + el.validationMessage);
    }
  });
  root.querySelectorAll('.Mui-error, [aria-invalid="true"]').forEach(el => {
    if (visible(el)) flagged += 1;
  });
}
return {messages: messages, invalid: invalid, flagged: flagged};
"""


def observe(root):
    return driver.execute_script(OBSERVE_JS, root)


def looks_like_sent(text):
    t = text.lower()
    if "not sent" in t or "failed" in t or "unable" in t:
        return False
    return "email sent" in t or "sent successfully" in t or "successfully sent" in t


def click_send_and_check():
    """Click Send and report how the system behaved: dict(verdict, detail)."""
    root = get_modal_root()
    send_btn = root.find_element(By.XPATH, ".//button[@type='submit']")
    baseline = set(observe(root)["messages"])

    if not send_btn.is_enabled():
        return {
            "verdict": "PASSED",
            "detail": "Send button is disabled while required fields are empty (blocked client-side).",
        }

    safe_click(send_btn)

    new_messages, invalid, flagged = [], [], 0
    sent = False
    deadline = time.time() + 4

    while time.time() < deadline:
        time.sleep(0.5)
        obs = observe(get_modal_root() if modal_is_open() else None)
        for m in obs["messages"]:
            if m not in baseline and m not in new_messages:
                new_messages.append(m)
        invalid = obs["invalid"] or invalid
        flagged = max(flagged, obs["flagged"])
        if any(looks_like_sent(m) for m in new_messages):
            sent = True
            break

    still_open = modal_is_open()

    if sent:
        return {
            "verdict": "FAILED",
            "detail": f"Email was SENT despite empty/unfilled required field(s). Message: {new_messages}",
        }

    if new_messages or invalid or flagged:
        parts = []
        if new_messages:
            parts.append(f"messages={new_messages}")
        if invalid:
            parts.append(f"browser validation={invalid}")
        if flagged:
            parts.append(f"{flagged} field(s) flagged invalid")
        return {"verdict": "PASSED", "detail": "Blocked with validation feedback: " + "; ".join(parts)}

    if still_open:
        return {
            "verdict": "PASSED",
            "detail": "Blocked: modal stayed open and nothing was sent (WARNING: no validation message was shown).",
        }

    return {
        "verdict": "FAILED",
        "detail": "Unclear: modal closed with no error and no sent confirmation.",
    }


def close_modal():
    """Close the modal; fall back to Cancel/Close, then a page refresh."""
    try:
        if modal_is_open():
            ActionChains(driver).send_keys(Keys.ESCAPE).perform()
            time.sleep(0.6)
        if modal_is_open():
            buttons = get_modal_root().find_elements(
                By.XPATH,
                ".//button[normalize-space()='Cancel' or normalize-space()='Close' "
                "or @aria-label='close' or @aria-label='Close']",
            )
            if buttons:
                safe_click(buttons[0])
                time.sleep(0.6)
        if modal_is_open():
            driver.refresh()
            time.sleep(2)
    except Exception as err:
        print("    (close_modal warning:", err, ")")


def take_screenshot(index, label):
    try:
        SCREENSHOT_DIR.mkdir(exist_ok=True)
        safe = re.sub(r"[^A-Za-z0-9]+", "_", label).strip("_")[:60]
        path = SCREENSHOT_DIR / f"{index:02d}_{safe}.png"
        driver.save_screenshot(str(path))
        print(f"    -> Screenshot: {path}")
    except Exception as err:
        print("    (screenshot warning:", err, ")")


# ==========================================
# AUTOMATED LOOP EXECUTION
# ==========================================

exit_code = 0

try:
    print("==========================================")
    print("TC-TEL-06: SEND EMAIL WITH EMPTY REQUIRED FIELDS")
    print("==========================================")

    login()
    ensure_leads_page()

    for idx, scenario in enumerate(EMPTY_FIELD_LOOP, start=1):
        label = scenario["label"]
        print(f"\n[Loop {idx}/{len(EMPTY_FIELD_LOOP)}] {label}")

        try:
            open_email_modal()
            locked = fill_form(scenario)
            status, detail = verify_form(scenario, locked)
            # Click Send only when the required fields are confirmed empty
            if status == "PASSED":
                outcome = click_send_and_check()
                status, detail = outcome["verdict"], outcome["detail"]
            take_screenshot(idx, label)

            print(f"  -> {status}: {detail}")
            results.append((label, status, detail))

        except Exception as err:
            print(f"  -> FAILED: {type(err).__name__}: {err}")
            take_screenshot(idx, label + " error")
            results.append((label, "FAILED", f"{type(err).__name__}: {err}"))
        finally:
            close_modal()

    print("\n==========================================")
    print("TC-TEL-06 LOOP SUMMARY")
    print("==========================================")
    for label, status, detail in results:
        print(f"[{status}] {label}\n        {detail}")

    failed = [r for r in results if r[1] == "FAILED"]
    skipped = [r for r in results if r[1] == "SKIPPED"]
    print("------------------------------------------")
    print("OVERALL:", "FAILED" if failed else "PASSED")
    if skipped:
        print(f"({len(skipped)} scenario(s) skipped: field could not be emptied)")
    print("------------------------------------------")
    exit_code = 1 if failed else 0

except TimeoutException:
    print("\nTC-TEL-06: ERROR - Timed out waiting for an element.")
    print("Current URL:", driver.current_url)
    exit_code = 1

except WebDriverException as err:
    print("\nTC-TEL-06: WEBDRIVER ERROR")
    print(err)
    exit_code = 1

finally:
    # Keep the browser open so you can inspect the result.
    # Set KEEP_BROWSER_OPEN=0 (e.g. for CI runs) to close it automatically.
    if os.getenv("KEEP_BROWSER_OPEN", "1") == "1":
        try:
            input("\nPress Enter to close the browser...")
        except EOFError:
            pass
    driver.quit()

sys.exit(exit_code)
