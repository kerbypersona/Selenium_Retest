from pathlib import Path
import configparser
import os
import sys
import time
from selenium import webdriver
from selenium.webdriver.common.by import By
from selenium.webdriver.common.keys import Keys
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC
from selenium.common.exceptions import (
    TimeoutException,
    ElementClickInterceptedException,
)
import re

# ==========================================
# TC-TEL-05: SEND EMAIL
# exp result: To verify that a Telemarketer can send an email to a lead using an email template.
# ==========================================

# TEST ACCOUNT CREDENTIALS
# Environment variables (TEST_EMAIL / TEST_PASSWORD) override the defaults below.
EMAIL = os.getenv("TEST_EMAIL", "nagmamahalivan@gmail.com")
PASSWORD = os.getenv("TEST_PASSWORD", "ABCabc123!")

# TEST DATA
LEAD_NAME = "Willow Boutique Demo 0418"
EXPECTED_RECIPIENT = "lead0418@demo-business0418.example"

# Subject template from TC-TEL-05 Test Input (fallback to eligibility subject if needed)
SUBJECT_TEMPLATE = "Introducing Our New Energy-Efficient Hot Water System!"
FALLBACK_SUBJECT_TEMPLATE = (
    "Congratulations! You're Eligible for a Free Hot Water System Upgrade"
)

WEBSITE = "https://sortrleaddistribution-client.onrender.com/"

# Used only if the name can't be read from the sidebar
FALLBACK_TELEMARKETER_NAME = "Ivan Mapagmahal"


def get_microsip_number(fallback: str = "") -> str:
    """Attempt to read the account username/number from MicroSIP's microsip.ini."""
    candidate_paths = [
        Path.home() / "AppData" / "Roaming" / "MicroSIP" / "microsip.ini",
        Path("C:/Program Files/MicroSIP/microsip.ini"),
        Path("C:/Program Files (x86)/MicroSIP/microsip.ini"),
    ]

    for ini_path in candidate_paths:
        if ini_path.exists():
            config = configparser.ConfigParser(interpolation=None)

            # MicroSIP may save this file as UTF-16, UTF-8 with a BOM,
            # or a legacy Windows code page. Detect the encoding from
            # the file bytes instead of assuming UTF-8.
            raw = ini_path.read_bytes()
            if raw.startswith((b"\xff\xfe", b"\xfe\xff")):
                encodings = ("utf-16", "utf-8-sig", "cp1252")
            elif raw.startswith(b"\xef\xbb\xbf"):
                encodings = ("utf-8-sig", "utf-16", "cp1252")
            else:
                encodings = ("utf-8", "utf-16", "cp1252")

            for encoding in encodings:
                try:
                    config.read_string(raw.decode(encoding))
                    break
                except (UnicodeDecodeError, configparser.Error):
                    config.clear()
            else:
                print(f"Could not decode MicroSIP config: {ini_path}")
                continue

            for section in config.sections():
                if section.lower().startswith("account"):
                    number = (
                        config.get(section, "username", fallback="").strip()
                        or config.get(section, "label", fallback="").strip()
                    )
                    if number:
                        return number

    return fallback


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


def is_logged_out(drv):
    """Detect if clicking an action unexpectedly redirected to the login screen."""
    return bool(drv.find_elements(By.CSS_SELECTOR, 'input[type="email"]'))


def get_logged_in_name(drv, fallback):
    """Read the telemarketer's name from the sidebar (the line above 'Telemarketer')."""
    try:
        name = drv.execute_script(
            """
            const nodes = document.querySelectorAll('aside *');
            for (const el of nodes) {
                if (el.children.length === 0 &&
                    el.textContent.trim() === 'Telemarketer') {
                    const prev = el.previousElementSibling;
                    if (prev && prev.textContent.trim()) {
                        return prev.textContent.trim();
                    }
                }
            }
            return '';
            """
        )
        return name or fallback
    except Exception:
        return fallback


def get_lead_details(row, fallback_name):
    """Read the lead ID and Name straight from the target row's DataGrid cells."""

    def cell(field, fallback=""):
        try:
            return (
                row.find_element(By.CSS_SELECTOR, f'[data-field="{field}"]')
                .text.strip()
                or fallback
            )
        except Exception:
            return fallback

    return {
        "id": cell("id"),
        "name": cell("name", fallback_name),
    }


