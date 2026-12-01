from selenium import webdriver
from selenium.webdriver.common.by import By
from selenium.webdriver.common.keys import Keys
from selenium.webdriver.common.action_chains import ActionChains
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC
from selenium.common.exceptions import (
    TimeoutException,
    ElementClickInterceptedException,
    NoSuchElementException,
    WebDriverException,
)
import time

# ==========================================
# TC-LG-02: ADD LEAD WITH EMPTY REQUIRED FIELD
# # exp. result: To check system validation when required fields are missing during lead creation.
# ==========================================

EMAIL = "bsitgroup3@gmail.com"
PASSWORD = "ABCabc123!"

URL = "https://sortrleaddistribution-client.onrender.com/"

# Valid baseline data from TC-LG-02 test input
VALID_DATA = {
    "name": "Kerby",
    "type": "Salon",
    "phonenumber": "1234 456 789",
    "streetaddress": "Delapasss",
    "city": "San Fernando",
    "postcode": "2000",
    "emailaddress": "kerbaby@indieschool.edu.au",
}

# Fields rendered as Material UI dropdowns instead of text inputs
DROPDOWN_FIELDS = ["type"]

# Scenarios derived from TC-LG-02 test inputs and notes
SCENARIOS = [
    {"label": "Name blank",     "blank": "name",         "required": True},
    {"label": "Type blank",     "blank": "type",         "required": True},
    {"label": "Phone blank",    "blank": "phonenumber",  "required": True},
    {"label": "Address blank",  "blank": "streetaddress","required": True},
    {"label": "City blank",     "blank": "city",         "required": True},
    {"label": "Postcode blank", "blank": "postcode",     "required": True},
    {"label": "Email blank",    "blank": "emailaddress", "required": True},
    # Check the form when every required field is empty at the same time.
    {"label": "All required fields blank", "blank": "ALL", "required": True},
]

ADD_LEAD_XPATH = "//*[normalize-space()='Add New Lead']"
LEADS_MENU_XPATH = (
    "//li[contains(@class,'ps-menuitem-root')]"
    "[.//*[normalize-space()='Leads']]"
)
SUBMIT_BUTTON_XPATH = "//button[@type='submit']"
SUCCESS_XPATH = (
    "//*[contains(translate(normalize-space(.), 'ABCDEFGHIJKLMNOPQRSTUVWXYZ', "
    "'abcdefghijklmnopqrstuvwxyz'), 'new lead added') or "
    "contains(translate(normalize-space(.), 'ABCDEFGHIJKLMNOPQRSTUVWXYZ', "
    "'abcdefghijklmnopqrstuvwxyz'), 'lead added') or "
    "contains(translate(normalize-space(.), 'ABCDEFGHIJKLMNOPQRSTUVWXYZ', "
    "'abcdefghijklmnopqrstuvwxyz'), 'added successfully')]"
    "[not(*)]"
)

# ==========================================
# SETUP
# ==========================================

options = webdriver.ChromeOptions()
options.add_argument("--start-maximized")
options.add_argument("--disable-dev-shm-usage")
options.add_argument("--disable-gpu")
options.add_argument("--disable-extensions")
options.add_argument("--no-first-run")

driver = webdriver.Chrome(options=options)
wait = WebDriverWait(driver, 60)
short_wait = WebDriverWait(driver, 6)

results = []  # (label, status, note)


# ==========================================
# HELPERS
# ==========================================

def safe_click(element):
    driver.execute_script("arguments[0].scrollIntoView({block: 'center'});", element)
    time.sleep(0.3)
    try:
        element.click()
    except ElementClickInterceptedException:
        driver.execute_script("arguments[0].click();", element)


def clear_and_type(element, value):
    """Clear a React-controlled input reliably, then type the value (if any)."""
    try:
        element.click()
    except ElementClickInterceptedException:
        driver.execute_script("arguments[0].focus();", element)
    element.send_keys(Keys.CONTROL, "a")
    element.send_keys(Keys.BACKSPACE)
    if value:
        element.send_keys(value)


def find_dropdown(field_name):
    """Find the Material UI combobox for a field by its input name."""
    try:
        return driver.find_element(
            By.XPATH,
            f"//input[@name='{field_name}']/preceding-sibling::*[@role='combobox']",
        )
    except NoSuchElementException:
        boxes = driver.find_elements(By.CSS_SELECTOR, '[role="combobox"]')
        index = DROPDOWN_FIELDS.index(field_name)
        return boxes[index]


