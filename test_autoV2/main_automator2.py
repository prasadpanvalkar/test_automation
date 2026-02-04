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
            self.ai_solver = ai_solver.AIAnswerSolver()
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
        """Enhanced question solving that works with different question formats."""
        try:
            print("\n[SOLVER] Looking for the next question...")
            
            # Look for question text using multiple strategies
            question_text = ""
            question_element = None
            
            # Strategy 1: Look for specific question containers
            question_selectors = [
                "[data-testid*='question']",
                ".question-text",
                ".question-container", 
                "[class*='question']",
                "h1, h2, h3, h4, h5, h6"  # Sometimes questions are in headers
            ]
            
            for selector in question_selectors:
                try:
                    elements = self.driver.find_elements(By.CSS_SELECTOR, selector)
                    for element in elements:
                        text = element.get_attribute('textContent').strip()
                        if text and len(text) > 20 and not self._is_invalid_question_text(text):
                            question_element = element
                            question_text = text
                            print(f"[SOLVER] Found question using selector: {selector}")
                            break
                    if question_element:
                        break
                except:
                    continue
            
            # Strategy 2: If no specific container found, scan the page for question-like text
            if not question_text:
                try:
                    # Look for text that looks like questions
                    all_text_elements = self.driver.find_elements(By.XPATH, "//*[string-length(text()) > 20]")
                    for elem in all_text_elements:
                        text = elem.get_attribute('textContent').strip()
                        if any(indicator in text.lower() for indicator in ['considering', 'given', 'what', 'which', 'how', '?']):
                            if len(text) > 20 and len(text) < 500 and not self._is_invalid_question_text(text):
                                question_text = text
                                question_element = elem
                                break
                except:
                    pass
            
            if not question_text:
                print("[SOLVER] No question text found!")
                return False
            
            print(f"[SOLVER] Question found: {question_text[:100]}...")
            
            # Determine question type using the improved method
            question_type = self._determine_question_type()
            print(f"[SOLVER] Question type detected: {question_type}")
            
            # Handle based on type
            if question_type == 'multiple_choice':
                return self._handle_multiple_choice_question(question_text)
            elif question_type == 'text_input':
                return self._handle_text_input_question(question_text)
            elif question_type == 'ace_coding':
                return self._handle_ace_coding_question(question_text)
            else:
                print(f"[SOLVER] Unknown question type: {question_type}")
                return False
                
        except Exception as e:
            print(f"[SOLVER] Error solving current question: {e}")
            return False
        
    def _is_invalid_question_text(self, text):
        """Check if the text is invalid (JavaScript, CSS, etc.)"""
        print(f"[DEBUG] Checking text validity: {text[:50]}...")
        if not text:
            return True
        
        invalid_patterns = [
            '!function(', 'gtm.start', 'event:"gtm.js"', 'document.createElement',
            'window.', 'var ', 'function(', '{', '}', '/*', '*/', 'px;',
            'color:', 'margin:', 'padding:', 'javascript:', 'console.',
            '<iframe', 'googletagmanager', 'src="https://www.google',
            'GTM-', 'height="0"', 'width="0"'
        ]
        
        text_lower = text.lower()
        for pattern in invalid_patterns:
            if pattern.lower() in text_lower:
                return True
            
        if '<' in text and '>' in text:
            print("[DEBUG] Found HTML tags - marking as invalid")
            return True
        
            
        symbol_count = sum(1 for c in text if c in '{}[]();=+*/&|!@#$%^')
        if symbol_count > len(text) * 0.3:
            return True
        
        if len(text) < 10 or len(text) > 1000:
            return True
        
        return False

    def _extract_question_images(self, question_element):
        """Extract image URLs from the question for analysis."""
        image_urls = []
        try:
            images = question_element.find_elements(By.TAG_NAME, "img")
            for img in images:
                src = img.get_attribute("src")
                if src:
                    image_urls.append(src)
                    print(f"[SOLVER] Found image: {src}")
        except Exception as e:
            print(f"[SOLVER] Error extracting images: {e}")
        return image_urls

    def _determine_question_type(self):
        """Determine if this is a multiple choice, text input, or ACE editor question - FINAL VERSION."""
        try:
            # PRIORITY 1: Check for multiple choice options FIRST (most important)
            # Your platform's specific selectors
            mc_selectors = [
                (By.XPATH, "//div[contains(@class, 'RadioGroup___StyledBaseRadioButtonWrapper')]//span[@data-testid='text']"),
                (By.CSS_SELECTOR, 'input[type="radio"]'),
                (By.CSS_SELECTOR, '[data-testid*="option"]'),
                (By.CLASS_NAME, 'option-container'),
                (By.CSS_SELECTOR, '.RadioGroup'),
                (By.CSS_SELECTOR, 'label[for*="option"]')
            ]
            
            for selector_type, selector_value in mc_selectors:
                try:
                    elements = self.driver.find_elements(selector_type, selector_value)
                    if elements and len(elements) >= 2:  # At least 2 options
                        print(f"[SOLVER] Found {len(elements)} multiple choice options using {selector_value}")
                        return "multiple_choice"
                except:
                    continue
            
            # PRIORITY 2: Check for actual answer input fields (not ACE editors)
            # These are for questions where you need to type an answer
            answer_input_selectors = [
                (By.XPATH, "//textarea[@data-testid='input']"),  # Specific answer textareas
                (By.XPATH, "//input[@data-testid='input']"),     # Specific answer inputs
                (By.CSS_SELECTOR, 'textarea:not(.ace_text-input)'),  # Regular textareas (not ACE)
                (By.CSS_SELECTOR, 'input[type="text"]:not([readonly])')  # Text inputs that aren't readonly
            ]
            
            for selector_type, selector_value in answer_input_selectors:
                try:
                    elements = self.driver.find_elements(selector_type, selector_value)
                    if elements:
                        print(f"[SOLVER] Found text input field using {selector_value}")
                        return "text_input"
                except:
                    continue
            
            # PRIORITY 3: Check for ACE editor (code editing questions)
            # Only return this if we need to actually edit code
            try:
                ace_editor = self.driver.find_element(By.CSS_SELECTOR, '.ace_editor')
                if ace_editor.is_displayed():
                    
                    # IMPORTANT: Check if this is just code display or actual editing
                    # Look for readonly indicators
                    try:
                        ace_textarea = ace_editor.find_element(By.CSS_SELECTOR, '.ace_text-input')
                        is_readonly = ace_textarea.get_attribute('readonly')
                        
                        if is_readonly == 'true' or is_readonly == '':
                            print("[SOLVER] ACE editor is readonly - likely just code display for MC question")
                            # Re-check for multiple choice more aggressively
                            all_spans = self.driver.find_elements(By.TAG_NAME, 'span')
                            potential_options = []
                            for span in all_spans:
                                text = span.get_attribute('textContent').strip()
                                if text and len(text) < 50 and not any(code_word in text.lower() for code_word in ['class', 'def', 'import', 'editor']):
                                    potential_options.append(text)
                        
                            if len(potential_options) >= 2:
                                print(f"[SOLVER] Found {len(potential_options)} potential options despite readonly ACE editor")
                                return "multiple_choice"
                        else:
                            print("[SOLVER] ACE editor is editable - this is a coding question")
                            return "ace_coding"
                            
                    except Exception:
                        # If we can't determine readonly status, assume it's for editing
                        print("[SOLVER] Found ACE code editor (editability unknown)")
                        return "ace_coding"
            except Exception:
                pass
            
            # FINAL FALLBACK: Look for any clickable elements that might be options
            try:
                # Look for any elements that could be options
                potential_option_selectors = [
                    "//span[string-length(text()) > 0 and string-length(text()) < 100]",
                    "//div[contains(@class, 'option') or contains(@class, 'choice')]",
                    "//label[string-length(text()) > 0 and string-length(text()) < 100]"
                ]
                
                for selector in potential_option_selectors:
                    elements = self.driver.find_elements(By.XPATH, selector)
                    filtered_elements = []
                    
                    for elem in elements:
                        text = elem.get_attribute('textContent').strip()
                        # Filter out elements that are clearly not options
                        if (text and 
                            len(text) < 100 and 
                            not any(skip in text.lower() for skip in ['login', 'menu', 'header', 'footer', 'navigation']) and
                            not text.startswith('http')):
                            filtered_elements.append(text)
                
                if len(filtered_elements) >= 2:
                    print(f"[SOLVER] Found {len(filtered_elements)} potential options in fallback: {filtered_elements}")
                    return "multiple_choice"
            except Exception:
                pass
            
            print("[SOLVER] Could not determine question type - defaulting to multiple_choice")
            return "multiple_choice"  # Safe default
            
        except Exception as e:
            print(f"[SOLVER] Error determining question type: {e}")
            return "multiple_choice"

    def _handle_multiple_choice_question(self, question_text):
        """Enhanced multiple choice handler that works even with ACE editors present."""
        try:
            print("[SOLVER] Processing multiple choice question...")
            
            # Extract images from the current question area
            question_element = self.driver.find_element(By.CSS_SELECTOR, 'body')
            try:
                # Look for the specific question container
                question_containers = [
                    "[data-testid*='question']",
                    ".question-container",
                    ".question-text",
                    "[class*='question']"
                ]
                
                for container_selector in question_containers:
                    try:
                        question_element = self.driver.find_element(By.CSS_SELECTOR, container_selector)
                        break
                    except:
                        continue
            except:
                pass
            
            # Extract images for better context (improved filtering)
            image_urls = self._extract_question_images(question_element)
            
            # Enhance question text with image context AND ACE editor context
            enhanced_question_text = question_text
            
            # Check for ACE editors and extract code context
            ace_editors = self.driver.find_elements(By.CSS_SELECTOR, '.ace_editor')
            if ace_editors:
                print(f"[SOLVER] Found {len(ace_editors)} ACE editors - extracting code context")
                code_snippets = []
                
                for i, editor in enumerate(ace_editors):
                    try:
                        # Extract code from ACE editor
                        code_lines = editor.find_elements(By.CSS_SELECTOR, '.ace_line')
                        editor_code = []
                        
                        for line in code_lines:
                            line_text = line.get_attribute('textContent').strip()
                            if line_text:
                                editor_code.append(line_text)
                        
                        if editor_code:
                            code_snippet = '\n'.join(editor_code)
                            code_snippets.append(f"Code Block {i+1}:\n{code_snippet}")
                            print(f"[SOLVER] Extracted code from editor {i+1}: {code_snippet}")
                    
                    except Exception as e:
                        print(f"[SOLVER] Error extracting code from editor {i+1}: {e}")
                
                if code_snippets:
                    enhanced_question_text += f"\n\nCODE CONTEXT:\n" + "\n\n".join(code_snippets)
            
            if image_urls:
                enhanced_question_text += f"\n\nIMAGE CONTEXT: This question contains {len(image_urls)} image(s). "
                enhanced_question_text += "The images likely show test cases, code examples, or technical diagrams. "
                
                # Add specific context based on question content
                if "test cases" in question_text.lower():
                    enhanced_question_text += "For test case questions: Sample/visible test cases are usually 2-3, while total test cases are often 10-15."
                elif "output" in question_text.lower():
                    enhanced_question_text += "For output questions: Analyze the code logic step by step to determine the result."
                elif "solved correctly" in question_text.lower():
                    enhanced_question_text += "For code correctness questions: Look at the code implementation and check if it matches the expected solution pattern."
                elif "statement" in question_text.lower() and "read" in question_text.lower():
                    enhanced_question_text += "For code reading questions: Look at the code and identify which statements perform the specified action."
                
                print(f"[SOLVER] Enhanced question with {len(image_urls)} image(s)")
            
            # Enhanced option detection for your platform
            options_selector = (By.XPATH, "//div[contains(@class, 'RadioGroup___StyledBaseRadioButtonWrapper')]//span[@data-testid='text']")
            submit_button_selector = (By.XPATH, "//button[@data-testid='submit']")
           
            # Wait for options to load with multiple attempts
            option_elements = None
            for attempt in range(3):
                try:
                    option_elements = WebDriverWait(self.driver, 10).until(
                        EC.presence_of_all_elements_located(options_selector)
                    )
                    if option_elements:
                        break
                except:
                    print(f"[SOLVER] Attempt {attempt + 1}: Options not found with primary selector")
                    time.sleep(1)
            
            # Fallback option detection
            if not option_elements:
                print("[SOLVER] Primary option selector failed, trying fallback methods...")
                fallback_selectors = [
                    "//span[@data-testid='text']",
                    "//label[contains(@class, 'radio') or contains(@class, 'option')]//span",
                    "//div[contains(@class, 'option')]//span[not(contains(@class, 'ace_'))]",
                    "//span[string-length(text()) > 0 and string-length(text()) < 50]"  # Short text spans
                ]
                
                for fallback_selector in fallback_selectors:
                    try:
                        potential_options = self.driver.find_elements(By.XPATH, fallback_selector)
                        # Filter to get likely option elements
                        filtered_options = []
                        for elem in potential_options:
                            text = elem.get_attribute('textContent').strip()
                            if text and len(text) < 100 and not any(skip in text.lower() for skip in ['class', 'def', 'import', 'editor']):
                                filtered_options.append(elem)
                        
                        if len(filtered_options) >= 2:  # At least 2 options
                            option_elements = filtered_options
                            print(f"[SOLVER] Found {len(option_elements)} options using fallback selector: {fallback_selector}")
                            break
                    except:
                        continue
            
            if not option_elements:
                print("[SOLVER] No option elements found!")
                return False
           
            # Extract option texts
            options_text = []
            for i, opt in enumerate(option_elements):
                try:
                    text = opt.get_attribute('textContent').strip()
                    if text:
                        options_text.append(text)
                        print(f"[SOLVER] Option {i+1}: {text}")
                except:
                    continue
            
            if not options_text:
                print("[SOLVER] No option texts found!")
                return False
            
            print(f"[SOLVER] Found {len(options_text)} options.")
            
            # Send enhanced question (with image and code context) to AI
            print("[SOLVER] Sending enhanced question to AI...")
            ai_answer = self.ai_solver.get_answer(enhanced_question_text, options_text)
            
            if not ai_answer:
                print("[SOLVER][ERROR] AI did not provide an answer. Cannot continue.")
                return False
                
            # Pre-click behavior based on test type
            if hasattr(self, 'test_type'):
                if self.test_type == 'exam':
                    if hasattr(self, '_maintain_test_window_focus'):
                        self._maintain_test_window_focus()
                    if hasattr(self, '_handle_modal_dialogs'):
                        self._handle_modal_dialogs()
                elif self.test_type == 'practice':
                    if hasattr(self, '_handle_modal_dialogs_minimal'):
                        self._handle_modal_dialogs_minimal()
           
            print(f"[SOLVER] AI selected answer: '{ai_answer}'")
            print(f"[SOLVER] Attempting to select option: '{ai_answer}'")
            
            # Enhanced option clicking with better matching
            success = False
            
            # Try exact text match first
            for i, option_text in enumerate(options_text):
                if option_text.strip().lower() == ai_answer.strip().lower():
                    try:
                        if i < len(option_elements):
                            element = option_elements[i]
                            self.driver.execute_script("arguments[0].scrollIntoView(true);", element)
                            time.sleep(0.5)
                            self.driver.execute_script("arguments[0].click();", element)
                            print(f"[SOLVER] ✓ Successfully clicked exact match option: {option_text}")
                            success = True
                            break
                    except Exception as e:
                        print(f"[SOLVER] Error clicking option {i+1}: {e}")
                        continue
            
            # Try partial match if exact match failed
            if not success:
                for i, option_text in enumerate(options_text):
                    if ai_answer.lower() in option_text.lower() or option_text.lower() in ai_answer.lower():
                        try:
                            if i < len(option_elements):
                                element = option_elements[i]
                                self.driver.execute_script("arguments[0].scrollIntoView(true);", element)
                                time.sleep(0.5)
                                self.driver.execute_script("arguments[0].click();", element)
                                print(f"[SOLVER] ✓ Successfully clicked partial match option: {option_text}")
                                success = True
                                break
                        except Exception as e:
                            print(f"[SOLVER] Error clicking option {i+1}: {e}")
                            continue
            
            if not success:
                print(f"[SOLVER][ERROR] Could not select the option: {ai_answer}")
                return False
           
            print("[SOLVER] ✓ Option selected successfully.")
            time.sleep(1)
            
            # Submit and continue with enhanced error handling
            try:
                return self._submit_and_continue(submit_button_selector, question_text)
            except Exception as e:
                print(f"[SOLVER][ERROR] Error in submit and continue: {e}")
                # Try basic submit as fallback
                try:
                    submit_button = self.driver.find_element(By.XPATH, "//button[@data-testid='submit']")
                    submit_button.click()
                    print("[SOLVER] Basic submit button clicked")
                    time.sleep(2)
                    return True
                except:
                    print("[SOLVER][ERROR] All submit methods failed")
                    return False
           
        except Exception as e:
            print(f"[SOLVER][ERROR] Error handling multiple choice question: {e}")
            return False

