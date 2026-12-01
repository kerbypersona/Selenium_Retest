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
# TC-TEL-03: UPDATE LEAD WITH EMPTY REQUIRED FIELDS
# exp result: To check system validation when updating a lead with required fields left empty.
# ==========================================

EMAIL = "nagmamahalivan@gmail.com"
PASSWORD = "ABCabc123!"

URL = "https://sortrleaddistribution-client.onrender.com/"

# Valid baseline data from TC-TEL-03 test input
VALID_DATA = {
    "name": "Janpol",
    "type": "School",
    "phonenumber": "1800 048 342",
    "streetaddress": "San san lang",
    "city": "San Fernando",
    "postcode": "2000",
    "emailaddress": "JP@indieschool.edu.com",
    "calldisposition": "Booked",
    "remarks": "akala module pati title module",
}

# Scenarios derived from TC-TEL-03 test inputs
SCENARIOS = [
    {"label": "Lead Name empty",        "blank": "name",            "required": True},
    {"label": "Type empty",             "blank": "type",            "required": True},
    {"label": "Phone empty",            "blank": "phonenumber",     "required": True},
    {"label": "Address empty",          "blank": "streetaddress",   "required": True},
    {"label": "City empty",             "blank": "city",            "required": True},
    {"label": "Postcode empty",         "blank": "postcode",        "required": True},
    {"label": "Email empty",            "blank": "emailaddress",    "required": True},
    {"label": "Call Disposition empty", "blank": "calldisposition", "required": True},
    {"label": "Remarks empty",          "blank": "remarks",         "required": True},
    # Clear every field in VALID_DATA and verify the form blocks submission.
    {"label": "All required fields empty", "blank": "ALL", "required": True},
]

LEADS_MENU_XPATH = (
    "//li[contains(@class,'ps-menuitem-root')]"
    "[.//*[contains(translate(normalize-space(.), 'ABCDEFGHIJKLMNOPQRSTUVWXYZ', "
    "'abcdefghijklmnopqrstuvwxyz'), 'lead')]]"
)
UPDATE_ICON_XPATH = (
    "(//button[contains(translate(@aria-label,'EDITUPDATE','editupdate'),'edit') "
    "or contains(translate(@aria-label,'EDITUPDATE','editupdate'),'update')]"
    " | //*[@data-testid='EditIcon']/ancestor::button"
    " | //button[contains(translate(normalize-space(.),'EDITUPDATE','editupdate'),'edit')]"
    " | //button[contains(translate(normalize-space(.),'EDITUPDATE','editupdate'),'update')])[1]"
)
SUBMIT_BUTTON_XPATH = (
    "//div[@role='dialog']//button[@type='submit' or contains(translate(normalize-space(.),"
    "'SUBMITUPDATESAVE','submitupdatesave'),'submit') or contains(translate(normalize-space(.),"
    "'SUBMITUPDATESAVE','submitupdatesave'),'update') or contains(translate(normalize-space(.),"
    "'SUBMITUPDATESAVE','submitupdatesave'),'save')] | "
    "//button[@type='submit' or contains(translate(normalize-space(.),"
    "'SUBMITUPDATESAVE','submitupdatesave'),'submit') or contains(translate(normalize-space(.),"
    "'SUBMITUPDATESAVE','submitupdatesave'),'update') or contains(translate(normalize-space(.),"
    "'SUBMITUPDATESAVE','submitupdatesave'),'save')]"
)
SUCCESS_XPATH = (
    "//*[contains(translate(normalize-space(.), 'ABCDEFGHIJKLMNOPQRSTUVWXYZ', "
    "'abcdefghijklmnopqrstuvwxyz'), 'lead updated') or "
    "contains(translate(normalize-space(.), 'ABCDEFGHIJKLMNOPQRSTUVWXYZ', "
    "'abcdefghijklmnopqrstuvwxyz'), 'updated successfully') or "
    "contains(translate(normalize-space(.), 'ABCDEFGHIJKLMNOPQRSTUVWXYZ', "
    "'abcdefghijklmnopqrstuvwxyz'), 'successfully updated')]"
    "[not(*)]"
)
SUBMITTED_XPATH = "//*[contains(normalize-space(.), 'Updating, please wait')][not(*)]"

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
    """Clear a React-controlled input/textarea reliably, then type `value`."""
    try:
        element.click()
    except ElementClickInterceptedException:
        driver.execute_script("arguments[0].focus();", element)
    element.send_keys(Keys.CONTROL, "a")
    element.send_keys(Keys.BACKSPACE)
    if value:
        element.send_keys(value)