def set_dropdown(field_name, value):
    """Select a value in a Material UI dropdown. Pass '' to unselect/clear."""
    dropdown = find_dropdown(field_name)
    current = (dropdown.text or "").strip()

    if value and current == value:
        return True
    if not value and current in ("", "Choose One", "Select Type"):
        return True

    safe_click(dropdown)
    wait.until(EC.visibility_of_element_located((By.XPATH, "//ul[@role='listbox']")))

    if value:
        option_xpath = (
            f"//ul[@role='listbox']//li[@data-value='{value}' "
            f"or normalize-space()='{value}' "
            f"or @data-value='{value}s' "
            f"or normalize-space()='{value}s']"
        )
    else:
        option_xpath = (
            "//ul[@role='listbox']//li[@data-value='' "
            "or normalize-space()='Choose One' "
            "or contains(translate(normalize-space(.), 'ABCDEFGHIJKLMNOPQRSTUVWXYZ', "
            "'abcdefghijklmnopqrstuvwxyz'), 'select')]"
        )

    options_found = driver.find_elements(By.XPATH, option_xpath)
    if options_found:
        driver.execute_script("arguments[0].click();", options_found[0])
    else:
        driver.switch_to.active_element.send_keys(Keys.ESCAPE)

    try:
        WebDriverWait(driver, 5).until(
            EC.invisibility_of_element_located((By.XPATH, "//ul[@role='listbox']"))
        )
    except TimeoutException:
        driver.switch_to.active_element.send_keys(Keys.ESCAPE)
        time.sleep(0.5)
    return True


def modal_is_open():
    return any(
        e.is_displayed()
        for e in driver.find_elements(
            By.CSS_SELECTOR, ".MuiModal-root, .MuiBackdrop-root, [role='dialog']"
        )
    )


def close_modals():
    """Ensure no modal, popup, or backdrop blocks the next scenario."""
    for _ in range(3):
        if not modal_is_open():
            return
        ActionChains(driver).send_keys(Keys.ESCAPE).perform()
        time.sleep(0.8)

    if modal_is_open():
        driver.refresh()
        wait.until(lambda d: d.execute_script("return document.readyState") == "complete")
        time.sleep(1)
        if driver.find_elements(By.CSS_SELECTOR, 'input[type="email"]'):
            login()
        wait.until(
            EC.visibility_of_element_located((By.XPATH, "//*[normalize-space()='DASHBOARD']"))
        )


def login():
    """Log in to the application."""
    email_field = wait.until(
        EC.visibility_of_element_located((By.CSS_SELECTOR, 'input[type="email"]'))
    )
    email_field.clear()
    email_field.send_keys(EMAIL)

    password_field = wait.until(
        EC.visibility_of_element_located((By.CSS_SELECTOR, 'input[type="password"]'))
    )
    password_field.clear()
    password_field.send_keys(PASSWORD)

    login_button = wait.until(
        EC.element_to_be_clickable(
            (
                By.XPATH,
                "//button[contains(translate(normalize-space(.), "
                "'ABCDEFGHIJKLMNOPQRSTUVWXYZ', 'abcdefghijklmnopqrstuvwxyz'), 'log in')]",
            )
        )
    )
    safe_click(login_button)
    wait.until(
        EC.visibility_of_element_located((By.XPATH, "//*[normalize-space()='DASHBOARD']"))
    )


def open_add_lead_page():
    """Navigate to the 'Add New Lead' page."""
    close_modals()
    add_lead_link = wait.until(EC.element_to_be_clickable((By.XPATH, ADD_LEAD_XPATH)))
    safe_click(add_lead_link)
    wait.until(EC.visibility_of_element_located((By.NAME, "name")))


def field_exists(field):
    return bool(driver.find_elements(By.NAME, field))


def fill_form(blank_field):
    """Fill all lead fields with valid data except `blank_field`."""
    for field, value in VALID_DATA.items():
        if not field_exists(field):
            continue
        target_value = "" if blank_field == "ALL" or field == blank_field else value

        if field in DROPDOWN_FIELDS:
            set_dropdown(field, target_value)
        else:
            element = wait.until(EC.visibility_of_element_located((By.NAME, field)))
            clear_and_type(element, target_value)
    return True


