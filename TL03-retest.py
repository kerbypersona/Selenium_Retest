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
# TC-TL-03: ADD USER
# exp result: To check that Team Leader can register a new user account with assigned role/access level.
# ==========================================

# TEAM LEADER CREDENTIALS
TL_EMAIL = "bsit3c@gmail.com"
TL_PASSWORD = "ABCabc123!"

WEBSITE = "https://sortrleaddistribution-client.onrender.com/"

# TEST INPUTS FROM TC-TL-03
NEW_USER_NAME = "Eren Yeager"
NEW_USER_EMAIL = "erenyeager@google.com"
NEW_USER_PASSWORD = "ABCabc123!"
NEW_USER_ROLE = "Telemarketer"

# ==========================================
# STEP 1: CONFIGURE CHROME
# ==========================================

options = webdriver.ChromeOptions()
options.add_argument("--start-maximized")
options.add_argument("--force-device-scale-factor=1")

driver = webdriver.Chrome(options=options)
wait = WebDriverWait(driver, 60)
short_wait = WebDriverWait(driver, 10)
results = []  # (check, status, note)


def safe_click(element):
    driver.execute_script("arguments[0].scrollIntoView({block: 'center'});", element)
    time.sleep(0.25)
    try:
        element.click()
    except ElementClickInterceptedException:
        driver.execute_script("arguments[0].click();", element)


def clear_and_type(element, value):
    safe_click(element)
    element.send_keys(Keys.CONTROL, "a")
    element.send_keys(Keys.BACKSPACE)
    if value is not None:
        element.send_keys(value)


def click_add_new_user_menu():
    """Click the sidebar 'Add New User' menu item (or its parent menu button link)."""
    menu_item_xpath = (
        "//a[contains(@class, 'ps-menu-button') and "
        ".//span[contains(@class, 'ps-menu-label') and normalize-space()='Add New User']]"
        " | //span[contains(@class, 'ps-menu-label') and normalize-space()='Add New User']"
    )
    target = wait.until(EC.element_to_be_clickable((By.XPATH, menu_item_xpath)))
    safe_click(target)


def click_users_menu():
    """Open the Users page from the sidebar after creating a user."""
    menu_item_xpath = (
        "//a[contains(@class, 'ps-menu-button') and "
        ".//span[contains(@class, 'ps-menu-label') and normalize-space()='Users']]"
        " | //span[contains(@class, 'ps-menu-label') and normalize-space()='Users']"
    )
    target = wait.until(EC.element_to_be_clickable((By.XPATH, menu_item_xpath)))
    safe_click(target)


def find_input_by_hints(hints, fallback_css=None):
    """Locate a form input using matching name, id, placeholder, or label text."""
    for hint in hints:
        h_lower = hint.lower()
        xpath = (
            "(//input[not(@type='hidden') and ("
            f"contains(translate(@name, 'ABCDEFGHIJKLMNOPQRSTUVWXYZ', 'abcdefghijklmnopqrstuvwxyz'), '{h_lower}') or "
            f"contains(translate(@id, 'ABCDEFGHIJKLMNOPQRSTUVWXYZ', 'abcdefghijklmnopqrstuvwxyz'), '{h_lower}') or "
            f"contains(translate(@placeholder, 'ABCDEFGHIJKLMNOPQRSTUVWXYZ', 'abcdefghijklmnopqrstuvwxyz'), '{h_lower}')"
            ")] | //label[contains(translate(normalize-space(.), 'ABCDEFGHIJKLMNOPQRSTUVWXYZ', 'abcdefghijklmnopqrstuvwxyz'), '{h_lower}')]"
            "/following::input[not(@type='hidden')][1] | "
            f"//label[contains(translate(normalize-space(.), 'ABCDEFGHIJKLMNOPQRSTUVWXYZ', 'abcdefghijklmnopqrstuvwxyz'), '{h_lower}')]"
            "/ancestor::*[contains(@class,'MuiFormControl-root') or contains(@class,'MuiTextField-root')][1]"
            "//input[not(@type='hidden')])[1]"
        )
        matches = driver.find_elements(By.XPATH, xpath)
        if matches:
            return wait.until(EC.visibility_of(matches[0]))

    if fallback_css:
        return wait.until(EC.visibility_of_element_located((By.CSS_SELECTOR, fallback_css)))

    raise TimeoutException(f"Could not locate input matching hints: {hints}")