def verify_sent_email(drv, wait_obj, recipient, subject):
    """Open Emails and verify that the recipient appears in the sent-email log."""
    print("\nStep 20: Verifying the sent email in Emails...")

    # Make sure the "Send An Email" modal is gone so it can't block the sidebar
    try:
        WebDriverWait(drv, 10).until(
            EC.invisibility_of_element_located(
                (By.XPATH, "//*[normalize-space()='Send An Email']")
            )
        )
    except TimeoutException:
        drv.find_element(By.TAG_NAME, "body").send_keys(Keys.ESCAPE)
        time.sleep(1)

    # Target the actual menu link (<a href="/AgentEmails">), not the label text
    emails_link = wait_obj.until(
        EC.presence_of_element_located(
            (By.CSS_SELECTOR, 'a.ps-menu-button[href="/AgentEmails"]')
        )
    )
    drv.execute_script(
        "arguments[0].scrollIntoView({block: 'center'});", emails_link
    )
    try:
        emails_link.click()
    except ElementClickInterceptedException:
        drv.execute_script("arguments[0].click();", emails_link)

    wait_obj.until(EC.url_contains("AgentEmails"))

    recipient_literal = xpath_literal(recipient)
    row_xpath = (
        f"//*[@role='row' and .//*[contains(normalize-space(.), {recipient_literal})]]"
        f" | //tr[.//*[contains(normalize-space(.), {recipient_literal})]]"
    )

    email_row = None
    for attempt in range(1, 4):
        try:
            # If the Emails page has a search field, use it to narrow the result.
            search_fields = drv.find_elements(
                By.CSS_SELECTOR, 'input[placeholder="Search"]'
            )
            if search_fields:
                search_fields[-1].clear()
                search_fields[-1].send_keys(recipient)

            email_row = WebDriverWait(drv, 20).until(
                EC.visibility_of_element_located((By.XPATH, row_xpath))
            )
            break
        except TimeoutException:
            if attempt == 3:
                raise RuntimeError(
                    "The Emails page still has no row for "
                    f"{recipient} after three refresh attempts."
                )
            print(
                f"Recipient not visible in Emails yet; refreshing "
                f"(attempt {attempt + 1}/3)..."
            )
            drv.refresh()
            time.sleep(2)

    if email_row is None:
        raise RuntimeError(f"Could not locate the sent email row for {recipient}.")

    row_text = email_row.text.strip()

    if recipient.lower() not in row_text.lower():
        raise RuntimeError(
            f"The Emails log row did not contain the expected recipient: {recipient}"
        )

    print("TEST PASSED: Sent email found for recipient:", recipient)

    # Subject may not be displayed in every table layout. Verify it when visible,
    # but the recipient check remains the required delivery assertion.
    if subject.lower() in row_text.lower():
        print("Subject verified in Emails log:", subject)
    else:
        print("Subject was not visible in the Emails row; recipient was verified.")