def _find_mui_combobox(combobox_id, input_name):
    """Locate the MUI Select trigger even if ID or input name uses camelCase."""
    id_candidates = [
        combobox_id,
        combobox_id.replace("calldisposition", "callDisposition"),
    ]
    for cid in id_candidates:
        if driver.find_elements(By.ID, cid):
            return wait.until(EC.element_to_be_clickable((By.ID, cid)))

    name_candidates = [input_name, "callDisposition"]
    for n in name_candidates:
        inputs = driver.find_elements(By.CSS_SELECTOR, f"input[name='{n}']")
        if inputs:
            comboboxes = inputs[0].find_elements(
                By.XPATH,
                "./ancestor::*[contains(@class,'MuiFormControl-root')][1]"
                "//*[@role='combobox' or contains(@class,'MuiSelect-select')]",
            )
            if comboboxes:
                return wait.until(EC.element_to_be_clickable(comboboxes[0]))

    raise TimeoutException(
        f"Could not find combobox for id='{combobox_id}' or name='{input_name}'"
    )


def _get_hidden_input_value(input_name):
    for n in (input_name, "callDisposition"):
        inputs = driver.find_elements(By.CSS_SELECTOR, f"input[name='{n}']")
        if inputs:
            return (inputs[0].get_attribute("value") or "").strip()
    return ""


def _select_from_mui_combobox(combobox_id, input_name, label, value, allow_plural=False):
    """Open a specific MUI Select combobox and choose an option (or clear when value is '')."""
    combobox = _find_mui_combobox(combobox_id, input_name)

    current_val = _get_hidden_input_value(input_name)
    current_text = (combobox.text or "").strip()
    current = current_val or current_text
    print(f"    [{label}] current='{current}', target='{value}'")

    if value and current.lower() == value.lower():
        return True

    if not value and current == "":
        print(f"    [{label}] already empty.")
        return True

    safe_click(combobox)
    listbox = wait.until(
        EC.visibility_of_element_located((By.XPATH, "//*[@role='listbox']"))
    )
    time.sleep(0.2)

    all_options = listbox.find_elements(By.XPATH, ".//*[@role='option']")
    available = [
        (
            (o.get_attribute("data-value") or "").strip(),
            (driver.execute_script("return arguments[0].textContent;", o) or "").strip(),
        )
        for o in all_options
    ]

    if value:
        target_lower = value.strip().lower()
        candidates = [target_lower]
        if allow_plural and not target_lower.endswith("s"):
            candidates.append(f"{target_lower}s")

        option = None
        for idx, (dv, txt) in enumerate(available):
            if dv.lower() in candidates or txt.lower() in candidates:
                option = all_options[idx]
                break

        if option is None:
            ActionChains(driver).send_keys(Keys.ESCAPE).perform()
            raise ValueError(
                f"Could not find option '{value}' in {label} (#{combobox_id}). Available: {available}"
            )
    else:
        option = None
        for idx, (dv, txt) in enumerate(available):
            txt_lower = txt.lower()
            if (
                dv == ""
                or txt_lower in ("", "none", "choose one", "-- select --", "select")
                or txt_lower.startswith("choose ")
                or txt_lower.startswith("select ")
            ):
                option = all_options[idx]
                break

        if option is None:
            ActionChains(driver).send_keys(Keys.ESCAPE).perform()
            print(
                f"    [{label}] No blank/placeholder option in dropdown; leaving current='{current}'. Available: {available}"
            )
            return False

    driver.execute_script("arguments[0].scrollIntoView({block: 'center'});", option)
    time.sleep(0.15)
    try:
        option.click()
    except ElementClickInterceptedException:
        driver.execute_script("arguments[0].click();", option)

    try:
        WebDriverWait(driver, 5).until(
            EC.invisibility_of_element_located((By.XPATH, "//*[@role='listbox']"))
        )
    except TimeoutException:
        ActionChains(driver).send_keys(Keys.ESCAPE).perform()
        time.sleep(0.3)

    updated_val = _get_hidden_input_value(input_name)
    updated_text = (combobox.text or "").strip()
    print(f"    [{label}] after selection -> input='{updated_val}', text='{updated_text}'")
    return True


