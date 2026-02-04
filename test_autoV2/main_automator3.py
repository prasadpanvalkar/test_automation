"""
Improved Test Automator - Part 1/5
Fixed all major logic issues, performance problems, and code quality issues
"""

import tkinter as tk
from tkinter import simpledialog
import undetected_chromedriver as uc
from selenium.webdriver.common.by import By
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC
from selenium.webdriver.common.desired_capabilities import DesiredCapabilities
from selenium.webdriver.common.action_chains import ActionChains
from selenium.webdriver.common.keys import Keys
from selenium.common.exceptions import TimeoutException, WebDriverException
from dotenv import load_dotenv
import json
import os
import time
import logging
from typing import Optional, List, Tuple, Union, Any

# Import the Gemini-powered solver
import gemini_solver as ai_solver
import re

# Configuration constants
CONFIG_FILE = 'config.json'
USER_DATA_DIR = 'selenium_profile'
DEFAULT_WAIT_TIME = 10
SHORT_WAIT_TIME = 5
LONG_WAIT_TIME = 20

# Set up logging for better debugging
logging.basicConfig(level=logging.INFO, format='[%(levelname)s] %(message)s')
logger = logging.getLogger(__name__)

class TestAutomator:
    """
    Enhanced test automation class with improved error handling,
    performance optimizations, and cleaner code structure.
    """
    
    def __init__(self):
        logger.info("Initializing Test Automator")
        self.config = self._load_config()
        self.test_type: Optional[str] = None
        self.processed_urls = set()  # Track completed tests
        self._last_processed_log = 0  # Rate limiting for logs
        
        # Initialize AI solver with proper error handling
        try:
            self.ai_solver = ai_solver.AIAnswerSolver()
            logger.info("AI solver initialized successfully")
        except Exception as e:
            logger.error(f"Failed to initialize AI solver: {e}")
            raise SystemExit("Cannot continue without AI solver")

        self.driver = self._setup_driver()

    def _load_config(self) -> dict:
        """Load configuration from JSON file with validation."""
        try:
            with open(CONFIG_FILE, 'r') as f:
                config = json.load(f)
            
            # Validate required config keys
            required_keys = ['login_url', 'mobile_number']
            missing_keys = [key for key in required_keys if key not in config]
            if missing_keys:
                raise ValueError(f"Missing required config keys: {missing_keys}")
            
            logger.info("Configuration loaded successfully")
            return config
            
        except FileNotFoundError:
            logger.error(f"Configuration file '{CONFIG_FILE}' not found")
            raise SystemExit(f"Please create {CONFIG_FILE} with required settings")
        except json.JSONDecodeError as e:
            logger.error(f"Invalid JSON in config file: {e}")
            raise SystemExit("Please fix the JSON syntax in config file")

    def _setup_driver(self) -> uc.Chrome:
        """Set up Chrome WebDriver with optimized options."""
        logger.info("Setting up Chrome WebDriver")
        
        # Chrome capabilities for faster loading
        caps = DesiredCapabilities.CHROME.copy()
        caps["pageLoadStrategy"] = "eager"  # Don't wait for all resources

        options = uc.ChromeOptions()
        profile_path = os.path.join(os.getcwd(), USER_DATA_DIR)
        
        # Essential Chrome options for stability and performance
        chrome_options = [
            f'--user-data-dir={profile_path}',
            '--disable-web-security',
            '--disable-features=VizDisplayCompositor',
            '--no-sandbox',
            '--disable-dev-shm-usage',
            '--disable-blink-features=AutomationControlled',
            '--start-maximized',
            '--disable-logging',  # Reduce console spam
            '--disable-gpu-logging',
            '--silent'
        ]
        
        for option in chrome_options:
            options.add_argument(option)
        
        logger.info(f"Session data stored in: {profile_path}")
        
        try:
            start_time = time.time()
            driver = uc.Chrome(options=options, desired_capabilities=caps, use_subprocess=False)
            
            # Hide automation indicators
            driver.execute_script("Object.defineProperty(navigator, 'webdriver', {get: () => undefined})")
            
            initialization_time = time.time() - start_time
            logger.info(f"WebDriver initialized in {initialization_time:.2f} seconds")
            return driver
            
        except Exception as e:
            logger.error(f"Failed to initialize Chrome: {e}")
            logger.info("This is often caused by antivirus/firewall interference")
            raise SystemExit("Cannot continue without browser")

    def _wait_for_element(self, locator: Tuple[str, str], timeout: int = DEFAULT_WAIT_TIME, 
                         condition=EC.presence_of_element_located) -> Optional:
        """Generic method to wait for elements with proper error handling."""
        try:
            return WebDriverWait(self.driver, timeout).until(condition(locator))
        except TimeoutException:
            logger.debug(f"Element not found: {locator}")
            return None
        except Exception as e:
            logger.error(f"Error waiting for element {locator}: {e}")
            return None

    def _safe_click(self, element, method_name: str = "click") -> bool:
        """Safely click an element with multiple fallback strategies."""
        if not element:
            return False
            
        strategies = [
            ("direct_click", lambda: element.click()),
            ("js_click", lambda: self.driver.execute_script("arguments[0].click();", element)),
            ("action_click", lambda: ActionChains(self.driver).move_to_element(element).click().perform())
        ]
        
        for strategy_name, click_method in strategies:
            try:
                # Scroll element into view first
                self.driver.execute_script("arguments[0].scrollIntoView({block: 'center'});", element)
                time.sleep(0.3)
                
                click_method()
                logger.debug(f"Successfully clicked using {strategy_name}")
                return True
                
            except Exception as e:
                logger.debug(f"{strategy_name} failed: {e}")
                continue
        
        logger.warning(f"All click methods failed for element")
        return False
    
    def _is_logged_in(self) -> bool:
        """Check if user is already logged in by looking for program link."""
        logger.info("Checking for existing login session")
        
        program_link_selector = (By.XPATH, "//a[.//div[text()='Post-paid Model']]")
        element = self._wait_for_element(program_link_selector, timeout=SHORT_WAIT_TIME)
        
        if element:
            logger.info("User already logged in")
            return True
        else:
            logger.info("User not logged in")
            return False

    def _get_otp_from_user(self) -> Optional[str]:
        """Get OTP from user via GUI dialog with validation."""
        logger.info("Requesting OTP from user")
        
        try:
            root = tk.Tk()
            root.withdraw()  # Hide main window
            root.attributes('-topmost', True)  # Keep dialog on top
            
            otp = simpledialog.askstring(
                "OTP Input", 
                "Please enter the 6-digit OTP you received:",
                parent=root
            )
            root.destroy()
            
            if not otp:
                logger.warning("No OTP provided by user")
                return None
                
            otp = otp.strip()
            
            # Validate OTP format
            if not otp.isdigit() or len(otp) != 6:
                logger.error(f"Invalid OTP format: {otp}")
                return None
            
            logger.info("Valid OTP received from user")
            return otp
            
        except Exception as e:
            logger.error(f"Error getting OTP from user: {e}")
            return None

    def _navigate_to_program(self) -> bool:
        """Navigate to the program page after login."""
        logger.info("Navigating to program page")
        
        try:
            current_window = self.driver.current_window_handle
            program_link_selector = (By.XPATH, "//a[.//div[text()='Post-paid Model']]")
            
            program_link = self._wait_for_element(
                program_link_selector, 
                timeout=DEFAULT_WAIT_TIME,
                condition=EC.element_to_be_clickable
            )
            
            if not program_link:
                logger.error("Program link not found")
                return False
            
            if not self._safe_click(program_link):
                logger.error("Failed to click program link")
                return False
            
            # Wait for new tab to open
            try:
                WebDriverWait(self.driver, DEFAULT_WAIT_TIME).until(
                    EC.number_of_windows_to_be(2)
                )
                
                # Switch to new tab
                for window_handle in self.driver.window_handles:
                    if window_handle != current_window:
                        self.driver.switch_to.window(window_handle)
                        logger.info("Successfully navigated to learning page")
                        return True
                        
            except TimeoutException:
                logger.error("New tab did not open within timeout")
                return False
                
        except Exception as e:
            logger.error(f"Error navigating to program: {e}")
            return False

    def _enter_mobile_number(self) -> bool:
        """Enter mobile number in login form."""
        try:
            mobile_input = self._wait_for_element(
                (By.NAME, 'phone'),
                condition=EC.element_to_be_clickable
            )
            
            if not mobile_input:
                logger.error("Mobile input field not found")
                return False
            
            mobile_input.clear()
            mobile_input.send_keys(self.config['mobile_number'])
            logger.info("Mobile number entered successfully")
            return True
            
        except Exception as e:
            logger.error(f"Error entering mobile number: {e}")
            return False

    def _click_get_otp_button(self) -> bool:
        """Click the Get OTP button."""
        try:
            get_otp_button = self._wait_for_element(
                (By.ID, 'getOTPButton'),
                condition=EC.element_to_be_clickable
            )
            
            if not get_otp_button:
                logger.error("Get OTP button not found")
                return False
            
            if self._safe_click(get_otp_button):
                logger.info("Get OTP button clicked successfully")
                return True
            else:
                logger.error("Failed to click Get OTP button")
                return False
                
        except Exception as e:
            logger.error(f"Error clicking Get OTP button: {e}")
            return False

    def _enter_otp(self, otp_code: str) -> bool:
        """Enter OTP in the input fields."""
        try:
            otp_inputs = self._wait_for_element(
                (By.XPATH, "//input[contains(@class, 'otp-input-container')]"),
                condition=EC.visibility_of_all_elements_located
            )
            
            if not otp_inputs:
                logger.error("OTP input fields not found")
                return False
            
            # Enter each digit in separate input fields
            for i, digit in enumerate(otp_code):
                if i < len(otp_inputs):
                    try:
                        otp_inputs[i].clear()
                        otp_inputs[i].send_keys(digit)
                        time.sleep(0.1)  # Small delay between inputs
                    except Exception as e:
                        logger.error(f"Error entering digit {i+1}: {e}")
                        return False
            
            logger.info("OTP entered successfully")
            return True
            
        except Exception as e:
            logger.error(f"Error entering OTP: {e}")
            return False

    def _click_verify_button(self) -> bool:
        """Click the verify/login button."""
        try:
            verify_button = self._wait_for_element(
                (By.ID, 'verifyButton'),
                condition=EC.element_to_be_clickable
            )
            
            if not verify_button:
                logger.error("Verify button not found")
                return False
            
            if self._safe_click(verify_button):
                logger.info("Verify button clicked successfully")
                return True
            else:
                logger.error("Failed to click verify button")
                return False
                
        except Exception as e:
            logger.error(f"Error clicking verify button: {e}")
            return False

    def login(self) -> bool:
        """
        Handle the complete login process with improved error handling.
        Fixed recursive loop issue from original code.
        """
        logger.info(f"Opening login page: {self.config['login_url']}")
        
        try:
            self.driver.get(self.config['login_url'])
            time.sleep(2)  # Allow page to load
        except Exception as e:
            logger.error(f"Failed to load login page: {e}")
            return False

        # Check if already logged in
        if self._is_logged_in():
            logger.info("Already logged in, navigating to program")
            return self._navigate_to_program()

        # Perform login sequence
        try:
            # Step 1: Enter mobile number
            if not self._enter_mobile_number():
                return False
            
            # Step 2: Click Get OTP
            if not self._click_get_otp_button():
                return False
            
            # Step 3: Get OTP from user
            otp_code = self._get_otp_from_user()
            if not otp_code:
                logger.error("Invalid or no OTP provided")
                return False
            
            # Step 4: Enter OTP
            if not self._enter_otp(otp_code):
                return False
            
            # Step 5: Click verify
            if not self._click_verify_button():
                return False
            
            # Step 6: Wait for login to complete and check success
            logger.info("Waiting for login to complete...")
            time.sleep(5)  # Allow login processing
            
            # Check if login was successful
            if self._is_logged_in():
                logger.info("Login successful!")
                return self._navigate_to_program()
            else:
                logger.error("Login verification failed")
                return False
                
        except Exception as e:
            logger.error(f"Error during login process: {e}")
            return False
        
    def _is_definitely_invalid_text(self, text: str) -> bool:
        """More relaxed validation - only filter out obviously invalid content."""
        if not text or len(text.strip()) < 5:
            return True
        
        text_lower = text.lower().strip()
        
        # Only filter out definitely invalid patterns
        definitely_invalid = [
            '!function(', 'gtm.start', 'event:"gtm.js"', 'document.createElement',
            'window.', 'var ', 'function(', 'console.', 'javascript:',
            '<iframe', 'googletagmanager', 'src="https://www.google',
            'gtm-', 'height="0"', 'width="0"', 'display:none',
            'cookie', 'analytics', 'tracking'
        ]
        
        # Check for definitely invalid patterns
        for pattern in definitely_invalid:
            if pattern.lower() in text_lower:
                return True
        
        # Check for excessive HTML/XML (more than 3 tags)
        if text.count('<') > 3 and text.count('>') > 3:
            return True
        
        # Check if it's mostly symbols/code (more than 40% symbols)
        symbol_count = sum(1 for c in text if c in '{}[]();=+*/&|!@#$%^')
        if symbol_count > len(text) * 0.4:
            return True
        
        # Navigation/UI text patterns
        ui_patterns = ['menu', 'login', 'logout', 'home', 'profile', 'settings', 'help']
        if any(pattern in text_lower for pattern in ui_patterns) and len(text) < 30:
            return True
        
        # If it passes all these checks, it's probably valid
        return False

    def _find_question_text(self) -> Tuple[Optional[str], Any]:
        """Improved question text detection specifically for CCBP platform."""
        logger.debug("=== Searching for question text ===")
        
        # PRIORITY 1: CCBP-specific question container (from your HTML)
        ccbp_selectors = [
            "div#generic-question-wrapper-id",  # Your actual question container
            "div[id*='question-wrapper']",
            "[data-testid='html']",  # The span inside question container
        ]
        
        for selector in ccbp_selectors:
            try:
                elements = self.driver.find_elements(By.CSS_SELECTOR, selector)
                logger.debug(f"CCBP selector '{selector}' found {len(elements)} elements")
                
                for element in elements:
                    # ADD THIS: Validate element before processing
                    if not self._is_valid_question_element(element):
                        logger.debug(f"Skipping invalid element: {element.tag_name}")
                        continue
                
                    # Get text content and clean it
                    text = element.get_attribute('textContent')
                    if not text:
                        continue
                        
                    # Clean the text
                    text = self._extract_clean_text(element)
                    
                    # Validate it's a real question
                    if text and len(text) > 20 and len(text) < 2000:
                        # Check it's not navigation/UI elements
                        skip_phrases = ['submit', 'next', 'previous', 'end practice', 
                                      'google tag manager', 'iframe', 'gtm-']
                        if not any(skip.lower() in text.lower() for skip in skip_phrases):
                            logger.info(f"✓ Found question using '{selector}': {text[:100]}...")
                            return text, element
            except Exception as e:
                logger.debug(f"Error with selector {selector}: {e}")
                continue
        
        # PRIORITY 2: Look for question patterns (What, Which, How, Choose, etc.)
        question_patterns = [
            "//span[@data-testid='html']",  # Direct span with question
            "//div[contains(@id, 'question')]//span",
            "//*[contains(text(), 'Choose the correct')]",
            "//*[contains(text(), '?') and not(contains(@class, 'MJX'))]",
            "//*[starts-with(normalize-space(), 'What ') or starts-with(normalize-space(), 'Which ')]",
            "//*[starts-with(normalize-space(), 'Choose ') or starts-with(normalize-space(), 'Select ')]",
        ]
        
        for pattern in question_patterns:
            try:
                elements = self.driver.find_elements(By.XPATH, pattern)
                logger.debug(f"Pattern '{pattern}' found {len(elements)} elements")
                
                for elem in elements:
                    # ADD THIS: Validate element before processing
                    if not self._is_valid_question_element(elem):
                        logger.debug(f"Skipping invalid element: {elem.tag_name}")
                        continue
                
                    text = self._extract_clean_text(elem)
                    
                    # Must be meaningful length and not UI element
                    if text and 20 < len(text) < 2000:
                        skip_phrases = ['submit', 'button', 'google', 'iframe', 'gtm']
                        if not any(skip.lower() in text.lower() for skip in skip_phrases):
                            logger.info(f"✓ Found question via pattern: {text[:100]}...")
                            return text, elem
            except Exception as e:
                logger.debug(f"Error with pattern {pattern}: {e}")
                continue
        
        # PRIORITY 3: Fallback - look for any text content with question indicators
        try:
            all_text_elements = self.driver.find_elements(By.XPATH, 
                "//*[contains(text(), '?') or contains(text(), 'blank') or contains(text(), 'correct')]")
            
            for elem in all_text_elements:
                # ADD THIS: Validate element before processing
                if not self._is_valid_question_element(elem):
                    continue
                
                text = self._extract_clean_text(elem)
                if text and 20 < len(text) < 2000:
                    # Must contain question indicators
                    indicators = ['?', 'choose', 'select', 'blank', 'correct', 'which', 'what']
                    if any(ind in text.lower() for ind in indicators):
                        skip = ['submit', 'button', 'google', 'iframe', 'gtm', 'tag manager']
                        if not any(s in text.lower() for s in skip):
                            logger.info(f"✓ Found question via fallback: {text[:100]}...")
                            return text, elem
        except Exception as e:
            logger.debug(f"Fallback search error: {e}")
        
        logger.warning("❌ No valid question text found")
        return None, None

    def _extract_clean_text(self, element) -> str:
        """Extract text from element while avoiding noise elements."""
        try:
            # Get all text content
            full_text = element.get_attribute('textContent')
            
            if not full_text:
                return ""
            
            # Remove known noise patterns
            
            # Remove MathJax accessibility text
            full_text = re.sub(r'\.MJX_Assistive_MathML\s*\{[^}]+\}', '', full_text)
            
            # Remove inline CSS/styles
            full_text = re.sub(r'\{[^}]+\}', '', full_text)
            full_text = re.sub(r'style="[^"]*"', '', full_text)
            
            # Remove HTML tags if any leaked through
            full_text = re.sub(r'<iframe[^>]*>.*?</iframe>', '', full_text, flags=re.DOTALL)
            full_text = re.sub(r'<script[^>]*>.*?</script>', '', full_text, flags=re.DOTALL)
            full_text = re.sub(r'<style[^>]*>.*?</style>', '', full_text, flags=re.DOTALL)
            
            # Remove URLs
            full_text = re.sub(r'https?://[^\s]+', '', full_text)
            
            # Remove Google Tag Manager references
            full_text = re.sub(r'GTM-[A-Z0-9]+', '', full_text)
            
            # Clean up excessive whitespace
            full_text = ' '.join(full_text.split())
            
            # Remove leading/trailing whitespace
            return full_text.strip()
            
        except Exception as e:
            logger.debug(f"Text extraction error: {e}")
            return ""
        
    def _is_valid_question_element(self, element) -> bool:
        """Check if element is a valid question container (not iframe, script, etc.)."""
        try:
            tag_name = element.tag_name.lower()
            
            # Exclude these tags entirely
            excluded_tags = ['iframe', 'script', 'style', 'noscript', 'svg', 'path']
            if tag_name in excluded_tags:
                return False
            
            # Check for noise in class/id attributes
            element_class = element.get_attribute('class') or ""
            element_id = element.get_attribute('id') or ""
            
            noise_keywords = ['gtm', 'google', 'analytics', 'tracking', 'mathjax']
            combined = (element_class + element_id).lower()
            
            if any(noise in combined for noise in noise_keywords):
                return False
            
            return True
            
        except:
            return False
        
    def _debug_page_content(self):
        """Debug helper to see what's actually on the page."""
        logger.info("=== DEBUG: Page Analysis ===")
        
        try:
            # Log URL and title
            logger.info(f"URL: {self.driver.current_url}")
            logger.info(f"Title: {self.driver.title}")
            
            # Find all RadioGroup elements (options container)
            radio_groups = self.driver.find_elements(By.XPATH, "//*[contains(@class, 'RadioGroup')]")
            logger.info(f"RadioGroup elements: {len(radio_groups)}")
            
            # Find all data-testid='text' spans
            text_spans = self.driver.find_elements(By.CSS_SELECTOR, '[data-testid="text"]')
            logger.info(f"data-testid='text' spans: {len(text_spans)}")
            for i, span in enumerate(text_spans[:10]):  # First 10
                try:
                    text = span.get_attribute('textContent').strip()
                    logger.info(f"  Span {i}: '{text[:100]}'")
                except:
                    pass
            
            # Find potential question containers
            question_containers = self.driver.find_elements(By.XPATH, 
                "//*[contains(@class, 'question') or contains(@data-testid, 'question')]")
            logger.info(f"Question containers: {len(question_containers)}")
            
            # Log page structure
            logger.info("Main content elements:")
            main_elements = self.driver.find_elements(By.XPATH, "//main//*[@class]")
            for elem in main_elements[:15]:
                try:
                    tag = elem.tag_name
                    classes = elem.get_attribute('class')[:80]
                    text = elem.get_attribute('textContent')[:50].strip()
                    if text:
                        logger.info(f"  <{tag} class='{classes}'> {text}")
                except:
                    pass
                    
        except Exception as e:
            logger.error(f"Debug error: {e}")


    def _determine_question_type(self) -> str:
        """
        Improved question type detection with better logic.
        Returns: 'multiple_choice', 'text_input', or 'ace_coding'
        """
        logger.debug("Determining question type")
        
        # Priority 1: Multiple choice detection (most common)
        mc_selectors = [
            (By.XPATH, "//div[contains(@class, 'RadioGroup___StyledBaseRadioButtonWrapper')]//span[@data-testid='text']"),
            (By.CSS_SELECTOR, 'input[type="radio"]'),
            (By.CSS_SELECTOR, '[data-testid*="option"]'),
            (By.CSS_SELECTOR, '.RadioGroup'),
            (By.CSS_SELECTOR, 'label[for*="option"]')
        ]
        
        for selector_type, selector_value in mc_selectors:
            try:
                elements = self.driver.find_elements(selector_type, selector_value)
                if len(elements) >= 2:  # At least 2 options
                    logger.debug(f"Found {len(elements)} MC options using {selector_value}")
                    return "multiple_choice"
            except Exception:
                continue
        
        # Priority 2: Text input fields (excluding ACE editors)
        text_input_selectors = [
            (By.XPATH, "//textarea[@data-testid='input']"),
            (By.XPATH, "//input[@data-testid='input']"),
            (By.CSS_SELECTOR, 'textarea:not(.ace_text-input)'),
            (By.CSS_SELECTOR, 'input[type="text"]:not([readonly])')
        ]
        
        for selector_type, selector_value in text_input_selectors:
            try:
                elements = self.driver.find_elements(selector_type, selector_value)
                if elements:
                    logger.debug(f"Found text input using {selector_value}")
                    return "text_input"
            except Exception:
                continue
        
        # Priority 3: ACE editor detection
        try:
            ace_editor = self.driver.find_element(By.CSS_SELECTOR, '.ace_editor')
            if ace_editor.is_displayed():
                # Check if editor is readonly (display only) or editable
                try:
                    ace_textarea = ace_editor.find_element(By.CSS_SELECTOR, '.ace_text-input')
                    is_readonly = ace_textarea.get_attribute('readonly')
                    
                    if is_readonly in ['true', '']:
                        logger.debug("ACE editor is readonly - likely MC question with code display")
                        # Fall back to aggressive MC detection
                        return self._detect_hidden_multiple_choice()
                    else:
                        logger.debug("ACE editor is editable - coding question")
                        return "ace_coding"
                        
                except Exception:
                    logger.debug("ACE editor editability unknown - assuming coding")
                    return "ace_coding"
        except Exception:
            pass
        
        # Final fallback: Look for potential options
        return self._detect_hidden_multiple_choice()

    def _detect_hidden_multiple_choice(self) -> str:
        """Fallback method to detect multiple choice when standard selectors fail."""
        try:
            potential_selectors = [
                "//span[string-length(text()) > 0 and string-length(text()) < 100]",
                "//div[contains(@class, 'option') or contains(@class, 'choice')]",
                "//label[string-length(text()) > 0 and string-length(text()) < 100]"
            ]
            
            for selector in potential_selectors:
                try:
                    elements = self.driver.find_elements(By.XPATH, selector)
                    
                    # Filter potential options
                    valid_options = []
                    for elem in elements:
                        text = elem.get_attribute('textContent').strip()
                        
                        # Skip obvious non-options
                        skip_patterns = ['login', 'menu', 'header', 'footer', 'navigation', 
                                       'class', 'def', 'import', 'editor', 'http']
                        
                        if (text and 
                            len(text) < 100 and 
                            len(text) > 3 and
                            not any(skip.lower() in text.lower() for skip in skip_patterns)):
                            valid_options.append(text)
                
                    if len(valid_options) >= 2:
                        logger.debug(f"Found {len(valid_options)} potential options via fallback")
                        return "multiple_choice"
                        
                except Exception:
                    continue
                    
        except Exception as e:
            logger.debug(f"Error in hidden MC detection: {e}")
        
        logger.debug("Defaulting to multiple_choice type")
        return "multiple_choice"

    def _extract_question_images(self, question_element) -> List[str]:
        """Extract image URLs with better error handling."""
        image_urls = []
        try:
            images = question_element.find_elements(By.TAG_NAME, "img")
            for img in images:
                src = img.get_attribute("src")
                if src and src.startswith(('http', 'data:')):
                    image_urls.append(src)
                    logger.debug(f"Found image: {src[:100]}...")
        except Exception as e:
            logger.debug(f"Error extracting images: {e}")
        
        return image_urls

    def _extract_ace_editor_content(self) -> List[str]:
        """Extract code from all ACE editors on the page."""
        code_snippets = []
        
        try:
            ace_editors = self.driver.find_elements(By.CSS_SELECTOR, '.ace_editor')
            logger.debug(f"Found {len(ace_editors)} ACE editors")
            
            for i, editor in enumerate(ace_editors):
                try:
                    # Method 1: Try ACE API
                    existing_code = self.driver.execute_script("""
                        try {
                            var editors = ace.edit(arguments[0]);
                            if (editors) {
                                return editors.getValue();
                            }
                        } catch (e) {}
                        return null;
                    """, editor)
                    
                    if existing_code and existing_code.strip():
                        code_snippets.append(f"Editor {i+1}:\n{existing_code.strip()}")
                        continue
                    
                    # Method 2: Extract from DOM
                    code_lines = editor.find_elements(By.CSS_SELECTOR, '.ace_line')
                    editor_code = []
                    
                    for line in code_lines:
                        line_text = line.get_attribute('textContent').strip()
                        if line_text:
                            editor_code.append(line_text)
                    
                    if editor_code:
                        code_snippet = '\n'.join(editor_code)
                        code_snippets.append(f"Editor {i+1}:\n{code_snippet}")
                        logger.debug(f"Extracted code from editor {i+1}")
                
                except Exception as e:
                    logger.debug(f"Error extracting from editor {i+1}: {e}")
                    continue
                    
        except Exception as e:
            logger.debug(f"Error finding ACE editors: {e}")
        
        return code_snippets

    def _enhance_question_with_context(self, question_text: str, question_element) -> str:
        """Enhance question text with images and code context for better AI analysis."""
        enhanced_text = question_text
        
        # Add image context
        image_urls = self._extract_question_images(question_element)
        if image_urls:
            enhanced_text += f"\n\nIMAGE CONTEXT: This question contains {len(image_urls)} image(s). "
            enhanced_text += "The images likely show test cases, code examples, or technical diagrams. "
            
            # Add specific context hints based on question content
            context_hints = {
                "test cases": "For test case questions: Sample/visible test cases are usually 2-3, while total test cases are often 10-15.",
                "output": "For output questions: Analyze the code logic step by step to determine the result.",
                "solved correctly": "For code correctness questions: Look at the code implementation and check if it matches the expected solution pattern.",
                "statement": "For code reading questions: Look at the code and identify which statements perform the specified action."
            }
            
            for keyword, hint in context_hints.items():
                if keyword in question_text.lower():
                    enhanced_text += f" {hint}"
                    break
        
        # Add code context from ACE editors
        code_snippets = self._extract_ace_editor_content()
        if code_snippets:
            enhanced_text += f"\n\nCODE CONTEXT:\n" + "\n\n".join(code_snippets)
            logger.debug(f"Enhanced question with {len(code_snippets)} code snippets")
        
        return enhanced_text
    
    def solve_question_and_continue(self) -> bool:
        """
        Main question solving method with improved error handling and logic.
        Fixed the major issues from the original implementation.
        """
        try:
            logger.info("Looking for next question...")
            
            self._debug_page_content()
            
            # Find question text using improved detection
            question_text, question_element = self._find_question_text()
            if not question_text:
                logger.warning("No question text found")
                return False
            
            logger.info(f"Question found: {question_text[:100]}...")
            
            # Determine question type with better logic
            question_type = self._determine_question_type()
            logger.info(f"Question type detected: {question_type}")
            
            # Route to appropriate handler
            handlers = {
                'multiple_choice': self._handle_multiple_choice_question,
                'text_input': self._handle_text_input_question,
                'ace_coding': self._handle_ace_coding_question
            }
            
            handler = handlers.get(question_type)
            if not handler:
                logger.error(f"Unknown question type: {question_type}")
                return False
            
            return handler(question_text, question_element)
                
        except Exception as e:
            logger.error(f"Error solving question: {e}")
            return False

    def _get_multiple_choice_options(self) -> Tuple[List[Any], List[str]]:
        """
        Improved option detection specifically for your CCBP platform.
        Returns both option elements and their text content.
        """
        logger.debug("Detecting multiple choice options")
        
        # Platform-specific selectors for CCBP (from your code)
        primary_selectors = [
            # Your original working selector
            (By.XPATH, "//div[contains(@class, 'RadioGroup___StyledBaseRadioButtonWrapper')]//span[@data-testid='text']"),
            # Alternative selectors
            (By.XPATH, "//div[contains(@class, 'RadioGroup')]//span[@data-testid='text']"),
            (By.XPATH, "//label[contains(@for, 'option')]//span"),
            (By.CSS_SELECTOR, '[data-testid="text"]'),
            (By.CSS_SELECTOR, 'input[type="radio"] + label'),
        ]
        
        # Try primary selectors first with detailed logging
        for selector_type, selector_value in primary_selectors:
            try:
                elements = self.driver.find_elements(selector_type, selector_value)
                logger.debug(f"Selector '{selector_value}' found {len(elements)} raw elements")
                
                if len(elements) >= 2:  # At least 2 options
                    texts = []
                    valid_elements = []
                    
                    for i, elem in enumerate(elements):
                        try:
                            text = elem.get_attribute('textContent').strip()
                            logger.debug(f"  Option {i}: '{text}' (length: {len(text)})")
                            
                            # Filter out invalid options
                            if text and len(text) > 0 and len(text) < 500:
                                # Skip obvious UI elements
                                skip_keywords = ['submit', 'next', 'skip', 'end practice', 
                                               'previous', 'back', 'close', 'cancel']
                                if not any(skip.lower() == text.lower() for skip in skip_keywords):
                                    texts.append(text)
                                    valid_elements.append(elem)
                                    logger.debug(f"    ✓ Valid option: '{text[:50]}'")
                        except Exception as e:
                            logger.debug(f"  Error processing element {i}: {e}")
                            continue
                    
                    if len(texts) >= 2:
                        logger.info(f"✓ Found {len(texts)} valid options using {selector_value}")
                        return valid_elements, texts
                            
            except Exception as e:
                logger.debug(f"Error with selector {selector_value}: {e}")
                continue
        
        logger.warning("No valid options found after all strategies")
        return [], []

    def _handle_multiple_choice_question(self, question_text: str, question_element) -> bool:
        """
        Enhanced multiple choice handler with fixed option detection and clicking.
        """
        try:
            logger.info("Processing multiple choice question")
            
            # Get options using improved detection
            option_elements, options_text = self._get_multiple_choice_options()
            
            if not options_text:
                logger.error("No multiple choice options found")
                return False
            
            logger.info(f"Found {len(options_text)} options:")
            for i, option_text in enumerate(options_text):
                logger.info(f"  Option {i+1}: {option_text}")
            
            # Enhance question with context
            enhanced_question = self._enhance_question_with_context(question_text, question_element)
            
            # Get AI answer - FIXED: Use self.ai_solver instead of self.solver
            logger.info("Requesting AI analysis...")
            ai_answer = self.ai_solver.get_answer(enhanced_question, options_text)
            
            if not ai_answer:
                logger.error("AI failed to provide answer")
                return False
            
            logger.info(f"AI selected: '{ai_answer}'")
            
            # Handle modal dialogs before clicking
            self._handle_modal_dialogs_safely()
            
            # Find and click the selected option
            success = self._click_selected_option(ai_answer, option_elements, options_text)
            
            if not success:
                logger.error("Failed to select option")
                return False
            
            logger.info("Option selected successfully")
            time.sleep(1)
            
            # Submit the answer
            return self._submit_answer_and_continue()
            
        except Exception as e:
            logger.error(f"Error handling multiple choice question: {e}")
            return False

    def _click_selected_option(self, ai_answer: str, option_elements: List, options_text: List[str]) -> bool:
        """
        Improved option clicking with multiple strategies and better matching.
        """
        # Strategy 1: Exact text match
        for i, option_text in enumerate(options_text):
            if option_text.strip().lower() == ai_answer.strip().lower():
                if i < len(option_elements):
                    if self._safe_click(option_elements[i]):
                        logger.info(f"Clicked exact match: {option_text}")
                        return True
        
        # Strategy 2: Partial text match
        for i, option_text in enumerate(options_text):
            if (ai_answer.lower() in option_text.lower() or 
                option_text.lower() in ai_answer.lower()):
                if i < len(option_elements):
                    if self._safe_click(option_elements[i]):
                        logger.info(f"Clicked partial match: {option_text}")
                        return True
        
        # Strategy 3: Find associated radio button
        for i, option_text in enumerate(options_text):
            if ai_answer.lower() in option_text.lower():
                try:
                    # Look for radio button near this option
                    parent = option_elements[i]
                    for _ in range(3):  # Search up the DOM tree
                        try:
                            radio = parent.find_element(By.CSS_SELECTOR, 'input[type="radio"]')
                            if self._safe_click(radio):
                                logger.info(f"Clicked radio button for: {option_text}")
                                return True
                        except:
                            pass
                        try:
                            parent = parent.find_element(By.XPATH, '..')
                        except:
                            break
                except Exception as e:
                    logger.debug(f"Error finding radio for option {i}: {e}")
                    continue
        
        logger.error(f"All click strategies failed for answer: {ai_answer}")
        return False

    def _handle_text_input_question(self, question_text: str, question_element) -> bool:
        """
        Handle text input questions with improved ACE editor support.
        FIXED: Use self.ai_solver instead of self.solver
        """
        try:
            logger.info("Handling text input question")
            
            # Check for ACE editor first
            try:
                ace_editor = self.driver.find_element(By.CSS_SELECTOR, '.ace_editor')
                if ace_editor.is_displayed():
                    return self._handle_ace_editor_input(question_text, question_element)
            except:
                pass
            
            # Handle regular textarea
            textarea_selectors = [
                (By.CSS_SELECTOR, 'textarea[data-testid="input"]'),
                (By.CSS_SELECTOR, 'textarea[placeholder*="answer"]'),
                (By.CSS_SELECTOR, 'textarea.sc-iRbamj'),
                (By.TAG_NAME, 'textarea')
            ]
            
            textarea = None
            for selector in textarea_selectors:
                textarea = self._wait_for_element(selector, timeout=SHORT_WAIT_TIME)
                if textarea:
                    logger.debug(f"Found textarea using: {selector}")
                    break
            
            if not textarea:
                logger.error("No textarea input field found")
                return False
            
            # Get AI answer - FIXED: Use self.ai_solver
            enhanced_question = self._enhance_question_with_context(question_text, question_element)
            answer = self.ai_solver.get_text_answer(enhanced_question)
            
            if not answer:
                logger.error("AI failed to generate answer")
                return False
            
            logger.info(f"AI generated answer ({len(answer)} chars)")
            
            # Input the answer
            try:
                textarea.clear()
                textarea.send_keys(answer)
                logger.info("Answer entered into textarea")
                time.sleep(1)
                
                return self._submit_answer_and_continue()
                
            except Exception as e:
                logger.error(f"Error inputting answer: {e}")
                return False
                
        except Exception as e:
            logger.error(f"Error handling text input question: {e}")
            return False

    def _handle_ace_editor_input(self, question_text: str, question_element) -> bool:
        """Handle ACE editor input with improved code injection."""
        try:
            logger.info("Handling ACE editor input")
            
            # Extract existing code if any
            existing_code = self._get_ace_editor_content()
            enhanced_question = question_text
            
            if existing_code:
                enhanced_question += f"\n\nExisting code:\n{existing_code}"
                logger.info(f"Found existing code ({len(existing_code)} chars)")
            
            # Get AI-generated code - FIXED: Use self.ai_solver
            enhanced_question = self._enhance_question_with_context(enhanced_question, question_element)
            code = self.ai_solver.get_text_answer(enhanced_question)
            
            if not code:
                logger.error("AI failed to generate code")
                return False
            
            logger.info(f"AI generated code ({len(code)} chars)")
            
            # Input code into ACE editor
            if self._set_ace_editor_content(code):
                logger.info("Code successfully input to ACE editor")
                time.sleep(1)
                return self._submit_answer_and_continue()
            else:
                logger.error("Failed to input code to ACE editor")
                return False
                
        except Exception as e:
            logger.error(f"Error handling ACE editor: {e}")
            return False

    def _get_ace_editor_content(self) -> str:
        """Extract content from ACE editor."""
        try:
            content = self.driver.execute_script("""
                try {
                    var aceEditor = ace.edit(document.querySelector('.ace_editor'));
                    if (aceEditor) {
                        return aceEditor.getValue();
                    }
                } catch (e) {}
                return '';
            """)
            return content.strip() if content else ""
        except Exception as e:
            logger.debug(f"Error extracting ACE content: {e}")
            return ""

    def _set_ace_editor_content(self, code: str) -> bool:
        """Set content in ACE editor using multiple methods."""
        try:
            # Method 1: ACE API
            success = self.driver.execute_script("""
                try {
                    var aceEditor = ace.edit(document.querySelector('.ace_editor'));
                    if (aceEditor) {
                        aceEditor.setValue(arguments[0]);
                        aceEditor.clearSelection();
                        return true;
                    }
                } catch (e) {}
                return false;
            """, code)
            
            if success:
                logger.debug("ACE content set via API")
                return True
            
            # Method 2: Direct textarea manipulation
            try:
                ace_textarea = self.driver.find_element(By.CSS_SELECTOR, '.ace_text-input')
                self.driver.execute_script("arguments[0].value = arguments[1];", ace_textarea, code)
                ace_textarea.send_keys(Keys.SPACE + Keys.BACKSPACE)  # Trigger change event
                logger.debug("ACE content set via textarea")
                return True
            except:
                pass
            
            return False
            
        except Exception as e:
            logger.error(f"Error setting ACE content: {e}")
            return False

    def _handle_ace_coding_question(self, question_text: str, question_element) -> bool:
        """
        Handle dedicated ACE coding questions.
        FIXED: Use self.ai_solver instead of self.solver
        """
        try:
            logger.info("Handling ACE coding question")
            
            ace_editor = self.driver.find_element(By.CSS_SELECTOR, '.ace_editor')
            if not ace_editor.is_displayed():
                logger.error("ACE editor not found or not visible")
                return False
            
            # Get existing code
            existing_code = self._get_ace_editor_content()
            enhanced_question = question_text
            
            if existing_code:
                enhanced_question += f"\n\nExisting code in editor:\n{existing_code}"
            
            # Get AI response - FIXED: Use self.ai_solver
            enhanced_question = self._enhance_question_with_context(enhanced_question, question_element)
            answer = self.ai_solver.get_text_answer(enhanced_question)
            
            if not answer:
                logger.error("AI failed to provide code")
                return False
            
            # Set the code
            if not self._set_ace_editor_content(answer):
                logger.error("Failed to input code")
                return False
            
            logger.info("Code input successful")
            
            # Find submit button for coding questions
            submit_selectors = [
                "//button[@data-testid='submit']",
                "//button[contains(text(), 'Submit')]",
                "//button[contains(text(), 'Run')]"
            ]
            
            for selector in submit_selectors:
                try:
                    submit_btn = self.driver.find_element(By.XPATH, selector)
                    if self._safe_click(submit_btn):
                        logger.info("Submit button clicked")
                        time.sleep(2)
                        return True
                except:
                    continue
            
            logger.warning("No submit button found for coding question")
            return False
            
        except Exception as e:
            logger.error(f"Error handling ACE coding question: {e}")
            return False
        
    def _submit_answer_and_continue(self) -> bool:
        """
        Improved submit and navigation logic with better error handling.
        """
        try:
            # Handle modals before submitting
            self._handle_modal_dialogs_safely()
            
            # Find submit button with multiple selectors
            submit_selectors = [
                (By.XPATH, "//button[@data-testid='submit']"),
                (By.XPATH, "//button[contains(text(), 'Submit')]"),
                (By.XPATH, "//button[contains(text(), 'Next')]"),
                (By.CSS_SELECTOR, 'button[type="submit"]'),
                (By.CSS_SELECTOR, 'input[type="submit"]')
            ]
            
            submit_button = None
            for selector_type, selector_value in submit_selectors:
                submit_button = self._wait_for_element(
                    (selector_type, selector_value),
                    timeout=SHORT_WAIT_TIME,
                    condition=EC.element_to_be_clickable
                )
                if submit_button:
                    logger.debug(f"Found submit button: {selector_value}")
                    break
            
            if not submit_button:
                logger.error("No submit button found")
                return False
            
            # Click submit button
            if not self._safe_click(submit_button):
                logger.error("Failed to click submit button")
                return False
            
            logger.info("Submit button clicked")
            time.sleep(2)  # Allow processing
            
            # Handle post-submit modals
            self._handle_modal_dialogs_safely()
            
            # Check for navigation or completion
            return self._handle_post_submit_navigation()
            
        except Exception as e:
            logger.error(f"Error submitting answer: {e}")
            return False

    def _handle_post_submit_navigation(self) -> bool:
        """Handle navigation after submitting an answer."""
        try:
            # Wait for any loading/processing
            time.sleep(2)
            
            # DON'T CHECK FOR COMPLETION HERE - let process_test() handle it
            # The page might show "score" or other text during the test
            
            # Look for next/continue button
            next_selectors = [
                (By.XPATH, "//button[contains(text(), 'Next')]"),
                (By.XPATH, "//button[contains(text(), 'Continue')]"),
                (By.XPATH, "//button[contains(text(), 'Next Question')]"),
                (By.XPATH, "//a[contains(text(), 'Next')]"),
                (By.CSS_SELECTOR, "button[data-testid='next']"),
                (By.CSS_SELECTOR, "button[data-testid='continue']"),
            ]
            
            for selector_type, selector_value in next_selectors:
                try:
                    next_button = self._wait_for_element(
                        (selector_type, selector_value),
                        timeout=3,
                        condition=EC.element_to_be_clickable
                    )
                    
                    if next_button:
                        if self._safe_click(next_button):
                            logger.info("Next button clicked successfully")
                            time.sleep(2)
                            return True
                except:
                    continue
            
            # If no next button, question might auto-advance
            logger.info("No next button found - question may auto-advance")
            time.sleep(2)
            return True
            
        except Exception as e:
            logger.error(f"Error in post-submit navigation: {e}")
            return False

    def _handle_modal_dialogs_safely(self):
        """
        Improved modal dialog handling with better safety checks.
        """
        try:
            # Handle test type specific modals
            if hasattr(self, 'test_type'):
                if self.test_type == 'exam':
                    self._maintain_test_window_focus()
                    self._handle_proctoring_modals()
                elif self.test_type == 'practice':
                    self._handle_practice_modals()
        except Exception as e:
            logger.debug(f"Error in modal handling: {e}")

    def _handle_proctoring_modals(self):
        """Handle proctoring-related modals for exams."""
        try:
            # Look for specific proctoring modal
            modal_selectors = [
                "//div[contains(@class, 'ReactModal__Overlay') and contains(@class, 'continuous-moderation-modal-overlay-styles')]",
                "//div[contains(@class, 'continuous-moderation-modal-overlay-styles')]",
                ".ReactModal__Overlay"
            ]
            
            for selector in modal_selectors:
                try:
                    modal = self.driver.find_element(By.XPATH if selector.startswith('//') else By.CSS_SELECTOR, selector)
                    if modal.is_displayed():
                        logger.debug("Proctoring modal detected")
                        
                        # Look for OK button
                        ok_button = modal.find_element(By.XPATH, ".//button[.//span[contains(text(), 'OK')]]")
                        if ok_button and ok_button.is_displayed():
                            self._safe_click(ok_button)
                            logger.debug("Proctoring modal dismissed")
                            time.sleep(1)
                            return
                except:
                    continue
                    
        except Exception as e:
            logger.debug(f"Error handling proctoring modals: {e}")

    def _handle_practice_modals(self):
        """Handle modals for practice tests (minimal intervention)."""
        try:
            overlays = self.driver.find_elements(By.XPATH, "//div[contains(@class, 'overlay') or contains(@class, 'Modal')]")
            for overlay in overlays:
                if overlay.is_displayed():
                    # Try escape key first
                    self.driver.find_element(By.TAG_NAME, 'body').send_keys(Keys.ESCAPE)
                    time.sleep(0.5)
                    break
        except Exception as e:
            logger.debug(f"Error handling practice modals: {e}")

    def _maintain_test_window_focus(self):
        """Maintain focus for exam proctoring requirements."""
        try:
            self.driver.switch_to.window(self.driver.current_window_handle)
            
            # Execute focus maintenance script
            self.driver.execute_script("""
                window.focus();
                document.body.focus();
                
                // Add blur event listener to refocus
                if (!window.blurListenerAdded) {
                    window.addEventListener('blur', function(e) {
                        setTimeout(function() {
                            window.focus();
                        }, 10);
                    });
                    window.blurListenerAdded = true;
                }
            """)
            
            try:
                self.driver.maximize_window()
            except:
                pass
                
        except Exception as e:
            logger.debug(f"Error maintaining focus: {e}")

    def start_auto_detection(self):
        """
        Improved continuous auto-detection with better performance and error handling.
        """
        logger.info("Starting continuous test detection mode")
        print("\n" + "="*80)
        print("CONTINUOUS MODE: Monitoring for tests...")
        print("="*80)
        print("Open your test (practice or exam) in a new tab when ready.")
        print("The script will automatically detect and solve tests.")
        print("Press Ctrl+C or close browser to stop.")
        print("="*80 + "\n")
        
        consecutive_errors = 0
        max_consecutive_errors = 5
        
        while True:
            try:
                original_handle = self.driver.current_window_handle
                all_handles = self.driver.window_handles
                test_found = False
                
                # Check each tab for test content
                for handle in all_handles:
                    try:
                        self.driver.switch_to.window(handle)
                        current_url = self.driver.current_url
                        
                        # Improved test detection patterns
                        test_patterns = [
                            'practice', 'coding-practice', 'test', 'quiz', 
                            'assessment', 'exam', 'assignment', 'nxtwave.tech'
                        ]
                        
                        if any(pattern in current_url.lower() for pattern in test_patterns):
                            # Skip if already processed
                            if current_url in self.processed_urls:
                                if time.time() - self._last_processed_log > 60:
                                    logger.info(f"Skipping processed exam: {current_url[:60]}...")
                                    self._last_processed_log = time.time()
                                continue
                            
                            # Check for completion
                            if self._is_test_completed():
                                logger.info("Test already completed")
                                self.processed_urls.add(current_url)
                                continue
                            
                            # Check for actual questions
                            if not self._has_active_questions():
                                logger.info("No active questions found")
                                self.processed_urls.add(current_url)
                                continue
                            
                            # Determine test type
                            self.test_type = 'practice' if 'practice' in current_url.lower() else 'exam'
                            logger.info(f"Found {self.test_type.upper()} test: {current_url}")
                            test_found = True
                            break
                    
                    except Exception as e:
                        logger.debug(f"Error checking tab: {e}")
                        continue
                
                # Process found test
                if test_found:
                    success = self._process_test()
                    self.processed_urls.add(current_url)
                    
                    if success:
                        logger.info(f"{self.test_type.capitalize()} automation completed successfully")
                    
                    # Reset and wait before next detection
                    self.test_type = None
                    time.sleep(30)  # Prevent re-detection
                    consecutive_errors = 0  # Reset error counter on success
                
                # Return to original tab
                if not test_found:
                    try:
                        self.driver.switch_to.window(original_handle)
                    except:
                        if self.driver.window_handles:
                            self.driver.switch_to.window(self.driver.window_handles[0])
                
                # Adaptive waiting
                wait_time = 5 if not test_found else 30
                time.sleep(wait_time)
                
                # Check if browser is still alive
                try:
                    self.driver.title
                except:
                    logger.info("Browser closed - ending automation")
                    break
                    
            except KeyboardInterrupt:
                logger.info("User interrupted (Ctrl+C) - exiting")
                break
            except Exception as e:
                consecutive_errors += 1
                logger.warning(f"Error in monitoring loop ({consecutive_errors}/{max_consecutive_errors}): {e}")
                
                if consecutive_errors >= max_consecutive_errors:
                    logger.error("Too many consecutive errors - stopping automation")
                    break
                
                time.sleep(10)  # Longer wait on error

    def _is_test_completed(self) -> bool:
        """Check if test is already completed with more accurate detection."""
        try:
            # Get page source
            page_source = self.driver.page_source.lower()
            
            # SPECIFIC completion indicators (not just "score")
            completion_phrases = [
                'test completed',
                'exam completed', 
                'all questions answered',
                'thank you for completing',
                'test finished',
                'exam finished',
                'view results',
                'your score is',  # More specific than just "score"
                'test results',
                'congratulations on completing',
                'submission successful'
            ]
            
            # Check if ANY completion phrase exists
            for phrase in completion_phrases:
                if phrase in page_source:
                    logger.info(f"Test completion detected: '{phrase}'")
                    return True
            
            # Check for specific completion elements in DOM
            completion_selectors = [
                "//div[contains(text(), 'Test Completed')]",
                "//div[contains(text(), 'Exam Completed')]",
                "//h1[contains(text(), 'Results')]",
                "//div[contains(@class, 'test-complete')]",
                "//div[contains(@class, 'exam-complete')]",
            ]
            
            for selector in completion_selectors:
                try:
                    elements = self.driver.find_elements(By.XPATH, selector)
                    if elements and elements[0].is_displayed():
                        logger.info(f"Test completion element found: {selector}")
                        return True
                except:
                    continue
            
            return False
            
        except Exception as e:
            logger.debug(f"Error checking completion: {e}")
            return False

    def _has_active_questions(self) -> bool:
        """Check if there are active questions on the page."""
        try:
            question_xpath = "//*[contains(@class, 'RadioGroup') or contains(@data-testid, 'option') or " + \
                            "contains(@class, 'question') or contains(text(), 'Instruction:')]"
            
            question_elements = self.driver.find_elements(By.XPATH, question_xpath)
            return len(question_elements) > 0
        except:
            return False

    def _process_test(self) -> bool:
        """Process a detected test by solving questions with better continuation logic."""
        logger.info(f"Starting {self.test_type} automation")
        
        question_count = 0
        max_questions = 100  # Safety limit
        consecutive_failures = 0
        max_consecutive_failures = 5  # Increased from 3 to 5
        total_failures = 0
        max_total_failures = 20  # Total failures allowed before stopping
        
        while question_count < max_questions:
            try:
                # Check if test is actually completed BEFORE trying to solve
                if self._is_test_completed():
                    logger.info(f"Test completed - {question_count} questions solved")
                    break
                
                # Check if there are active questions
                if not self._has_active_questions():
                    logger.info("No more active questions found")
                    # Wait a bit in case page is loading
                    time.sleep(2)
                    if not self._has_active_questions():
                        logger.info(f"Test finished - {question_count} questions solved")
                        break
                
                # Try to solve the current question
                logger.info(f"Processing question {question_count + 1}...")
                success = self.solve_question_and_continue()
                
                if success:
                    question_count += 1
                    consecutive_failures = 0  # Reset consecutive counter on success
                    logger.info(f"✓ Question {question_count} solved successfully")
                    
                    # Wait for next question to load
                    time.sleep(2)
                else:
                    consecutive_failures += 1
                    total_failures += 1
                    logger.warning(f"Failed to solve question (attempt {consecutive_failures}/{max_consecutive_failures})")
                    
                    # CHANGED: Instead of stopping, skip to next question
                    if consecutive_failures >= max_consecutive_failures:
                        logger.warning("⚠️ Too many consecutive failures - SKIPPING this question")
                        logger.info("💡 You can manually answer this question if needed")
                        
                        # Reset consecutive counter but keep trying
                        consecutive_failures = 0
                        
                        # Wait longer to give you time to manually answer
                        logger.info("Waiting 10 seconds for manual intervention...")
                        time.sleep(10)
                        
                        # Check if manually answered (question changed)
                        if self._has_active_questions():
                            logger.info("Question still present - continuing automation")
                        else:
                            logger.info("Question appears to be answered - continuing")
                        
                        continue  # Continue to next question instead of breaking
                    
                    # Check total failures (safety limit)
                    if total_failures >= max_total_failures:
                        logger.error(f"Reached maximum total failures ({max_total_failures}) - stopping")
                        break
                    
                    # Wait before retry
                    time.sleep(1)
                    
            except KeyboardInterrupt:
                logger.info("User interrupted - stopping automation")
                break
            except Exception as e:
                consecutive_failures += 1
                total_failures += 1
                logger.error(f"Error processing question {question_count + 1}: {e}")
                
                # Same logic - skip instead of stop
                if consecutive_failures >= max_consecutive_failures:
                    logger.warning("⚠️ Too many consecutive errors - SKIPPING this question")
                    consecutive_failures = 0
                    time.sleep(10)
                    continue
                
                if total_failures >= max_total_failures:
                    logger.error(f"Reached maximum total failures ({max_total_failures}) - stopping")
                    break
                
                time.sleep(2)
        
        logger.info(f"Test automation finished - Total questions solved: {question_count}")
        logger.info(f"Total failures encountered: {total_failures}")
        return question_count > 0

    def close(self):
        """Clean up resources."""
        logger.info("Closing WebDriver")
        try:
            if hasattr(self, 'driver') and self.driver:
                self.driver.quit()
        except Exception as e:
            logger.debug(f"Error closing driver: {e}")


# Main execution
if __name__ == "__main__":
    load_dotenv()
    
    automator = None
    try:
        automator = TestAutomator()
        
        if automator.login():
            logger.info("Login successful - starting continuous automation")
            automator.start_auto_detection()
        else:
            logger.error("Login failed - cannot continue")
            
    except KeyboardInterrupt:
        logger.info("Script interrupted by user")
    except Exception as e:
        logger.error(f"Fatal error: {e}")
    finally:
        if automator:
            automator.close()
        
        print("\nAutomation finished. Thank you!") 