try:
    print()
    print("==========================================")
    print("TC-TEL-05: SEND EMAIL")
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

    if not EMAIL or not PASSWORD:
        raise RuntimeError(
            "Missing credentials. Set TEST_EMAIL and TEST_PASSWORD environment variables."
        )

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
    # STEP 4: OPEN LEADS PAGE
    # ==========================================

    print("\nStep 3: Opening Leads page...")

    leads_link = wait.until(
        EC.element_to_be_clickable((By.XPATH, "//*[normalize-space()='Leads']"))
    )

    leads_link.click()

    wait.until(
        EC.visibility_of_element_located(
            (By.XPATH, "//*[normalize-space()='ASSIGNED LEADS']")
        )
    )

    print("Leads page opened.")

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

    # Read the exact lead ID / Name from the row
    lead_info = get_lead_details(target_row, LEAD_NAME)
    print("Lead ID:", lead_info["id"], "| Lead Name:", lead_info["name"])

    # ==========================================
    # STEP 6: VERIFY RECIPIENT
    # ==========================================

    print("\nStep 5: Verifying recipient...")

    if EXPECTED_RECIPIENT.lower() not in target_row.text.lower():
        raise Exception(
            "Expected recipient was not found in the target lead row. "
            "Email was not sent."
        )

    print("Recipient verified:", EXPECTED_RECIPIENT)

    # ==========================================
    # STEP 7: LOCATE EMAIL ICON
    # ==========================================

    print("\nStep 6: Locating email icon...")

    email_button = None

    # First, try finding the icon inside the target row.
    try:
        icon = target_row.find_element(
            By.CSS_SELECTOR, 'svg[data-testid="AttachEmailIcon"]'
        )
        email_button = icon.find_element(By.XPATH, "./ancestor::button[1]")
    except Exception:
        print("Icon not found inside the target row.")
        print("Searching all email icons on the page...")

    # Fallback: search globally and identify the action
    # associated with the expected recipient.
    if email_button is None:
        icons = wait.until(
            EC.presence_of_all_elements_located(
                (By.CSS_SELECTOR, 'svg[data-testid="AttachEmailIcon"]')
            )
        )

        print("Email icons found:", len(icons))

        for icon in icons:
            try:
                candidate = icon.find_element(By.XPATH, "./ancestor::button[1]")
            except Exception:
                try:
                    candidate = icon.find_element(By.XPATH, "./ancestor::a[1]")
                except Exception:
                    continue

            surrounding_html = driver.execute_script(
                """
                let element = arguments[0];
                const recipient = arguments[1];

                for (let i = 0; i < 10 && element; i++) {
                    if ((element.innerText || "").includes(recipient)) {
                        return element.outerHTML;
                    }
                    element = element.parentElement;
                }
                return "";
                """,
                candidate,
                EXPECTED_RECIPIENT,
            )

            if surrounding_html:
                email_button = candidate
                break

        if email_button is None:
            raise Exception(
                "Could not safely identify the email action for the target lead."
            )

    # ==========================================
    # STEP 8: CLICK EMAIL ICON & CHECK FOR LOGOUT
    # ==========================================

    print("\nStep 7: Clicking email icon...")

    driver.execute_script(
        "arguments[0].scrollIntoView({block: 'center', inline: 'center'});",
        email_button,
    )

    wait.until(lambda d: email_button.is_displayed() and email_button.is_enabled())

    try:
        email_button.click()
    except ElementClickInterceptedException:
        driver.execute_script("arguments[0].click();", email_button)

    print("Email icon clicked.")

    # Guard against regression where clicking the email icon logs the user out
    short_wait.until(
        lambda d: is_logged_out(d)
        or d.find_elements(By.XPATH, "//*[normalize-space()='Send An Email']")
    )

    if is_logged_out(driver):
        raise Exception(
            "Clicking the Email icon caused an unexpected logout instead of opening 'Send An Email'."
        )

    # ==========================================
    # STEP 9: WAIT FOR EMAIL MODAL
    # ==========================================

    print("\nStep 8: Waiting for email modal...")

    wait.until(
        EC.visibility_of_element_located(
            (By.XPATH, "//*[normalize-space()='Send An Email']")
        )
    )

    print("Email modal opened.")

    # ==========================================
    # STEP 10: VERIFY MODAL RECIPIENT
    # ==========================================

    print("\nStep 9: Verifying modal recipient...")

    recipient_field_xpath = f"//input[@value={xpath_literal(EXPECTED_RECIPIENT)}]"

    recipient_field = wait.until(
        EC.visibility_of_element_located((By.XPATH, recipient_field_xpath))
    )

    if recipient_field.get_attribute("value") != EXPECTED_RECIPIENT:
        raise Exception("Recipient mismatch. Email was not sent.")

    print("TEST PASSED: Modal recipient verified.")

    # ==========================================
    # STEP 11: SELECT SUBJECT TEMPLATE
    # ==========================================

    print("\nStep 10: Selecting subject template...")

    subject_dropdown = wait.until(
        EC.element_to_be_clickable(
            (
                By.XPATH,
                "//*[normalize-space()='Subject']"
                "/ancestor::div[contains(@class,'MuiFormControl-root')]"
                "//*[self::div or self::input]"
                "[@role='combobox' or @aria-haspopup='listbox']",
            )
        )
    )

    subject_dropdown.click()

    print("Subject dropdown opened.")

    selected_subject = SUBJECT_TEMPLATE
    primary_option_xpath = (
        f"//*[@role='option' and normalize-space(.)={xpath_literal(SUBJECT_TEMPLATE)}]"
    )

    try:
        subject_option = short_wait.until(
            EC.element_to_be_clickable((By.XPATH, primary_option_xpath))
        )
    except TimeoutException:
        fallback_option_xpath = (
            f"//*[@role='option' and normalize-space(.)={xpath_literal(FALLBACK_SUBJECT_TEMPLATE)}]"
        )
        subject_option = wait.until(
            EC.element_to_be_clickable((By.XPATH, fallback_option_xpath))
        )
        selected_subject = FALLBACK_SUBJECT_TEMPLATE

    subject_option.click()

    print(f"Subject template selected: {selected_subject}")

    # ==========================================
    # STEP 12: WAIT FOR TEMPLATE TEXT
    # ==========================================

    print("\nStep 11: Waiting for template text...")

    text_area_xpath = "//textarea[@name='text']"

    text_area = wait.until(
        EC.visibility_of_element_located((By.XPATH, text_area_xpath))
    )

    wait.until(
        lambda d: bool(
            d.find_element(By.XPATH, text_area_xpath).get_attribute("value").strip()
        )
    )

    message_text = text_area.get_attribute("value")

    print("TEST PASSED: Template text populated.")
    print("Message characters:", len(message_text))

    # ==========================================
    # STEP 13: DEFINE PLACEHOLDER VALUES (from real app data)
    # ==========================================

    print("\nStep 12: Preparing placeholder replacements...")

    MICROSIP_NUMBER = get_microsip_number(fallback="")
    TELEMARKETER_NAME = get_logged_in_name(driver, FALLBACK_TELEMARKETER_NAME)

    # Contact info: MicroSIP number if found, otherwise the account email
    CONTACT_INFO = MICROSIP_NUMBER or EMAIL

    print("Customer name:     ", lead_info["name"])
    print("Telemarketer name: ", TELEMARKETER_NAME)
    print("Contact info:      ", CONTACT_INFO)

    PLACEHOLDER_VALUES = {
        "[Customer's Name]": lead_info["name"],      # exact lead name from the row
        "[Your Contact Information]": CONTACT_INFO,  # MicroSIP number / account email
        "[Your Website URL]": WEBSITE,               # the app URL
        "[Telemarketer Name]": TELEMARKETER_NAME,    # logged-in user from sidebar
    }

    # ==========================================
    # STEP 14: EDIT TEMPLATE PLACEHOLDERS
    # ==========================================

    print("\nStep 13: Editing email placeholders...")

    required_placeholders = [
        "[Customer's Name]",
        "[Your Contact Information]",
        "[Your Website URL]",
        "[Telemarketer Name]",
    ]
    missing_placeholders = [
        placeholder
        for placeholder in required_placeholders
        if placeholder not in message_text
    ]
    if missing_placeholders:
        raise RuntimeError(
            "The selected template is missing required placeholders: "
            + ", ".join(missing_placeholders)
        )

    for placeholder, replacement in PLACEHOLDER_VALUES.items():
        message_text = message_text.replace(placeholder, replacement)
        print(f"Replaced {placeholder} -> {replacement}")

    # ==========================================
    # STEP 15: UPDATE EMAIL MESSAGE
    # ==========================================

    print("\nStep 14: Updating email message...")

    text_area = wait.until(
        EC.visibility_of_element_located((By.XPATH, text_area_xpath))
    )

    # Use the native setter plus input/change events so React-controlled
    # textareas receive the update reliably.
    driver.execute_script(
        """
        const textarea = arguments[0];
        const value = arguments[1];
        const setter = Object.getOwnPropertyDescriptor(
            HTMLTextAreaElement.prototype, 'value'
        ).set;
        setter.call(textarea, value);
        textarea.dispatchEvent(new Event('input', { bubbles: true }));
        textarea.dispatchEvent(new Event('change', { bubbles: true }));
        """,
        text_area,
        message_text,
    )

    updated_message = text_area.get_attribute("value") or ""

    # If the controlled textarea rejected the JavaScript update, use a normal
    # Selenium edit and verify the final value before continuing.
    if updated_message != message_text:
        text_area.click()
        text_area.send_keys(Keys.CONTROL, "a")
        text_area.send_keys(Keys.BACKSPACE)
        text_area.send_keys(message_text)
        updated_message = text_area.get_attribute("value") or ""

    if updated_message != message_text:
        raise RuntimeError(
            "The email textarea did not accept the fully edited message. "
            "The email was NOT sent."
        )

    print("\nUpdated email message:")
    print("------------------------------------------")
    print(updated_message)
    print("------------------------------------------")

    # ==========================================
    # STEP 16: VERIFY PLACEHOLDERS
    # ==========================================

    print("\nStep 15: Checking remaining placeholders...")

    remaining_placeholders = re.findall(r"\[[^\]]+\]", updated_message)

    if remaining_placeholders:
        raise Exception(
            "Unedited placeholders remain: "
            + ", ".join(remaining_placeholders)
            + ". Email was NOT sent."
        )

    print("TEST PASSED: No square-bracket placeholders remain.")

    # ==========================================
    # STEP 17: LOCATE SEND BUTTON
    # ==========================================

    print("\nStep 16: Locating Send button...")

    send_button_xpath = "//button[@type='submit' and normalize-space()='Send']"

    send_button = short_wait.until(
        EC.presence_of_element_located((By.XPATH, send_button_xpath))
    )

    driver.execute_script(
        "arguments[0].scrollIntoView({block: 'center'});", send_button
    )

    if not send_button.is_enabled():
        raise Exception("Send button is disabled. Email was not sent.")

    print("TEST PASSED: Send button located and enabled.")

    # ==========================================
    # STEP 18: FINAL SAFETY CHECKS
    # ==========================================

    print("\nStep 17: Performing final checks...")

    recipient_field = driver.find_element(By.XPATH, recipient_field_xpath)
    text_area = driver.find_element(By.XPATH, text_area_xpath)

    final_recipient = recipient_field.get_attribute("value")
    final_message = text_area.get_attribute("value") or ""

    if final_recipient != EXPECTED_RECIPIENT:
        raise Exception("Recipient changed before sending. Email was not sent.")

    if not final_message.strip():
        raise Exception("Email message is empty. Email was not sent.")

    remaining_placeholders = re.findall(r"\[[^\]]+\]", final_message)

    if remaining_placeholders:
        raise Exception(
            "Placeholders remain in the final message: "
            + ", ".join(remaining_placeholders)
            + ". Email was not sent."
        )

    print("Recipient:", final_recipient)
    print("Subject:", selected_subject)
    print("Message is complete.")
    print("Final safety checks passed.")

    # ==========================================
    # STEP 19: SEND EMAIL
    # ==========================================

    print("\nStep 18: Clicking Send...")

    send_button = short_wait.until(
        EC.element_to_be_clickable((By.XPATH, send_button_xpath))
    )

    try:
        send_button.click()
        print("Standard Selenium click executed.")
    except Exception as click_error:
        print("Standard click failed:", type(click_error).__name__)
        print("Attempting JavaScript click...")

        send_button = driver.find_element(By.XPATH, send_button_xpath)
        driver.execute_script("arguments[0].click();", send_button)
        print("JavaScript click executed.")

    print("Send action attempted. Waiting for confirmation...")

    # ==========================================
    # STEP 20: VERIFY APPLICATION RESPONSE
    # ==========================================

    print("\nStep 19: Verifying email submission...")

    try:
        success_message = WebDriverWait(driver, 15).until(
            EC.visibility_of_element_located(
                (
                    By.XPATH,
                    "//*[contains(translate(normalize-space(.),"
                    "'ABCDEFGHIJKLMNOPQRSTUVWXYZ',"
                    "'abcdefghijklmnopqrstuvwxyz'),"
                    "'email sent') or "
                    "contains(translate(normalize-space(.),"
                    "'ABCDEFGHIJKLMNOPQRSTUVWXYZ',"
                    "'abcdefghijklmnopqrstuvwxyz'),"
                    "'successfully sent')]",
                )
            )
        )

        print("------------------------------------------")
        print("TEST PASSED: Email Successfully Sent.")
        print("Confirmation:", success_message.text)
        print("------------------------------------------")

        verify_sent_email(driver, wait, EXPECTED_RECIPIENT, selected_subject)

    except TimeoutException as error:
        raise RuntimeError(
            "Email submission could not be verified: no success confirmation appeared."
        ) from error

    # ==========================================
    # STEP 21: FINAL SUMMARY
    # ==========================================
    print("\n===================================")
    print("TC-TEL-05 SUMMARY")
    print("===================================")
    print("\n==========================================")
    print("TC-TEL-05: AUTOMATION FINISHED")
    print("Login successful.")
    print("Target lead verified.")
    print("Recipient checked.")
    print("Subject template selected.")
    print("Placeholders replaced and verified.")
    print("Send action completed.")
    print("Sent email verified in Emails log.")
    print("==========================================")

except TimeoutException:
    print("\nTC-TEL-05: TEST FAILED")
    print("A required element did not appear in time.")
    print("Current URL:", driver.current_url)
    sys.exit(1)

except Exception as error:
    print("\nTC-TEL-05: TEST FAILED")
    print("Error type:", type(error).__name__)
    print("Error details:", error)
    sys.exit(1)

finally:
    # Keep the browser open so you can inspect the Emails page.
    # Set KEEP_BROWSER_OPEN=0 (e.g. for CI runs) to close it automatically.
    if os.getenv("KEEP_BROWSER_OPEN", "1") == "1":
        try:
            input("\nPress Enter to close the browser...")
        except EOFError:
            pass
    driver.quit()