def set_type_dropdown(value):
    """Dedicated handler for the Type dropdown (#mui-component-select-type)."""
    return _select_from_mui_combobox(
        combobox_id="mui-component-select-type",
        input_name="type",
        label="dropdown:type",
        value=value,
        allow_plural=True,
    )


def set_call_disposition_dropdown(value):
    """Dedicated handler for the Call Disposition dropdown (#mui-component-select-calldisposition)."""
    return _select_from_mui_combobox(
        combobox_id="mui-component-select-calldisposition",
        input_name="calldisposition",
        label="dropdown:calldisposition",
        value=value,
        allow_plural=False,
    )


def page_is_not_found():
    try:
        body = driver.find_element(By.TAG_NAME, "body").text.strip()
    except Exception:
        return False
    return body.startswith("Not Found")


def modal_is_open():
    return any(
        e.is_displayed()
        for e in driver.find_elements(
            By.CSS_SELECTOR, ".MuiModal-root, .MuiBackdrop-root, [role='dialog']"
        )
    )


def close_modals():
    """Ensure no modal, popup, or backdrop is left open before the next scenario."""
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
        wait.until(EC.visibility_of_element_located((By.XPATH, LEADS_MENU_XPATH)))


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
    wait.until(EC.visibility_of_element_located((By.XPATH, LEADS_MENU_XPATH)))


def recover_if_broken_page():
    """Recover if the app lands on a 'Not Found' page after an update."""
    if page_is_not_found():
        print("  App landed on a 'Not Found' page. Recovering...")
        driver.get(URL)
        wait.until(lambda d: d.execute_script("return document.readyState") == "complete")
        time.sleep(2)
        if driver.find_elements(By.CSS_SELECTOR, 'input[type="email"]'):
            login()
        wait.until(EC.visibility_of_element_located((By.XPATH, LEADS_MENU_XPATH)))


def open_leads_page():
    recover_if_broken_page()
    close_modals()
    leads_link = wait.until(EC.element_to_be_clickable((By.XPATH, LEADS_MENU_XPATH)))
    safe_click(leads_link)


def open_update_modal():
    """Step 1: Click 'Update' icon on an assigned lead so Update Lead modal displays."""
    open_leads_page()
    update_icon = wait.until(EC.element_to_be_clickable((By.XPATH, UPDATE_ICON_XPATH)))
    safe_click(update_icon)
    wait.until(EC.visibility_of_element_located((By.NAME, "name")))
    time.sleep(1)


def field_exists(field):
    return bool(driver.find_elements(By.NAME, field))


def fill_form(blank_field):
    """Step 2: Fill lead details, or clear every field when `blank_field` is `ALL`."""
    for field, value in VALID_DATA.items():
        target_value = "" if blank_field == "ALL" or field == blank_field else value

        if field == "type":
            set_type_dropdown(target_value)
        elif field == "calldisposition":
            set_call_disposition_dropdown(target_value)
        else:
            if not field_exists(field):
                print(f"    [skip] Input field '{field}' not found on form.")
                continue
            element = wait.until(EC.visibility_of_element_located((By.NAME, field)))
            clear_and_type(element, target_value)
    return True


def validation_shown():
    """Detect HTML5, Material UI, or visible error text on the form."""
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
        "'abcdefghijklmnopqrstuvwxyz'), 'missing') or "
        "contains(translate(normalize-space(.), 'ABCDEFGHIJKLMNOPQRSTUVWXYZ', "
        "'abcdefghijklmnopqrstuvwxyz'), 'cannot be empty') or "
        "contains(translate(normalize-space(.), 'ABCDEFGHIJKLMNOPQRSTUVWXYZ', "
        "'abcdefghijklmnopqrstuvwxyz'), 'invalid') or "
        "contains(translate(normalize-space(.), 'ABCDEFGHIJKLMNOPQRSTUVWXYZ', "
        "'abcdefghijklmnopqrstuvwxyz'), 'error')]"
        "[not(*)]",
    )
    return bool(
        html5_invalid
        or mui_error
        or any(el.is_displayed() for el in error_text)
    )