def select_role_option(role_value):
    """Open the Role/Access Level dropdown (MUI Select) and choose role_value."""
    role_trigger_xpath = (
        "(//*[contains(translate(normalize-space(.), 'ABCDEFGHIJKLMNOPQRSTUVWXYZ', 'abcdefghijklmnopqrstuvwxyz'), 'role') "
        "or contains(translate(normalize-space(.), 'ABCDEFGHIJKLMNOPQRSTUVWXYZ', 'abcdefghijklmnopqrstuvwxyz'), 'access')]"
        "/ancestor::*[contains(@class,'MuiFormControl-root')][1]"
        "//*[@role='combobox' or contains(@class,'MuiSelect-select')] | "
        "//*[contains(translate(@id, 'ABCDEFGHIJKLMNOPQRSTUVWXYZ', 'abcdefghijklmnopqrstuvwxyz'), 'role') "
        "and (@role='combobox' or contains(@class,'MuiSelect-select'))])[1]"
    )

    mui_triggers = driver.find_elements(By.XPATH, role_trigger_xpath)
    if mui_triggers:
        trigger = wait.until(EC.element_to_be_clickable(mui_triggers[0]))
        safe_click(trigger)
        listbox = wait.until(
            EC.visibility_of_element_located((By.XPATH, "//*[@role='listbox']"))
        )
        time.sleep(0.2)

        options_els = listbox.find_elements(By.XPATH, ".//*[@role='option']")
        for opt in options_els:
            txt = (driver.execute_script("return arguments[0].textContent;", opt) or "").strip()
            dv = (opt.get_attribute("data-value") or "").strip()
            if role_value.lower() in (txt.lower(), dv.lower()):
                safe_click(opt)
                return

        ActionChains(driver).send_keys(Keys.ESCAPE).perform()
        available = [
            (
                (o.get_attribute("data-value") or "").strip(),
                (driver.execute_script("return arguments[0].textContent;", o) or "").strip(),
            )
            for o in options_els
        ]
        raise ValueError(f"Role '{role_value}' not found. Available options: {available}")

    raise TimeoutException("Could not locate Role/Access Level dropdown.")


