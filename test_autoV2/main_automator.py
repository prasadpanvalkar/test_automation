import tkinter as tk
from tkinter import simpledialog
import undetected_chromedriver as uc
from selenium.webdriver.common.by import By
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC
from selenium.webdriver.common.desired_capabilities import DesiredCapabilities
from dotenv import load_dotenv
import json
import os
import time

# --- MODIFIED IMPORT ---
# Import the new Gemini-powered solver and give it an alias for clarity.
import gemini_solver as ai_solver

# --- Configuration ---
CONFIG_FILE = 'config.json'
USER_DATA_DIR = 'selenium_profile' # Directory to store session cookies

class TestAutomator:
    """
    A class to automate logging into a web platform and solving test questions.
    """
    def __init__(self):
        print("[DEBUG] Initializing the Test Automator.")
        self.config = self._load_config()
        self.test_type = None  # Will be set to 'practice' or 'exam'
        
        # Initialize the AI solver; it will use the key loaded into the environment
        try:
            self.solver = ai_solver.AIAnswerSolver()
        except ValueError as e:
            print(f"[FATAL ERROR] {e}")
            print("[FATAL ERROR] The script cannot continue without the AI solver. Exiting.")
            exit()

        self.driver = self._setup_driver()

    def _load_config(self):
        """Loads configuration from the JSON file."""
        print(f"[DEBUG] Loading configuration from {CONFIG_FILE}.")
        try:
            with open(CONFIG_FILE, 'r') as f:
                return json.load(f)
        except FileNotFoundError:
            print(f"[ERROR] Configuration file '{CONFIG_FILE}' not found. Please create it.")
            exit()

    def _setup_driver(self):
        """Sets up the Selenium WebDriver with a persistent profile."""
        print("[DEBUG] Setting up Selenium WebDriver.")
        
        caps = DesiredCapabilities().CHROME
        caps["pageLoadStrategy"] = "eager"

        options = uc.ChromeOptions()
        profile_path = os.path.join(os.getcwd(), USER_DATA_DIR)
        options.add_argument(f'--user-data-dir={profile_path}')
        
        # Add basic options for stability
        options.add_argument('--disable-web-security')
        options.add_argument('--disable-features=VizDisplayCompositor')
        options.add_argument('--no-sandbox')
        options.add_argument('--disable-dev-shm-usage')
        options.add_argument('--disable-blink-features=AutomationControlled')
        
        # Start maximized instead of fullscreen to avoid issues
        options.add_argument('--start-maximized')
        
        print(f"[DEBUG] Session data will be stored in: {profile_path}")
        
        try:
            start_time = time.time()
            driver = uc.Chrome(options=options, desired_capabilities=caps, use_subprocess=False)
            
            # Execute script to hide automation indicators
            driver.execute_script("Object.defineProperty(navigator, 'webdriver', {get: () => undefined})")
            
            end_time = time.time()
            print(f"[DEBUG][TIMER] WebDriver initialization took: {end_time - start_time:.2f} seconds.")
            return driver
        except Exception as e:
            print(f"[ERROR] Failed to initialize Chrome Driver: {e}")
            print("\n[TROUBLESHOOTING] This error is often caused by Antivirus or Firewall software.")
            exit()

    def _is_logged_in(self):
        """
        Checks if the user is already logged in by looking for the program link.
        """
        print("[DEBUG] Checking for existing login session by looking for the program link...")
        try:
            program_link_selector = (By.XPATH, "//a[.//div[text()='Post-paid Model']]")
            
            WebDriverWait(self.driver, 5).until(
                EC.presence_of_element_located(program_link_selector)
            )
            print("[INFO] Logged in. Program link found.")
            return True
        except Exception:
            print("[INFO] Not logged in or on the wrong page.")
            return False

    def _get_otp_from_user(self):
        """Creates a Tkinter dialog to get the OTP from the user."""
        print("[INFO] Waiting for user to enter OTP...")
        root = tk.Tk()
        root.withdraw()
        otp = simpledialog.askstring("OTP Input", "Please enter the OTP you received:", parent=root)
        root.destroy()
        if otp:
            print(f"[DEBUG] OTP received from user: {otp.strip()}")
            return otp.strip()
        return None
            
    def login(self):
        """Handles the entire login process."""
        print(f"[INFO] Opening login page: {self.config['login_url']}")
        self.driver.get(self.config['login_url'])

        if self._is_logged_in():
            print("[INFO] Already logged in. Clicking on the program to navigate.")
            try:
                current_window = self.driver.current_window_handle
                program_link_selector = (By.XPATH, "//a[.//div[text()='Post-paid Model']]")
                program_link = WebDriverWait(self.driver, 10).until(
                    EC.element_to_be_clickable(program_link_selector)
                )
                program_link.click()
                
                WebDriverWait(self.driver, 10).until(EC.number_of_windows_to_be(2))
                for window_handle in self.driver.window_handles:
                    if window_handle != current_window:
                        self.driver.switch_to.window(window_handle)
                        break
                print("[SUCCESS] Navigated to the learning page in a new tab.")
                return True
            except Exception as e:
                print(f"[ERROR] Could not click the program link or switch tabs: {e}")
                return False

        try:
            mobile_input = WebDriverWait(self.driver, 10).until(
                EC.element_to_be_clickable((By.NAME, 'phone'))
            )
            mobile_input.send_keys(self.config['mobile_number'])
            print("[INFO] Mobile number entered successfully.")

            get_otp_button = WebDriverWait(self.driver, 10).until(
                EC.element_to_be_clickable((By.ID, 'getOTPButton'))
            )
            get_otp_button.click()
            print("[INFO] 'Get OTP' button clicked.")

            otp_code = self._get_otp_from_user()
            if not otp_code or len(otp_code) != 6:
                print("[ERROR] Invalid OTP entered. Aborting.")
                return False

            otp_inputs = WebDriverWait(self.driver, 10).until(
                EC.visibility_of_all_elements_located((By.XPATH, "//input[contains(@class, 'otp-input-container')]"))
            )
            for i, digit in enumerate(otp_code):
                if i < len(otp_inputs):
                    otp_inputs[i].send_keys(digit)
                    time.sleep(0.1)
            print("[INFO] OTP entered successfully.")

            login_button = WebDriverWait(self.driver, 10).until(
                EC.element_to_be_clickable((By.ID, 'verifyButton'))
            )
            login_button.click()
            print("[INFO] Final login button clicked.")
            
            # After login, re-check and navigate
            time.sleep(5) # Wait for the new page to settle
            if self._is_logged_in():
                print("[SUCCESS] Login successful!")
                # We need to call the navigation part again
                return self.login()
            else:
                print("[FAILURE] Login failed.")
                return False

        except Exception as e:
            print(f"[ERROR] An error occurred during the login process: {e}")
            return False
    
    def solve_question_and_continue(self):
        """Scrapes, solves, and submits a single question, then moves to the next."""
        try:
            # --- Adaptive behavior based on test type ---
            if self.test_type == 'exam':
                # For exam tests: Aggressive focus management (proctoring)
                self._maintain_test_window_focus()
                self._handle_modal_dialogs()
            elif self.test_type == 'practice':
                # For practice tests: Minimal intervention
                self._handle_modal_dialogs_minimal()
            
            # --- Updated Selectors for both formats ---
            question_selector = (By.ID, "generic-question-wrapper-id")
            options_selector = (By.XPATH, "//div[contains(@class, 'RadioGroup___StyledBaseRadioButtonWrapper')]//span[@data-testid='text']")
            submit_button_selector = (By.XPATH, "//button[@data-testid='submit']")
            next_question_button_selector = (By.XPATH, "//button[contains(., 'Next') or contains(., 'Continue')]")

            # 1. Scrape Question and Options
            print("\n[SOLVER] Looking for the next question...")
            question_element = WebDriverWait(self.driver, 20).until(
                EC.visibility_of_element_located(question_selector)
            )
            option_elements = WebDriverWait(self.driver, 20).until(
                EC.visibility_of_all_elements_located(options_selector)
            )
            
            question_text = question_element.text.strip()
            options_text = [opt.text.strip() for opt in option_elements]

            print(f"[SOLVER] Question found: {question_text}")
            print(f"[SOLVER] Options found: {options_text}")

            # 2. Get Answer from AI using the initialized solver instance
            ai_answer = self.solver.get_answer(question_text, options_text)
            if not ai_answer:
                print("[SOLVER][ERROR] AI did not provide an answer. Cannot continue.")
                return False

            # 3. Pre-click behavior based on test type
            if self.test_type == 'exam':
                self._maintain_test_window_focus()
                self._handle_modal_dialogs()
            elif self.test_type == 'practice':
                self._handle_modal_dialogs_minimal()
            
            # 4. Select the Correct Option on the Page
            print(f"[SOLVER] Attempting to select option: '{ai_answer}'")
            answer_option_xpath = f"//span[@data-testid='text' and normalize-space()='{ai_answer}']/ancestor::label"
            
            # Try multiple approaches to click the option
            success = self._click_option_with_retry(answer_option_xpath, ai_answer)
            if not success:
                # Fallback: Try alternative XPath strategies
                print("[SOLVER] Primary XPath failed, trying alternative approaches...")
                
                alternative_xpaths = [
                    f"//label[@data-testid='{ai_answer}']",
                    f"//label[.//span[normalize-space()='{ai_answer}']]",
                    f"//div[contains(@class, 'RadioGroup')]//label[.//span[text()='{ai_answer}']]",
                    f"//*[normalize-space()='{ai_answer}']/ancestor::label",
                ]
                
                for alt_xpath in alternative_xpaths:
                    print(f"[SOLVER] Trying alternative XPath: {alt_xpath}")
                    success = self._click_option_with_retry(alt_xpath, ai_answer)
                    if success:
                        break
                
                if not success:
                    # Final fallback: Manual coordinate clicking based on option position
                    print("[SOLVER] All XPath methods failed, trying coordinate-based selection...")
                    success = self._fallback_coordinate_click(ai_answer, options_text)
            
            if not success:
                print("[SOLVER][ERROR] Could not select the option after all attempts.")
                return False
            
            print("[SOLVER] Option selected successfully.")
            time.sleep(1) # Brief pause after selecting

            # 5. Pre-submit behavior based on test type
            if self.test_type == 'exam':
                self._maintain_test_window_focus()
                self._handle_modal_dialogs()
            elif self.test_type == 'practice':
                self._handle_modal_dialogs_minimal()
            
            # 6. Click Submit
            submit_button = WebDriverWait(self.driver, 10).until(
                EC.element_to_be_clickable(submit_button_selector)
            )
            submit_button.click()
            print("[SOLVER] 'Submit' button clicked.")
            time.sleep(1) # Wait for result/next button to appear

            # 7. Pre-next behavior based on test type
            if self.test_type == 'exam':
                self._maintain_test_window_focus()
                self._handle_modal_dialogs()
            elif self.test_type == 'practice':
                self._handle_modal_dialogs_minimal()

            # 8. Click Next Question - Enhanced Logic
            print("[SOLVER] Looking for 'Next' or 'Continue' button...")
            
            # First, wait for the page to settle after submission
            time.sleep(3)
            
            # Check if the question element still exists to determine if we moved to next question
            try:
                # Look for the question container to see if page has changed
                current_question = self.driver.find_element(By.ID, "generic-question-wrapper-id")
                current_question_text = current_question.text.strip()
                
                if current_question_text != question_text:
                    print("[SOLVER] Page automatically moved to next question.")
                    return True
                    
            except:
                # If question container not found, we might be on a different page
                print("[SOLVER] Question container not found - checking page state...")
                pass
            
            # Try to find and click next button
            try:
                # Extended list of selectors for next button
                next_button_selectors = [
                    # Standard button texts
                    (By.XPATH, "//button[contains(text(), 'Next')]"),
                    (By.XPATH, "//button[contains(text(), 'Continue')]"),
                    (By.XPATH, "//button[contains(text(), 'Next Question')]"),
                    (By.XPATH, "//button[contains(., 'Next')]"),
                    (By.XPATH, "//button[contains(., 'Continue')]"),
                    
                    # Data testid attributes
                    (By.XPATH, "//button[@data-testid='next']"),
                    (By.XPATH, "//button[@data-testid='continue']"),
                    (By.XPATH, "//button[@data-testid='next-question']"),
                    
                    # Any clickable element with navigation text
                    (By.XPATH, "//*[contains(text(), 'Next') and (self::button or self::a or contains(@class, 'button') or @role='button')]"),
                    (By.XPATH, "//*[contains(text(), 'Continue') and (self::button or self::a or contains(@class, 'button') or @role='button')]"),
                    
                    # Links that might navigate
                    (By.XPATH, "//a[contains(text(), 'Next')]"),
                    (By.XPATH, "//a[contains(text(), 'Continue')]"),
                ]
                
                next_button = None
                found_selector = None
                
                for selector in next_button_selectors:
                    try:
                        next_button = WebDriverWait(self.driver, 2).until(
                            EC.element_to_be_clickable(selector)
                        )
                        found_selector = selector[1]
                        print(f"[SOLVER] Found next button with selector: {found_selector}")
                        break
                    except:
                        continue
                
                if next_button:
                    # Try multiple click methods
                    click_methods = [
                        ("JavaScript click", lambda: self.driver.execute_script("arguments[0].click();", next_button)),
                        ("Direct click", lambda: next_button.click()),
                        ("ActionChains click", lambda: self._action_chains_click_element(next_button))
                    ]
                    
                    for method_name, click_method in click_methods:
                        try:
                            click_method()
                            print(f"[SOLVER] 'Next' button clicked using {method_name}.")
                            time.sleep(2)
                            return True
                        except Exception as click_error:
                            print(f"[SOLVER] {method_name} failed: {click_error}")
                            continue
                    
                    print("[SOLVER] All click methods failed for next button.")
                
                # If no explicit next button found, check if we need to navigate differently
                print("[SOLVER] No standard next button found. Checking alternative navigation...")
                
                # Look for any buttons that might advance the test
                all_buttons = self.driver.find_elements(By.TAG_NAME, "button")
                for button in all_buttons:
                    if button.is_displayed() and button.is_enabled():
                        button_text = (button.get_attribute('textContent') or '').strip().lower()
                        if any(word in button_text for word in ['next', 'continue', 'proceed', 'forward', '→', '>']):
                            print(f"[SOLVER] Found potential next button: '{button_text}' - attempting click")
                            try:
                                self.driver.execute_script("arguments[0].click();", button)
                                time.sleep(2)
                                return True
                            except:
                                continue
                
                # Check if test automatically proceeds (some tests don't need next button)
                time.sleep(3)
                try:
                    new_question_element = self.driver.find_element(By.ID, "generic-question-wrapper-id")
                    new_question_text = new_question_element.text.strip()
                    if new_question_text != question_text:
                        print("[SOLVER] Test automatically proceeded to next question.")
                        return True
                except:
                    pass
                
                # Check for test completion indicators
                completion_indicators = [
                    "test completed", "exam finished", "all questions", "submit test", 
                    "finish test", "test complete", "exam complete", "thank you",
                    "congratulations", "results", "score"
                ]
                
                page_text = self.driver.page_source.lower()
                for indicator in completion_indicators:
                    if indicator in page_text:
                        print(f"[SOLVER] Test completion detected: '{indicator}' found in page")
                        return False
                
                # Final check - if URL changed, we might have moved on
                current_url = self.driver.current_url
                if current_url != self.driver.current_url:
                    print("[SOLVER] URL changed - test may have progressed")
                    return True
                
                print("[SOLVER] Unable to find navigation method. This might be the last question or the test interface has changed.")
                print("[SOLVER] Continuing to attempt finding next question...")
                return False
                
            except Exception as e:
                print(f"[SOLVER] Navigation logic error: {e}")
                return False
            
            return True # Successfully completed one cycle

        except Exception as e:
            print(f"\n[SOLVER][INFO] Could not continue solving. The test might be over or an element was not found.")
            print(f"[DEBUG] Details: {e}")
            return False

    def _handle_modal_dialogs_minimal(self):
        """Minimal modal dialog handling for practice tests - no aggressive focus management."""
        try:
            # Quick check for any obvious modals without complex focus management
            overlays = self.driver.find_elements(By.XPATH, "//div[contains(@class, 'overlay') or contains(@class, 'Modal')]")
            for overlay in overlays:
                if overlay.is_displayed():
                    # Try to dismiss with Escape key
                    from selenium.webdriver.common.keys import Keys
                    self.driver.find_element(By.TAG_NAME, 'body').send_keys(Keys.ESCAPE)
                    time.sleep(0.5)
                    return
        except Exception as e:
            pass  # Ignore errors in practice mode

    def _maintain_test_window_focus(self):
        """Aggressively maintain focus on the test window to prevent proctoring modal."""
        try:
            # Multiple focus strategies
            self.driver.switch_to.window(self.driver.current_window_handle)
            
            # JavaScript focus commands
            self.driver.execute_script("""
                window.focus();
                document.body.focus();
                document.body.click();
                
                // Try to enter fullscreen if not already
                if (!document.fullscreenElement && !document.webkitFullscreenElement && !document.mozFullScreenElement) {
                    var elem = document.documentElement;
                    if (elem.requestFullscreen) {
                        elem.requestFullscreen();
                    } else if (elem.webkitRequestFullscreen) {
                        elem.webkitRequestFullscreen();
                    } else if (elem.mozRequestFullScreen) {
                        elem.mozRequestFullScreen();
                    } else if (elem.msRequestFullscreen) {
                        elem.msRequestFullscreen();
                    }
                }
                
                // Prevent any blur events
                window.addEventListener('blur', function(e) {
                    setTimeout(function() {
                        window.focus();
                    }, 10);
                });
            """)
            
            # Make sure window is maximized
            try:
                self.driver.maximize_window()
            except:
                pass
                
            time.sleep(0.2)
        except Exception as e:
            print(f"[SOLVER][DEBUG] Error maintaining test window focus: {e}")

    def _handle_modal_dialogs(self):
        """Handle any modal dialogs that might be blocking interactions."""
        try:
            print("[SOLVER] Checking for modal dialogs...")
            
            # Wait a moment for any modals to appear
            time.sleep(0.5)
            
            modal_dismissed = False
            
            # Strategy 1: Look for the specific warning modal structure you provided
            try:
                warning_modal = self.driver.find_element(By.XPATH, "//div[contains(@class, 'ReactModal__Overlay') and contains(@class, 'continuous-moderation-modal-overlay-styles')]")
                if warning_modal.is_displayed():
                    print("[SOLVER] Warning modal detected! Attempting to close it...")
                    
                    # Look for the OK button within this specific modal
                    ok_button = warning_modal.find_element(By.XPATH, ".//button[.//span[contains(text(), 'OK')]]")
                    if ok_button.is_displayed():
                        # Scroll to the button and click it
                        self.driver.execute_script("arguments[0].scrollIntoView(true);", ok_button)
                        time.sleep(0.5)
                        self.driver.execute_script("arguments[0].click();", ok_button)
                        print("[SOLVER] Warning modal closed by clicking OK button.")
                        time.sleep(2)  # Wait longer for modal to disappear
                        modal_dismissed = True
                        return
            except:
                pass
            
            # Strategy 2: Look for any ReactModal overlay
            try:
                overlays = self.driver.find_elements(By.CLASS_NAME, "ReactModal__Overlay")
                for overlay in overlays:
                    if overlay.is_displayed():
                        print("[SOLVER] ReactModal overlay found.")
                        
                        # Try to find OK button in this overlay
                        try:
                            ok_buttons = overlay.find_elements(By.XPATH, ".//button")
                            for button in ok_buttons:
                                if button.is_displayed():
                                    button_text = button.get_attribute('textContent') or ''
                                    if 'OK' in button_text or 'ok' in button_text.lower():
                                        self.driver.execute_script("arguments[0].click();", button)
                                        print(f"[SOLVER] Modal closed by clicking button: {button_text}")
                                        time.sleep(2)
                                        modal_dismissed = True
                                        return
                        except:
                            pass
                        
                        # If no OK button found, try clicking the overlay itself to dismiss
                        try:
                            self.driver.execute_script("arguments[0].click();", overlay)
                            print("[SOLVER] Modal dismissed by clicking overlay.")
                            time.sleep(2)
                            modal_dismissed = True
                            return
                        except:
                            pass
            except:
                pass
            
            # Strategy 3: Look for continuous-moderation-modal class
            try:
                moderation_modals = self.driver.find_elements(By.CLASS_NAME, "continuous-moderation-modal-overlay-styles")
                for modal in moderation_modals:
                    if modal.is_displayed():
                        print("[SOLVER] Continuous moderation modal found.")
                        # Try Escape key
                        from selenium.webdriver.common.keys import Keys
                        self.driver.find_element(By.TAG_NAME, 'body').send_keys(Keys.ESCAPE)
                        print("[SOLVER] Tried Escape key on moderation modal.")
                        time.sleep(2)
                        modal_dismissed = True
                        return
            except:
                pass
            
            # Strategy 4: Universal approach - look for any button with OK text
            try:
                ok_buttons = self.driver.find_elements(By.XPATH, "//button[contains(., 'OK') or contains(., 'ok')]")
                for button in ok_buttons:
                    if button.is_displayed():
                        try:
                            # Check if this button is in a modal context
                            modal_parent = button.find_element(By.XPATH, "./ancestor::div[contains(@class, 'Modal') or contains(@class, 'modal') or contains(@class, 'overlay')]")
                            if modal_parent.is_displayed():
                                self.driver.execute_script("arguments[0].click();", button)
                                print("[SOLVER] Modal closed by clicking OK in modal context.")
                                time.sleep(2)
                                modal_dismissed = True
                                return
                        except:
                            continue
            except:
                pass
            
            if not modal_dismissed:
                print("[SOLVER] No modal dialogs detected or they couldn't be dismissed.")
                
        except Exception as e:
            print(f"[SOLVER][DEBUG] Error handling modal dialogs: {e}")

    def _click_option_with_retry(self, xpath, option_text):
        """Try multiple methods to click the option with retries and fresh element lookups."""
        max_attempts = 3 if self.test_type == 'practice' else 5  # Fewer attempts for practice
        
        for attempt in range(max_attempts):
            try:
                print(f"[SOLVER] Click attempt {attempt + 1}/{max_attempts}")
                
                # Handle modal dialogs based on test type
                if self.test_type == 'exam':
                    self._handle_modal_dialogs()
                    self._ensure_test_focus_minimal()
                elif self.test_type == 'practice':
                    self._handle_modal_dialogs_minimal()
                
                # Wait a bit for any DOM changes to settle
                time.sleep(0.5 if self.test_type == 'practice' else 1)
                
                # Find the element freshly each time
                correct_option = WebDriverWait(self.driver, 10).until(
                    EC.element_to_be_clickable((By.XPATH, xpath))
                )
                
                # Scroll the element into view
                self.driver.execute_script("arguments[0].scrollIntoView({behavior: 'smooth', block: 'center'});", correct_option)
                time.sleep(0.5)
                
                # Try different click methods with fresh element lookups
                click_methods = [
                    self._try_javascript_click,
                    self._try_action_chains_click,
                    self._try_direct_click,
                ]
                
                for i, click_method in enumerate(click_methods):
                    try:
                        print(f"[SOLVER] Trying click method {i + 1}: {click_method.__name__}")
                        
                        # Get fresh element reference for each click method
                        fresh_element = self.driver.find_element(By.XPATH, xpath)
                        
                        if click_method(fresh_element, option_text):
                            print(f"[SOLVER] Successfully clicked option '{option_text}' using {click_method.__name__}")
                            return True
                            
                    except Exception as click_error:
                        print(f"[SOLVER] Click method {i + 1} failed: {click_error}")
                        time.sleep(0.2)
                        continue
                
            except Exception as e:
                print(f"[SOLVER] Attempt {attempt + 1} failed: {e}")
                if attempt < max_attempts - 1:
                    wait_time = 1 if self.test_type == 'practice' else 3
                    print(f"[SOLVER] Waiting {wait_time} seconds before retry {attempt + 2}...")
                    time.sleep(wait_time)
                    continue
        
        print(f"[SOLVER] All {max_attempts} attempts failed to click option '{option_text}'")
        return False

    def _ensure_test_focus_minimal(self):
        """Minimal focus ensuring to avoid triggering proctoring detection."""
        try:
            # Force focus back to the test window
            self.driver.switch_to.window(self.driver.current_window_handle)
            
            # Execute multiple JavaScript focus commands
            self.driver.execute_script("""
                window.focus();
                document.body.focus();
                if (document.activeElement) {
                    document.activeElement.blur();
                }
            """)
            
            # Try to maximize if not already
            try:
                self.driver.maximize_window()
            except:
                pass
                
            # Try to request fullscreen to prevent detection
            try:
                self.driver.execute_script("""
                    if (!document.fullscreenElement) {
                        document.documentElement.requestFullscreen().catch(e => console.log('Fullscreen failed:', e));
                    }
                """)
            except:
                pass
                
            time.sleep(0.5)
        except Exception as e:
            print(f"[SOLVER][DEBUG] Error ensuring minimal focus: {e}")

    def _action_chains_click_element(self, element):
        """Helper method to click an element using ActionChains."""
        from selenium.webdriver.common.action_chains import ActionChains
        actions = ActionChains(self.driver)
        actions.move_to_element(element).click().perform()

    def _try_javascript_click(self, element, option_text):
        """Try clicking using JavaScript."""
        try:
            self.driver.execute_script("arguments[0].click();", element)
            time.sleep(0.5)
            return True
        except Exception as e:
            print(f"[SOLVER] JavaScript click failed: {e}")
            return False

    def _try_action_chains_click(self, element, option_text):
        """Try clicking using ActionChains."""
        try:
            from selenium.webdriver.common.action_chains import ActionChains
            actions = ActionChains(self.driver)
            actions.move_to_element(element).pause(0.5).click().perform()
            time.sleep(0.5)
            return True
        except Exception as e:
            print(f"[SOLVER] ActionChains click failed: {e}")
            return False

    def _try_direct_click(self, element, option_text):
        """Try direct element click."""
        try:
            element.click()
            time.sleep(0.5)
            return True
        except Exception as e:
            print(f"[SOLVER] Direct click failed: {e}")
            return False

    def _fallback_coordinate_click(self, target_option, all_options):
        """Fallback method: Click based on option position when XPath fails."""
        try:
            print(f"[SOLVER] Attempting coordinate-based click for option: '{target_option}'")
            
            # Find the index of our target option
            try:
                target_index = all_options.index(target_option)
                print(f"[SOLVER] Target option '{target_option}' is at index {target_index}")
            except ValueError:
                print(f"[SOLVER] Target option '{target_option}' not found in options list")
                return False
            
            # Find all radio button elements (regardless of text content)
            radio_selectors = [
                "//input[@type='radio']",
                "//label[contains(@class, 'radioButtonLabel')]",
                "//div[contains(@class, 'RadioGroup')]//label",
            ]
            
            for selector in radio_selectors:
                try:
                    radio_elements = self.driver.find_elements(By.XPATH, selector)
                    if len(radio_elements) >= len(all_options):
                        print(f"[SOLVER] Found {len(radio_elements)} radio elements with selector: {selector}")
                        
                        if target_index < len(radio_elements):
                            target_element = radio_elements[target_index]
                            
                            # Try clicking the element at the calculated index
                            self.driver.execute_script("arguments[0].scrollIntoView({behavior: 'smooth', block: 'center'});", target_element)
                            time.sleep(1)
                            
                            # Highlight the element
                            self.driver.execute_script("arguments[0].style.border='3px solid blue'", target_element)
                            time.sleep(0.5)
                            
                            # Try JavaScript click
                            self.driver.execute_script("arguments[0].click();", target_element)
                            print(f"[SOLVER] Successfully clicked element at index {target_index}")
                            return True
                            
                except Exception as e:
                    print(f"[SOLVER] Coordinate method failed with selector {selector}: {e}")
                    continue
                    
            return False
            
        except Exception as e:
            print(f"[SOLVER] Fallback coordinate click failed: {e}")
            return False

    def _setup_exam_environment(self):
        """Setup aggressive anti-proctoring measures for exam tests."""
        try:
            print("[EXAM SETUP] Applying anti-proctoring measures...")
            
            # Maximize and focus the window
            self.driver.maximize_window()
            self.driver.switch_to.window(self.driver.current_window_handle)
            
            # Enter fullscreen mode and maintain it
            self.driver.execute_script("""
                // Enter fullscreen
                if (!document.fullscreenElement) {
                    document.documentElement.requestFullscreen().catch(e => console.log('Fullscreen failed:', e));
                }
                
                // Prevent fullscreen exit
                document.addEventListener('fullscreenchange', function() {
                    if (!document.fullscreenElement) {
                        setTimeout(function() {
                            document.documentElement.requestFullscreen().catch(e => console.log('Re-fullscreen failed:', e));
                        }, 100);
                    }
                });
                
                // Maintain focus
                window.focus();
                document.body.focus();
                
                // Prevent blur events
                window.addEventListener('blur', function(e) {
                    setTimeout(function() {
                        window.focus();
                    }, 10);
                });
            """)
            
            print("[EXAM SETUP] Fullscreen mode activated and focus locked.")
            time.sleep(2)
            
        except Exception as e:
            print(f"[EXAM SETUP] Error setting up exam environment: {e}")

    def start_auto_detection(self):
        """Continuously detects and handles practice or exam tests until browser is closed."""
        print("\n[PHASE 2] Starting Continuous Auto-Detection Mode.")
        print("\n" + "*"*60)
        print("CONTINUOUS MODE: Waiting for tests...")
        print("Open your test (practice or exam) in a new tab whenever ready.")
        print("The script will automatically detect and solve tests.")
        print("Press Ctrl+C or close browser to stop.")
        print("*"*60 + "\n")

        while True:
            try:
                # Check all browser tabs for test URLs
                test_tab_found = False
                original_handle = self.driver.current_window_handle
                
                for handle in self.driver.window_handles:
                    try:
                        self.driver.switch_to.window(handle)
                        current_url = self.driver.current_url
                        
                        if "/practice/" in current_url:
                            print(f"\n[SUCCESS] Found PRACTICE test tab with URL: {current_url}")
                            self.test_type = "practice"
                            test_tab_found = True
                            break
                        elif "/exam/" in current_url:
                            print(f"\n[SUCCESS] Found EXAM test tab with URL: {current_url}")
                            self.test_type = "exam"
                            test_tab_found = True
                            break
                    except:
                        # Handle cases where tab might be closed or invalid
                        continue
                
                if test_tab_found:
                    # Apply different setup strategies based on test type
                    if self.test_type == "exam":
                        print(f"[INFO] Detected EXAM test. Applying strict proctoring countermeasures...")
                        self._setup_exam_environment()
                    else:
                        print(f"[INFO] Detected PRACTICE test. Using minimal intervention mode...")

                    print(f"[INFO] Starting automated solving process for {self.test_type.upper()} test...")
                    question_count = 1
                    
                    # Continue solving until no more questions
                    while True:
                        success = self.solve_question_and_continue()
                        if success:
                            print(f"\n--- Question {question_count} Solved ---")
                            question_count += 1
                        else:
                            print(f"\n[INFO] No more questions found. Test appears to be complete.")
                            print(f"[INFO] Total questions solved: {question_count - 1}")
                            break
                    
                    print(f"\n[SUCCESS] {self.test_type.capitalize()} automation complete!")
                    print("[INFO] Returning to continuous monitoring for next test...")
                    
                    # Reset test type for next detection
                    self.test_type = None
                
                else:
                    # No test found, switch back to original handle and wait
                    try:
                        self.driver.switch_to.window(original_handle)
                    except:
                        # Original handle might be invalid, switch to first available
                        if self.driver.window_handles:
                            self.driver.switch_to.window(self.driver.window_handles[0])
                
                # Wait before checking again
                time.sleep(3)
                
                # Check if browser is still open
                try:
                    self.driver.title  # This will throw an exception if browser is closed
                except:
                    print("\n[INFO] Browser closed. Ending continuous automation.")
                    break
                    
            except KeyboardInterrupt:
                print("\n[INFO] Script interrupted by user (Ctrl+C). Exiting...")
                break
            except Exception as e:
                print(f"\n[WARNING] Error in continuous monitoring: {e}")
                print("[INFO] Continuing to monitor for tests...")
                time.sleep(5)
                continue

    def close(self):
        """Closes the WebDriver."""
        print("[DEBUG] Closing the WebDriver.")
        if self.driver:
            self.driver.quit()

if __name__ == "__main__":
    # Load environment variables from the .env file
    load_dotenv()
    
    automator = TestAutomator()
    
    if automator.login():
        print("\n[INFO] Login successful! Starting continuous automation mode...")
        
        try:
            # Start continuous auto-detection (this will run until browser closes or Ctrl+C)
            automator.start_auto_detection()
            
        except KeyboardInterrupt:
            print("\n[INFO] Script interrupted by user. Exiting...")
        except Exception as e:
            print(f"\n[ERROR] An error occurred: {e}")
        
    else:
        print("[ERROR] Login failed. Cannot continue.")
    
    try:
        automator.close()
    except:
        pass
    
    print("\n[INFO] Automation script finished. Thank you!")
    