# Helper methods with safe attribute checking:

    

    def _click_option_with_retry(self, xpath, answer_text, max_retries=3):
        """Click option with retry mechanism."""
        for attempt in range(max_retries):
            try:
                option_element = self.driver.find_element(By.XPATH, xpath)
                if option_element.is_displayed() and option_element.is_enabled():
                    # Scroll to element
                    self.driver.execute_script("arguments[0].scrollIntoView(true);", option_element)
                    time.sleep(0.5)
                    
                    # Try regular click first
                    try:
                        option_element.click()
                        print(f"[SOLVER] ✓ Successfully clicked option: {answer_text}")
                        return True
                    except:
                        # Try JavaScript click
                        self.driver.execute_script("arguments[0].click();", option_element)
                        print(f"[SOLVER] ✓ Successfully clicked option via JavaScript: {answer_text}")
                        return True
            except Exception as e:
                print(f"[SOLVER] Attempt {attempt + 1} failed: {e}")
                time.sleep(0.5)
        
        return False

    def _fallback_coordinate_click(self, ai_answer, options_text):
        """Fallback method using coordinate-based clicking."""
        try:
            # Find option by text matching
            for i, option_text in enumerate(options_text):
                if ai_answer.lower() in option_text.lower() or option_text.lower() in ai_answer.lower():
                    # Try to find the radio button or clickable element
                    radio_elements = self.driver.find_elements(By.CSS_SELECTOR, 'input[type="radio"]')
                    if i < len(radio_elements):
                        self.driver.execute_script("arguments[0].click();", radio_elements[i])
                        print(f"[SOLVER] ✓ Fallback click successful for option {i+1}")
                        return True
            return False
        except Exception as e:
            print(f"[SOLVER][ERROR] Fallback click failed: {e}")
            return False

    

    def _click_option_with_retry(self, xpath, answer_text, max_retries=3):
        """Click option with retry mechanism."""
        for attempt in range(max_retries):
            try:
                option_element = self.driver.find_element(By.XPATH, xpath)
                if option_element.is_displayed() and option_element.is_enabled():
                    # Scroll to element
                    self.driver.execute_script("arguments[0].scrollIntoView(true);", option_element)
                    time.sleep(0.5)
                
                    # Try regular click first
                    try:
                        option_element.click()
                        print(f"[SOLVER] ✓ Successfully clicked option: {answer_text}")
                        return True
                    except:
                        # Try JavaScript click
                        self.driver.execute_script("arguments[0].click();", option_element)
                        print(f"[SOLVER] ✓ Successfully clicked option via JavaScript: {answer_text}")
                        return True
            except Exception as e:
                print(f"[SOLVER] Attempt {attempt + 1} failed: {e}")
                time.sleep(0.5)
    
        return False

    def _fallback_coordinate_click(self, ai_answer, options_text):
        """Fallback method using coordinate-based clicking."""
        try:
            # Find option by text matching
            for i, option_text in enumerate(options_text):
                if ai_answer.lower() in option_text.lower() or option_text.lower() in ai_answer.lower():
                    # Try to find the radio button or clickable element
                    radio_elements = self.driver.find_elements(By.CSS_SELECTOR, 'input[type="radio"]')
                    if i < len(radio_elements):
                        self.driver.execute_script("arguments[0].click();", radio_elements[i])
                        print(f"[SOLVER] ✓ Fallback click successful for option {i+1}")
                        return True
            return False
        except Exception as e:
            print(f"[SOLVER][ERROR] Fallback click failed: {e}")
            return False

    def _handle_text_input_question(self, question_text):
        """Handle text input questions (coding, short answer, etc.)."""
        try:
            textarea_selector = (By.XPATH, "//textarea[@data-testid='input']")
            submit_button_selector = (By.XPATH, "//button[@data-testid='submit']")
            
            textarea_element = WebDriverWait(self.driver, 20).until(
                EC.visibility_of_element_located(textarea_selector)
            )
            
            print("[SOLVER] Found text input field")
            
            ai_answer = self.solver.get_text_answer(question_text)
            if not ai_answer:
                print("[SOLVER][ERROR] AI did not provide a text answer. Cannot continue.")
                return False

            print(f"[SOLVER] AI provided answer: {ai_answer[:100]}...")
            
            if self.test_type == 'exam':
                self._maintain_test_window_focus()
                self._handle_modal_dialogs()
            elif self.test_type == 'practice':
                self._handle_modal_dialogs_minimal()
            
            print("[SOLVER] Inputting answer into text field...")
            textarea_element.clear()
            time.sleep(0.5)
            textarea_element.send_keys(ai_answer)
            time.sleep(1)
            
            print("[SOLVER] Answer successfully inputted.")
            return self._submit_and_continue(submit_button_selector, question_text)
            
        except Exception as e:
            print(f"[SOLVER] Error handling text input question: {e}")
            return False

    def _handle_ace_coding_question(self, question_text):
        """Handle ACE editor coding questions."""
        try:
            print("[SOLVER] Handling ACE coding question...")
            
            # Find the ACE editor
            ace_editor = self.driver.find_element(By.CSS_SELECTOR, '.ace_editor')
            
            # Get AI response for coding question
            answer = self.solver.get_text_answer(question_text)
            if not answer:
                print("[SOLVER][ERROR] AI did not provide code answer")
                return False
            
            # Input the code into ACE editor
            ace_textarea = ace_editor.find_element(By.CSS_SELECTOR, '.ace_text-input')
            
            # Clear existing content and input new code
            self.driver.execute_script("arguments[0].value = '';", ace_textarea)
            ace_textarea.send_keys(answer)
            
            print("[SOLVER] Code input into ACE editor")
            
            # Look for submit button
            submit_selectors = [
                "//button[@data-testid='submit']",
                "//button[contains(text(), 'Submit')]",
                "//button[contains(text(), 'Run')]"
            ]
            
            for selector in submit_selectors:
                try:
                    submit_btn = self.driver.find_element(By.XPATH, selector)
                    submit_btn.click()
                    print("[SOLVER] Submit button clicked")
                    time.sleep(2)
                    return True
                except:
                    continue
            
            print("[SOLVER][WARNING] No submit button found for coding question")
            return False
            
        except Exception as e:
            print(f"[SOLVER][ERROR] Error handling ACE coding question: {e}")
            return False

    def _extract_ace_editor_content(self):
        """Extract existing code content from ACE editor."""
        try:
            existing_code = self.driver.execute_script("""
                var aceEditor = ace.edit(document.querySelector('.ace_editor'));
                if (aceEditor) {
                    return aceEditor.getValue();
                }
                return '';
            """)
            
            if existing_code and existing_code.strip():
                return existing_code.strip()
                
            return ""
            
        except Exception as e:
            print(f"[SOLVER] Error extracting ACE editor content: {e}")
            return ""

    def _input_code_to_ace_editor(self, code):
        """Input code into ACE editor."""
        try:
            success = self.driver.execute_script("""
                try {
                    var aceEditor = ace.edit(document.querySelector('.ace_editor'));
                    if (aceEditor) {
                        aceEditor.setValue(arguments[0]);
                        aceEditor.clearSelection();
                        return true;
                    }
                } catch (e) {
                    console.log('ACE API method failed:', e);
                }
                return false;
            """, code)
            
            if success:
                print("[SOLVER] Successfully input code using ACE API")
                return True
            
            return False
            
        except Exception as e:
            print(f"[SOLVER] Error inputting code to ACE editor: {e}")
            return False

    def _handle_text_input_question(self, question_text):
        """Handle questions with textarea input (coding questions, short answers)."""
        try:
            print("[SOLVER] Handling text input question...")
            
            # First check for ACE editor (online code editor)
            try:
                ace_editor = self.driver.find_element(By.CSS_SELECTOR, '.ace_editor')
                if ace_editor.is_displayed():
                    print("[SOLVER] ACE editor detected - handling as coding question")
                    
                    # Extract existing code if any
                    existing_code = self._extract_ace_editor_content()
                    if existing_code:
                        print(f"[SOLVER] Existing code found in editor (length: {len(existing_code)})")
                        question_text += f"\n\nExisting code in editor:\n{existing_code}"
                    
                    # Get AI-generated code
                    print("[SOLVER] Requesting AI-generated code...")
                    code = self.ai_solver.get_text_answer(question_text)
                    
                    if not code:
                        print("[SOLVER][ERROR] AI failed to generate code")
                        return False
                    
                    print(f"[SOLVER] AI generated code (length: {len(code)} chars)")
                    
                    # Input code into ACE editor
                    if self._input_code_to_ace_editor(code):
                        print("[SOLVER] Code successfully input to ACE editor")
                        time.sleep(1)
                        
                        # Find and click submit button
                        submit_button_selector = (By.XPATH, "//button[contains(text(), 'Submit') or contains(text(), 'Run')]")
                        return self._submit_and_continue(submit_button_selector, question_text)
                    else:
                        print("[SOLVER][ERROR] Failed to input code to ACE editor")
                        return False
            except:
                # No ACE editor found, continue to regular textarea
                pass
            
            # Find regular textarea element
            textarea_selectors = [
                (By.CSS_SELECTOR, 'textarea[data-testid="input"]'),
                (By.CSS_SELECTOR, 'textarea[placeholder*="answer"]'),
                (By.CSS_SELECTOR, 'textarea.sc-iRbamj'),
                (By.TAG_NAME, 'textarea')
            ]
            
            textarea = None
            for selector in textarea_selectors:
                try:
                    textarea = WebDriverWait(self.driver, 5).until(
                        EC.presence_of_element_located(selector)
                    )
                    print(f"[SOLVER] Found textarea using selector: {selector}")
                    break
                except:
                    continue
            
            if not textarea:
                print("[SOLVER][ERROR] Could not find textarea input field")
                return False
            
            # Get the AI-generated answer for text input
            print("[SOLVER] Requesting AI-generated answer...")
            answer = self.ai_solver.get_text_answer(question_text)
            
            if not answer:
                print("[SOLVER][ERROR] AI failed to generate an answer")
                return False
            
            print(f"[SOLVER] AI generated answer (first 100 chars): {answer[:100]}...")
            
            # Clear any existing text and input the answer
            textarea.clear()
            textarea.send_keys(answer)
            
            print("[SOLVER] Answer entered into textarea")
            
            # Submit the answer by clicking next/submit button
            return self._click_next_button()
            
        except Exception as e:
            print(f"[SOLVER][ERROR] Error handling text input question: {e}")
            return False
        
        

    

    

    
        
    def _get_enhanced_question_text(self, question_element):
        """Get question text with image context for better AI analysis."""
        try:
            # Get the main question text
            question_text = question_element.get_attribute('textContent').strip()
            
            # Extract any images
            image_urls = self._extract_question_images(question_element)
            
            if image_urls:
                question_text += f"\n\nIMAGE CONTEXT: This question contains {len(image_urls)} image(s). "
                question_text += "Please analyze the images carefully to answer correctly. "
                question_text += f"Image URLs: {', '.join(image_urls)}"
                print(f"[SOLVER] Enhanced question with {len(image_urls)} image(s)")
            
            return question_text
        except Exception as e:
            print(f"[SOLVER][ERROR] Error getting enhanced question text: {e}")
            return question_element.get_attribute('textContent').strip()

    def _click_next_button(self):
        """Improved next button detection with more selectors."""
        try:
            print("[SOLVER] Looking for Next/Submit button...")
            
            # Comprehensive list of button selectors
            button_selectors = [
                # Primary selectors
                (By.CSS_SELECTOR, 'button[data-testid="next-btn"]'),
                (By.CSS_SELECTOR, 'button[data-testid="submit-btn"]'),
                (By.CSS_SELECTOR, 'button[data-testid="next-question"]'),
                
                # Text-based selectors
                (By.XPATH, '//button[contains(text(), "Next")]'),
                (By.XPATH, '//button[contains(text(), "Submit")]'),
                (By.XPATH, '//button[contains(text(), "Continue")]'),
                (By.XPATH, '//button[text()="Next"]'),
                (By.XPATH, '//button[text()="Submit"]'),
                
                # Class-based selectors
                (By.CSS_SELECTOR, 'button.next-btn'),
                (By.CSS_SELECTOR, 'button.submit-btn'),
                (By.CSS_SELECTOR, 'button.btn-next'),
                (By.CSS_SELECTOR, 'button.btn-submit'),
                (By.CSS_SELECTOR, '.next-button'),
                (By.CSS_SELECTOR, '.submit-button'),
                
                # Generic button selectors
                (By.CSS_SELECTOR, 'button[type="submit"]'),
                (By.CSS_SELECTOR, 'input[type="submit"]'),
                (By.CSS_SELECTOR, 'button.btn-primary'),
                (By.CSS_SELECTOR, 'button.primary'),
                
                # Aria labels
                (By.CSS_SELECTOR, 'button[aria-label*="next"]'),
                (By.CSS_SELECTOR, 'button[aria-label*="submit"]'),
                
                # Additional patterns
                (By.XPATH, '//button[contains(@class, "next")]'),
                (By.XPATH, '//button[contains(@class, "submit")]'),
                (By.XPATH, '//button[contains(@onclick, "next")]'),
                
                # Last resort - any visible button
                (By.XPATH, '//button[not(@disabled) and not(@style*="display: none")]'),
            ]
            
            for selector_type, selector_value in button_selectors:
                try:
                    button = WebDriverWait(self.driver, 2).until(
                        EC.element_to_be_clickable((selector_type, selector_value))
                    )
                    
                    if button and button.is_displayed() and button.is_enabled():
                        print(f"[SOLVER] Found clickable button with selector: {selector_value}")
                        
                        # Scroll to button if needed
                        self.driver.execute_script("arguments[0].scrollIntoView(true);", button)
                        time.sleep(0.5)
                        
                        # Try multiple click methods
                        try:
                            button.click()
                            print("[SOLVER] ✓ Button clicked successfully")
                            time.sleep(2)  # Wait for page transition
                            return True
                        except:
                            # Try JavaScript click
                            self.driver.execute_script("arguments[0].click();", button)
                            print("[SOLVER] ✓ Button clicked via JavaScript")
                            time.sleep(2)
                            return True
                            
                except Exception as e:
                    continue
            
            # If no button found, try to find ANY button on the page
            try:
                all_buttons = self.driver.find_elements(By.TAG_NAME, 'button')
                print(f"[SOLVER] Found {len(all_buttons)} total buttons on page")
                
                for i, button in enumerate(all_buttons):
                    if button.is_displayed() and button.is_enabled():
                        button_text = button.get_attribute('textContent').strip()
                        print(f"[SOLVER] Button {i+1}: '{button_text}'")
                        
                        # Check if this looks like a next/submit button
                        if any(keyword in button_text.lower() for keyword in ['next', 'submit', 'continue', 'proceed']):
                            print(f"[SOLVER] Trying button with text: '{button_text}'")
                            button.click()
                            time.sleep(2)
                            return True
            
            except Exception as e:
                print(f"[SOLVER][ERROR] Error trying fallback buttons: {e}")
            
            print("[SOLVER][ERROR] Could not find any clickable Next/Submit button")
            return False
            
        except Exception as e:
            print(f"[SOLVER][ERROR] Error in _click_next_button: {e}")
            return False

    def _submit_and_continue(self, submit_button_selector, question_text):
        """Common submit and navigation logic with enhanced error recovery."""
        try:
            # Handle modals before submitting
            if self.test_type == 'exam':
                self._maintain_test_window_focus()
                self._handle_modal_dialogs()
            elif self.test_type == 'practice':
                self._handle_modal_dialogs_minimal()
            
            # Multiple submit strategies
            submit_success = False
            
            # Strategy 1: Use provided selector
            try:
                submit_button = WebDriverWait(self.driver, 10).until(
                    EC.element_to_be_clickable(submit_button_selector)
                )
                self.driver.execute_script("arguments[0].scrollIntoView(true);", submit_button)
                time.sleep(0.5)
                self.driver.execute_script("arguments[0].click();", submit_button)
                print("[SOLVER] Submit button clicked (Strategy 1)")
                submit_success = True
            except Exception as e1:
                print(f"[SOLVER] Submit Strategy 1 failed: {e1}")
                
                # Strategy 2: Find submit button by multiple selectors
                submit_selectors = [
                    (By.XPATH, "//button[@data-testid='submit']"),
                    (By.XPATH, "//button[contains(text(), 'Submit')]"),
                    (By.XPATH, "//button[contains(@class, 'submit')]"),
                    (By.CSS_SELECTOR, "button[type='submit']")
                ]
                
                for selector in submit_selectors:
                    try:
                        btn = WebDriverWait(self.driver, 5).until(
                            EC.element_to_be_clickable(selector)
                        )
                        self.driver.execute_script("arguments[0].click();", btn)
                        print(f"[SOLVER] Submit button clicked using fallback: {selector}")
                        submit_success = True
                        break
                    except:
                        continue
            
            if not submit_success:
                print("[SOLVER] Warning: Could not click submit button, checking if auto-submitted")
            
            time.sleep(2)
            
            # Handle post-submit modals
            if self.test_type == 'exam':
                self._maintain_test_window_focus()
                self._handle_modal_dialogs()
            elif self.test_type == 'practice':
                self._handle_modal_dialogs_minimal()
            
            # Check if we moved to next question or need to click next
            return self._find_and_click_next_button(question_text)
            
        except Exception as e:
            print(f"[SOLVER] Error in submit and continue: {e}")
            # Don't fail - try to continue anyway
            time.sleep(2)
            return self._find_and_click_next_button(question_text)

    def _find_and_click_next_button(self, previous_question_text):
        """Enhanced logic to detect next question or completion."""
        print("[SOLVER] Checking for next question...")
        
        time.sleep(2)
        
        # First, check if page has changed to a new question automatically
        try:
            # Get current page content
            current_page_text = self.driver.find_element(By.TAG_NAME, 'body').text
            
            # Look for question indicators
            question_containers = self.driver.find_elements(By.XPATH, 
                "//*[contains(@class, 'question') or contains(@data-testid, 'question')]")
            
            if question_containers:
                current_question = question_containers[0].text.strip()
                if current_question and current_question != previous_question_text:
                    print("[SOLVER] ✓ Automatically moved to next question")
                    return True
        except:
            pass
        
        # Look for "Next" button with comprehensive selectors
        next_button_found = False
        next_button_selectors = [
            (By.XPATH, "//button[contains(text(), 'Next')]"),
            (By.XPATH, "//button[contains(text(), 'Continue')]"),
            (By.XPATH, "//button[@data-testid='next']"),
            (By.XPATH, "//button[contains(@class, 'next')]"),
            (By.XPATH, "//a[contains(text(), 'Next')]"),
        ]
        
        for selector in next_button_selectors:
            try:
                next_button = WebDriverWait(self.driver, 3).until(
                    EC.element_to_be_clickable(selector)
                )
                self.driver.execute_script("arguments[0].scrollIntoView(true);", next_button)
                time.sleep(0.5)
                self.driver.execute_script("arguments[0].click();", next_button)
                print(f"[SOLVER] ✓ Next button clicked: {selector}")
                time.sleep(2)
                return True
            except:
                continue
        
        # If no next button found, check for completion indicators
        completion_keywords = ['completed', 'finished', 'thank you', 'results', 
                              'score', 'congratulations', 'well done', 'submit test']
        
        page_text_lower = self.driver.page_source.lower()
        for keyword in completion_keywords:
            if keyword in page_text_lower:
                print(f"[SOLVER] Test completion detected: '{keyword}'")
                return False
        
        # Check if there are still question elements on the page
        try:
            options = self.driver.find_elements(By.XPATH, 
                "//div[contains(@class, 'RadioGroup')]//span[@data-testid='text']")
            if options and len(options) >= 2:
                print("[SOLVER] Found new question options - continuing")
                return True
        except:
            pass
        
        print("[SOLVER] Cannot determine state - assuming more questions exist")
        return True  # Changed from False to True to continue trying

    def _action_chains_click_element(self, element):
        """Helper method to click an element using ActionChains."""
        from selenium.webdriver.common.action_chains import ActionChains
        actions = ActionChains(self.driver)
        actions.move_to_element(element).click().perform()

    def _handle_modal_dialogs_minimal(self):
        """Minimal modal dialog handling for practice tests - no aggressive focus management."""
        try:
            overlays = self.driver.find_elements(By.XPATH, "//div[contains(@class, 'overlay') or contains(@class, 'Modal')]")
            for overlay in overlays:
                if overlay.is_displayed():
                    from selenium.webdriver.common.keys import Keys
                    self.driver.find_element(By.TAG_NAME, 'body').send_keys(Keys.ESCAPE)
                    time.sleep(0.5)
                    return
        except Exception as e:
            pass

    def _maintain_test_window_focus(self):
        """Aggressively maintain focus on the test window to prevent proctoring modal."""
        try:
            self.driver.switch_to.window(self.driver.current_window_handle)
            
            self.driver.execute_script("""
                window.focus();
                document.body.focus();
                document.body.click();
                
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
                
                window.addEventListener('blur', function(e) {
                    setTimeout(function() {
                        window.focus();
                    }, 10);
                });
            """)
            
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
            
            time.sleep(0.5)
            modal_dismissed = False
            
            try:
                warning_modal = self.driver.find_element(By.XPATH, "//div[contains(@class, 'ReactModal__Overlay') and contains(@class, 'continuous-moderation-modal-overlay-styles')]")
                if warning_modal.is_displayed():
                    print("[SOLVER] Warning modal detected! Attempting to close it...")
                    
                    ok_button = warning_modal.find_element(By.XPATH, ".//button[.//span[contains(text(), 'OK')]]")
                    if ok_button.is_displayed():
                        self.driver.execute_script("arguments[0].scrollIntoView(true);", ok_button)
                        time.sleep(0.5)
                        self.driver.execute_script("arguments[0].click();", ok_button)
                        print("[SOLVER] Warning modal closed by clicking OK button.")
                        time.sleep(2)
                        modal_dismissed = True
                        return
            except:
                pass
            
            try:
                overlays = self.driver.find_elements(By.CLASS_NAME, "ReactModal__Overlay")
                for overlay in overlays:
                    if overlay.is_displayed():
                        print("[SOLVER] ReactModal overlay found.")
                        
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
            
            try:
                moderation_modals = self.driver.find_elements(By.CLASS_NAME, "continuous-moderation-modal-overlay-styles")
                for modal in moderation_modals:
                    if modal.is_displayed():
                        print("[SOLVER] Continuous moderation modal found.")
                        from selenium.webdriver.common.keys import Keys
                        self.driver.find_element(By.TAG_NAME, 'body').send_keys(Keys.ESCAPE)
                        print("[SOLVER] Tried Escape key on moderation modal.")
                        time.sleep(2)
                        modal_dismissed = True
                        return
            except:
                pass
            
            if not modal_dismissed:
                print("[SOLVER] No modals found to dismiss.")
                
        except Exception as e:
            print(f"[SOLVER][DEBUG] Error handling modal dialogs: {e}")

    def start_auto_detection(self):
        """
        Continuous auto-detection mode that monitors browser for tests.
        Runs indefinitely until browser closes or user interrupts (Ctrl+C).
        """
        print("\n" + "="*80)
        print("CONTINUOUS MODE: Waiting for tests...")
        print("="*80)
        print("Open your test (practice or exam) in a new tab whenever ready.")
        print("The script will automatically detect and solve tests.")
        print("Press Ctrl+C or close browser to stop.")
        print("="*80 + "\n")
        
        processed_urls = set()  # Track completed exams to prevent re-processing
        
        while True:
            try:
                original_handle = self.driver.current_window_handle
                all_handles = self.driver.window_handles
                test_tab_found = False  # Initialize the variable
                current_test_url = None  # Store the URL of current test
                
                # Check each tab for test indicators
                for handle in all_handles:
                    try:
                        self.driver.switch_to.window(handle)
                        current_url = self.driver.current_url
                        
                        # Detect test type from URL
                        if any(pattern in current_url.lower() for pattern in [
                            'practice', 'coding-practice', 'test', 'quiz', 'assessment', 
                            'nxtwave.tech', 'exam', 'assignment'
                        ]):
                            # Check if we already processed this exam
                            if current_url in processed_urls:
                                # Only log this occasionally to reduce spam
                                if hasattr(self, '_last_processed_log') and time.time() - self._last_processed_log < 60:
                                    pass  # Skip logging
                                else:
                                    print(f"[INFO] Already processed this exam: {current_url[:80]}...")
                                    self._last_processed_log = time.time()
                                continue
                            
                            # Before starting automation, check if exam is already complete
                            try:
                                completion_indicators = self.driver.find_elements(By.XPATH, 
                                    "//*[contains(text(), 'completed') or contains(text(), 'finished') or " +
                                    "contains(text(), 'thank you') or contains(text(), 'results') or " +
                                    "contains(text(), 'score') or contains(text(), 'congratulations') or " +
                                    "contains(text(), 'well done')]")
                                
                                if completion_indicators:
                                    print(f"[INFO] Exam appears to be completed. Marking as processed.")
                                    processed_urls.add(current_url)
                                    continue  # Skip to next tab check
                            except:
                                pass
                            
                            # Check if there are actual questions available
                            try:
                                # Look for question indicators
                                question_indicators = self.driver.find_elements(By.XPATH, 
                                    "//*[contains(@class, 'RadioGroup') or contains(@data-testid, 'option') or " +
                                    "contains(@class, 'question') or contains(text(), 'Instruction:') or " +
                                    "contains(@data-testid, 'question') or .//input[@type='radio']]")
                                
                                if not question_indicators:
                                    print(f"[INFO] No questions found on this page. Checking again in 5 seconds...")
                                    time.sleep(5)
                                    # Recheck after delay
                                    question_indicators = self.driver.find_elements(By.XPATH, 
                                        "//*[contains(@class, 'RadioGroup') or contains(@data-testid, 'option')]")
                                    
                                    if not question_indicators:
                                        print(f"[INFO] Still no questions. Marking as processed.")
                                        processed_urls.add(current_url)
                                        continue
                            except:
                                pass
                            
                            # Determine test type more accurately
                            if any(practice_pattern in current_url.lower() for practice_pattern in [
                                'practice', 'coding-practice'
                            ]):
                                print(f"\n[SUCCESS] Found PRACTICE test tab with URL: {current_url}")
                                self.test_type = "practice"
                            else:
                                print(f"\n[SUCCESS] Found EXAM/ASSIGNMENT test tab with URL: {current_url}")
                                self.test_type = "exam"
                            
                            test_tab_found = True
                            current_test_url = current_url
                            break
                    
                    except Exception as e:
                        # Continue checking other tabs
                        continue
                
                # If test detected, start solving
                if test_tab_found:
                    print(f"\n[INFO] Starting {self.test_type.upper()} test automation...")
                    if self.test_type == 'practice':
                        print("[INFO] Practice test mode: Using minimal intervention...")
                    
                    question_count = 1
                    automation_success = False
                    max_consecutive_failures = 3
                    consecutive_failures = 0
                    questions_solved = 0
                    
                    # Solve questions until test is complete
                    while True:
                        try:
                            # Verify browser is still responsive
                            try:
                                _ = self.driver.title
                            except:
                                print("[ERROR] Browser became unresponsive - stopping automation")
                                break
                            
                            # Verify we're still on the same test URL
                            try:
                                if self.driver.current_url != current_test_url:
                                    # Check if we're on a results/completion page
                                    if any(keyword in self.driver.current_url.lower() for keyword in 
                                           ['results', 'score', 'complete', 'summary']):
                                        print(f"[INFO] Navigated to results page - test complete")
                                        break
                            except:
                                pass
                            
                            print(f"\n[INFO] Attempting question {question_count}...")
                            success = self.solve_question_and_continue()
                            
                            if success:
                                print(f"\n--- ✓ Question {question_count} Solved ---")
                                question_count += 1
                                questions_solved += 1
                                consecutive_failures = 0  # Reset on success
                                automation_success = True
                                time.sleep(2)  # Brief pause between questions
                            else:
                                consecutive_failures += 1
                                print(f"[WARNING] Failed to solve question (failure {consecutive_failures}/{max_consecutive_failures})")
                                
                                if consecutive_failures >= max_consecutive_failures:
                                    print(f"\n[INFO] {max_consecutive_failures} consecutive failures detected")
                                    
                                    # Double-check if test is really complete
                                    try:
                                        page_text = self.driver.page_source.lower()
                                        completion_keywords = ['completed', 'finished', 'thank you', 
                                                              'results', 'score', 'congratulations', 
                                                              'well done', 'submit test']
                                        
                                        is_complete = any(keyword in page_text for keyword in completion_keywords)
                                        
                                        if is_complete:
                                            print("[INFO] Test completion confirmed - ending automation")
                                        else:
                                            print("[INFO] Test state unclear - ending automation to be safe")
                                        
                                        print(f"[INFO] Total questions solved: {questions_solved}")
                                    except:
                                        print(f"[INFO] Total questions solved: {questions_solved}")
                                    
                                    break
                                
                                # Wait and retry
                                print("[INFO] Waiting 5 seconds before retry...")
                                time.sleep(5)
                        
                        except Exception as e:
                            print(f"[ERROR] Exception during question solving: {e}")
                            consecutive_failures += 1
                            
                            if consecutive_failures >= max_consecutive_failures:
                                print(f"[INFO] Too many errors - stopping automation")
                                print(f"[INFO] Total questions solved: {questions_solved}")
                                break
                            
                            time.sleep(5)
                    
                    # Mark URL as processed only if we solved at least one question
                    if questions_solved > 0:
                        processed_urls.add(current_test_url)
                        print(f"\n[SUCCESS] {self.test_type.capitalize()} automation complete!")
                        print(f"[INFO] Marked exam as completed: {current_test_url[:80]}...")
                        print(f"[INFO] Total questions successfully solved: {questions_solved}")
                    else:
                        print(f"\n[WARNING] No questions were solved successfully")
                        print(f"[INFO] Not marking URL as processed - will retry if opened again")
                    
                    print("[INFO] Waiting 30 seconds before checking for new tests...")
                    time.sleep(30)  # Prevent immediate re-detection of same exam
                    print("[INFO] Returning to continuous monitoring for next test...")
                    
                    # Reset test type for next detection
                    self.test_type = None
                
                # Switch back to original tab if no test found
                if not test_tab_found:
                    try:
                        self.driver.switch_to.window(original_handle)
                    except:
                        if self.driver.window_handles:
                            self.driver.switch_to.window(self.driver.window_handles[0])
                
                # Wait before checking again (shorter wait if no test found)
                if not test_tab_found:
                    time.sleep(5)
                
                # Check if browser is still open
                try:
                    self.driver.title
                except:
                    print("\n[INFO] Browser closed. Ending continuous automation.")
                    break
                    
            except KeyboardInterrupt:
                print("\n[INFO] Script interrupted by user (Ctrl+C). Exiting...")
                break
            except Exception as e:
                print(f"\n[WARNING] Error in continuous monitoring: {e}")
                print("[INFO] Continuing to monitor for tests...")
                time.sleep(10)  # Longer wait on error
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