try:
    print()
    print("==========================================")
    print("TC-TL-03: ADD USER")
    print("==========================================")

    # STEP 1: OPEN APPLICATION & LOG IN AS TEAM LEADER
    print("\nStep 1: Opening application and logging in as Team Leader...")
    driver.get(WEBSITE)

    wait.until(
        EC.visibility_of_element_located((By.CSS_SELECTOR, 'input[type="email"]'))
    ).send_keys(TL_EMAIL)
    driver.find_element(By.CSS_SELECTOR, 'input[type="password"]').send_keys(TL_PASSWORD)
    safe_click(driver.find_element(By.XPATH, "//button[normalize-space()='Log In']"))

    wait.until(
        EC.visibility_of_element_located(
            (By.XPATH, "//*[contains(translate(normalize-space(.), 'ABCDEFGHIJKLMNOPQRSTUVWXYZ', 'abcdefghijklmnopqrstuvwxyz'), 'dashboard')]")
        )
    )
    print("Login successful.")

    # STEP 2: CLICK "ADD NEW USER" IN SIDEBAR
    print("\nStep 2: Clicking 'Add New User' menu item...")
    click_add_new_user_menu()
    wait.until(lambda d: "/AdminSignup" in d.current_url or d.find_elements(By.TAG_NAME, "form"))
    print("Add New User page opened:", driver.current_url)

    # STEP 3: ENTER FULL NAME, EMAIL, PASSWORD, AND ROLE/ACCESS LEVEL
    print("\nStep 3: Entering user details...")
    name_input = find_input_by_hints(["full name", "fullname", "name"])
    clear_and_type(name_input, NEW_USER_NAME)

    email_input = find_input_by_hints(["email"], fallback_css="input[type='email']")
    clear_and_type(email_input, NEW_USER_EMAIL)

    password_input = find_input_by_hints(["password"], fallback_css="input[type='password']")
    clear_and_type(password_input, NEW_USER_PASSWORD)

    select_role_option(NEW_USER_ROLE)
    print(f"Entered: Name='{NEW_USER_NAME}', Email='{NEW_USER_EMAIL}', Role='{NEW_USER_ROLE}'")

    # STEP 4: CLICK "ADD NEW USER" / SUBMIT BUTTON
    print("\nStep 4: Clicking 'Add New User' button...")
    submit_btn = wait.until(
        EC.element_to_be_clickable(
            (
                By.XPATH,
                "//button[@type='submit' or contains(translate(normalize-space(.), 'ABCDEFGHIJKLMNOPQRSTUVWXYZ', 'abcdefghijklmnopqrstuvwxyz'), 'add new user') "
                "or contains(translate(normalize-space(.), 'ABCDEFGHIJKLMNOPQRSTUVWXYZ', 'abcdefghijklmnopqrstuvwxyz'), 'add user') "
                "or contains(translate(normalize-space(.), 'ABCDEFGHIJKLMNOPQRSTUVWXYZ', 'abcdefghijklmnopqrstuvwxyz'), 'create')]",
            )
        )
    )
    safe_click(submit_btn)
    print("Submit clicked.")

    # STEP 5: VERIFY SUCCESS MESSAGE & ACCOUNT CREATION
    print("\nStep 5: Verifying success message and user account creation...")
    success_found = False
    try:
        success_el = WebDriverWait(driver, 15).until(
            EC.visibility_of_element_located(
                (
                    By.XPATH,
                    "//*[contains(translate(normalize-space(.), 'ABCDEFGHIJKLMNOPQRSTUVWXYZ', 'abcdefghijklmnopqrstuvwxyz'), 'user created') "
                    "or contains(translate(normalize-space(.), 'ABCDEFGHIJKLMNOPQRSTUVWXYZ', 'abcdefghijklmnopqrstuvwxyz'), 'user added') "
                    "or contains(translate(normalize-space(.), 'ABCDEFGHIJKLMNOPQRSTUVWXYZ', 'abcdefghijklmnopqrstuvwxyz'), 'registered') "
                    "or contains(translate(normalize-space(.), 'ABCDEFGHIJKLMNOPQRSTUVWXYZ', 'abcdefghijklmnopqrstuvwxyz'), 'successfully')]",
                )
            )
        )
        print("Success message displayed:", success_el.text.strip())
        success_found = True
    except TimeoutException:
        print("WARNING: No explicit success message banner/toast appeared within timeout.")

    # STEP 6: OPEN USERS PAGE AND VERIFY THE NEW USER
    print("\nStep 6: Opening Users page to verify the new user...")
    click_users_menu()
    results.append(("Users page navigation", "PASSED", "Users page opened after user creation."))

    user_locator = (
        By.XPATH,
        f"//*[contains(normalize-space(.), '{NEW_USER_EMAIL}') "
        f"or contains(normalize-space(.), '{NEW_USER_NAME}')]",
    )
    user_in_list = bool(
        wait.until(lambda d: d.find_elements(*user_locator))
    )

    if user_in_list:
        print(f"New user verified on Users page: {NEW_USER_NAME} ({NEW_USER_EMAIL})")
    else:
        print("New user was not found on the Users page.")

    if success_found and user_in_list:
        print("\nTC-TL-03: TEST PASSED (Success message shown, user account added, and visible).")
        results.append(("User verification", "PASSED", "New user was found on the Users page."))
    elif success_found or user_in_list:
        print("\nTC-TL-03: TEST PASSED* (Partial confirmation; verify both toast and user list).")
        results.append(("User verification", "PASSED*", "Only one of success confirmation or Users-page verification was found."))
    else:
        print("\nTC-TL-03: TEST FAILED (Upon submitting new user, confirmation did not display).")
        results.append(("User verification", "FAILED", "Success confirmation and Users-page verification were not found."))

except TimeoutException:
    results.append(("Test execution", "FAILED", "A required element did not appear in time."))
    print("\nTC-TL-03: TEST FAILED")
    print("A required element did not appear in time.")
    print("Current URL:", driver.current_url)

except WebDriverException as error:
    results.append(("Test execution", "FAILED", f"WebDriverException: {error}"))
    print("\nTC-TL-03: TEST FAILED (WebDriverException)")
    print(error)

except Exception as error:
    results.append(("Test execution", "FAILED", f"{type(error).__name__}: {error}"))
    print("\nTC-TL-03: TEST FAILED")
    print("Error type:", type(error).__name__)
    print("Error details:", error)

finally:
    # ==========================================
    # SUMMARY
    # ==========================================
    print("\n===================================")
    print("TC-TL-03 SUMMARY")
    print("===================================")

    for check, status, note in results:
        print(f"{status:<8} | {check:<20} | {note}")

    failed = [result for result in results if result[1] == "FAILED"]
    print("-----------------------------------")
    if failed:
        print("TC-TL-03: TEST FAILED")
        print("Failing checks: " + ", ".join(result[0] for result in failed))
    else:
        print("TC-TL-03: TEST PASSED")
    print("-----------------------------------")

    input("\nPress Enter to close the browser...")
    driver.quit()