def validation_shown():
    """Detect HTML5, Material UI, or visible text validation errors."""
    html5_invalid = driver.find_elements(
        By.CSS_SELECTOR, "input:invalid, select:invalid, textarea:invalid"
    )
    mui_error = driver.find_elements(
        By.CSS_SELECTOR, ".Mui-error, .MuiFormHelperText-root.Mui-error"
    )
    error_text = driver.find_elements(
        By.XPATH,
        "//*[contains(translate(normalize-space(.), 'ABCDEFGHIJKLMNOPQRSTUVWXYZ', "
        "'abcdefghijklmnopqrstuvwxyz'), 'required') or "
        "contains(translate(normalize-space(.), 'ABCDEFGHIJKLMNOPQRSTUVWXYZ', "
        "'abcdefghijklmnopqrstuvwxyz'), 'please fill') or "
        "contains(translate(normalize-space(.), 'ABCDEFGHIJKLMNOPQRSTUVWXYZ', "
        "'abcdefghijklmnopqrstuvwxyz'), 'cannot be empty') or "
        "contains(translate(normalize-space(.), 'ABCDEFGHIJKLMNOPQRSTUVWXYZ', "
        "'abcdefghijklmnopqrstuvwxyz'), 'invalid')]"
        "[not(*)]",
    )
    return bool(
        html5_invalid
        or mui_error
        or any(el.is_displayed() for el in error_text)
    )


def lead_was_created():
    """True if the system accepted and created the lead."""
    try:
        short_wait.until(
            lambda d: any(
                el.is_displayed() for el in d.find_elements(By.XPATH, SUCCESS_XPATH)
            )
        )
        return True
    except TimeoutException:
        return False


# ==========================================
# TEST
# ==========================================

try:
    print("TC-LG-02: ADD LEAD WITH EMPTY REQUIRED FIELD")
    print("-----------------------------------")

    # STEP 1: Open application and log in
    driver.get(URL)
    wait.until(lambda d: d.execute_script("return document.readyState") == "complete")

    login()
    print("Login successful.")

    # STEP 2 & 3: Open Add New Lead form, fill with one field blank, and click Submit
    for number, scenario in enumerate(SCENARIOS, start=1):
        label = scenario["label"]
        blank_field = scenario["blank"]
        print(f"\n[{number}/{len(SCENARIOS)}] {label}")

        try:
            open_add_lead_page()
            print("  'Add New Lead' form displayed.")

            if blank_field != "ALL" and not field_exists(blank_field):
                results.append((label, "N/A", "Field is not on the Add New Lead form."))
                print("  N/A: field not found on the form.")
                continue

            fill_form(blank_field)
            print(f"  Lead details filled with '{blank_field}' left blank.")

            submit_button = wait.until(
                EC.element_to_be_clickable((By.XPATH, SUBMIT_BUTTON_XPATH))
            )
            safe_click(submit_button)
            print("  'Submit' button clicked.")

            created = lead_was_created()
            validation = validation_shown()

            if created:
                results.append((label, "FAILED", "Lead was created despite blank required field."))
                print("  FAILED: lead was created with a blank required field.")
                close_modals()
            elif validation:
                results.append((label, "PASSED", "Submission blocked and validation error displayed."))
                print("  PASSED: submission blocked and validation error displayed.")
            else:
                results.append((label, "PASSED*", "Not created, but no visible validation error found."))
                print("  PASSED*: lead was not created, but no visible validation error was found.")

        except TimeoutException:
            results.append((label, "ERROR", "A required element did not appear in time."))
            print("  ERROR: a required element did not appear in time.")

    # ==========================================
    # SUMMARY
    # ==========================================

    print("\n===================================")
    print("TC-LG-02 SUMMARY")
    print("===================================")
    for label, status, note in results:
        print(f"{status:<8} | {label:<20} | {note}")

    failed = [r for r in results if r[1] in ("FAILED", "ERROR")]
    print("-----------------------------------")
    if failed:
        print("TC-LG-02: TEST FAILED")
        print("Failing scenarios: " + ", ".join(r[0] for r in failed))
    else:
        print("TC-LG-02: TEST PASSED")
    print("-----------------------------------")

except TimeoutException:
    print("-----------------------------------")
    print("TC-LG-02: TEST FAILED")
    print("A required element did not appear in time (login or page load).")
    print("Current URL:", driver.current_url)
    print("-----------------------------------")

except WebDriverException as error:
    if "invalid session id" in str(error).lower() or "disconnected" in str(error).lower():
        print("-----------------------------------")
        print("The Chrome window was closed or crashed during the test.")
        print("Do not close the browser while the script is running.")
        print("-----------------------------------")
    else:
        print("An unexpected error occurred:")
        print(error)

except Exception as error:
    print("An unexpected error occurred:")
    print(error)

finally:
    input("\nPress Enter to close the browser...")
    try:
        driver.quit()
    except Exception:
        pass