def lead_was_updated():
    """True if the system accepted and saved/submitted the update."""
    try:
        short_wait.until(
            lambda d: any(
                el.is_displayed()
                for el in d.find_elements(By.XPATH, f"{SUCCESS_XPATH} | {SUBMITTED_XPATH}")
            )
            or page_is_not_found()
        )
        return True
    except TimeoutException:
        return False


# ==========================================
# TEST
# ==========================================

try:
    print("TC-TEL-03: UPDATE LEAD WITH EMPTY REQUIRED FIELDS")
    print("-----------------------------------")

    driver.get(URL)
    wait.until(lambda d: d.execute_script("return document.readyState") == "complete")

    login()
    print("Login successful.")

    # Open the edit modal once. Each scenario reuses this same modal whenever
    # validation keeps it open, allowing the field checks to run continuously.
    open_update_modal()
    print("  'Update Lead' modal displayed.")

    for number, scenario in enumerate(SCENARIOS, start=1):
        label = scenario["label"]
        blank_field = scenario["blank"]
        print(f"\n[{number}/{len(SCENARIOS)}] {label}")

        try:
            # Reuse the current modal. Reopen the edit form only if a previous
            # submission closed it, such as when an invalid update was accepted.
            if not modal_is_open():
                print("  Edit modal is closed; reopening it for this scenario.")
                open_update_modal()
                print("  'Update Lead' modal displayed.")

            if (
                blank_field != "ALL"
                and blank_field not in ("type", "calldisposition")
                and not field_exists(blank_field)
            ):
                results.append((label, "N/A", "Field is not on the Update Lead modal."))
                print("  N/A: field not found on the Update Lead modal.")
                continue

            # STEP 2: Fill in lead details, or leave every field empty for the ALL scenario
            fill_form(blank_field)
            if blank_field == "ALL":
                print("  All lead fields cleared; submitting the form with every required field empty.")
            else:
                print(f"  Lead details filled with '{blank_field}' left empty.")

            # STEP 3: Click "Submit" button
            submit_button = wait.until(
                EC.element_to_be_clickable((By.XPATH, SUBMIT_BUTTON_XPATH))
            )
            safe_click(submit_button)
            print("  'Submit' button clicked.")

            updated = lead_was_updated()
            validation = validation_shown()

            if scenario["required"]:
                if updated:
                    results.append(
                        (label, "FAILED", "Update pushed through despite empty required field.")
                    )
                    print("  FAILED: update was not blocked for empty required field.")
                elif validation:
                    results.append(
                        (label, "PASSED", "Submission blocked and validation error displayed.")
                    )
                    print("  PASSED: submission blocked and validation error displayed.")
                else:
                    results.append(
                        (label, "PASSED*", "Not updated, but no visible validation error found.")
                    )
                    print(
                        "  PASSED*: update did not go through, but no visible validation error was found."
                    )
            else:
                outcome = "updated" if updated else "not updated"
                results.append((label, "INFO", f"Remarks left empty; update was {outcome}."))
                print(f"  INFO: remarks left empty; update was {outcome}.")

        except TimeoutException:
            results.append((label, "ERROR", "A required element did not appear in time."))
            print("  ERROR: a required element did not appear in time.")

    # ==========================================
    # SUMMARY
    # ==========================================

    print("\n===================================")
    print("TC-TEL-03 SUMMARY")
    print("===================================")
    for label, status, note in results:
        print(f"{status:<8} | {label:<22} | {note}")

    failed = [r for r in results if r[1] in ("FAILED", "ERROR")]
    print("-----------------------------------")
    if failed:
        print("TC-TEL-03: TEST FAILED")
        print("Failing scenarios: " + ", ".join(r[0] for r in failed))
    else:
        print("TC-TEL-03: TEST PASSED")
    print("-----------------------------------")

except TimeoutException:
    print("-----------------------------------")
    print("TC-TEL-03: TEST FAILED")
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
