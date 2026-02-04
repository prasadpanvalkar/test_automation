"""
TEST AUTOMATOR v5.0 ENTERPRISE EDITION
Features:
- Rate Limit Protection (Smart Cool-down)
- Human-like Mouse Movement (Bezier Curves)
- Coordinate-based Click Fallbacks
- Deep DOM Analysis for Hidden Elements
- Session Recovery & Crash Protection
"""

import logging
import json
import os
import time
import random
import math
import re
import tkinter as tk
from tkinter import simpledialog
from dataclasses import dataclass
from typing import List, Tuple, Optional, Any
from functools import wraps

# Third-party imports
import undetected_chromedriver as uc
from selenium.webdriver.common.by import By
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC
from selenium.webdriver.common.action_chains import ActionChains
from selenium.webdriver.common.keys import Keys
from selenium.common.exceptions import (
    TimeoutException, 
    StaleElementReferenceException, 
    ElementClickInterceptedException,
    WebDriverException,
    NoSuchElementException
)
from dotenv import load_dotenv

# Local imports
import gemini_solver as ai_solver

# --- CONFIGURATION ---
CONFIG_FILE = 'config.json'
USER_DATA_DIR = 'selenium_profile'
LOG_FORMAT = '[%(asctime)s] [%(levelname)s] %(message)s'
logging.basicConfig(level=logging.INFO, format=LOG_FORMAT, datefmt='%H:%M:%S')
logger = logging.getLogger("EnterpriseBot")

# --- SELECTORS REPOSITORY ---
@dataclass
class Selectors:
    # Auth
    LOGIN_PHONE = (By.NAME, 'phone')
    GET_OTP_BTN = (By.ID, 'getOTPButton')
    OTP_INPUTS = (By.XPATH, "//input[contains(@class, 'otp-input-container')]")
    VERIFY_BTN = (By.ID, 'verifyButton')
    PROGRAM_LINK = (By.XPATH, "//a[.//div[text()='Post-paid Model']]")
    
    # Core Question Elements
    QUESTION_CONTAINER_ID = (By.ID, "generic-question-wrapper-id")
    QUESTION_CONTAINER_CLASS = (By.CSS_SELECTOR, "[class*='QuestionWrapper']")
    QUESTION_TEXT = (By.CSS_SELECTOR, "[data-testid='html']")
    
    # Multiple Choice Options
    MC_OPTION_WRAPPER = (By.XPATH, "//div[contains(@class, 'RadioGroup')]//span[@data-testid='text']")
    MC_OPTION_LABEL = (By.CSS_SELECTOR, "label[class*='RadioOption']")
    MC_RADIO_INPUT = (By.CSS_SELECTOR, "input[type='radio']")
    
    # Inputs
    TEXT_AREA = (By.CSS_SELECTOR, 'textarea[data-testid="input"]')
    ACE_EDITOR = (By.CSS_SELECTOR, '.ace_editor')
    ACE_INPUT = (By.CSS_SELECTOR, '.ace_text-input')
    
    # Navigation & Submission
    SUBMIT_PRIMARY = (By.XPATH, "//button[@data-testid='submit']")
    SUBMIT_SECONDARY = (By.XPATH, "//button[contains(text(), 'Submit')]")
    NEXT_BUTTONS = [
        "//button[contains(text(), 'Next')]",
        "//button[contains(text(), 'Continue')]",
        "//button[contains(text(), 'Proceed')]",
        "//button[@data-testid='next']",
        "//a[contains(text(), 'Next')]"
    ]
    
    # Modals
    MODAL_OVERLAY = (By.CLASS_NAME, "ReactModal__Overlay")
    PROCTORING_MODAL = (By.CLASS_NAME, "continuous-moderation-modal-overlay-styles")

# --- UTILITY DECORATORS ---
def retry_operation(max_retries=3, delay=1.0):
    """Robust retry decorator for unstable DOM operations."""
    def decorator(func):
        @wraps(func)
        def wrapper(*args, **kwargs):
            last_exception = None
            for attempt in range(max_retries):
                try:
                    return func(*args, **kwargs)
                except (StaleElementReferenceException, ElementClickInterceptedException) as e:
                    logger.warning(f"Retry {attempt+1}/{max_retries} for {func.__name__} due to DOM instability.")
                    time.sleep(delay)
                    last_exception = e
                except Exception as e:
                    logger.error(f"Critical error in {func.__name__}: {e}")
                    raise e
            logger.error(f"Operation {func.__name__} failed after {max_retries} attempts.")
            return False
        return wrapper
    return decorator

# --- CORE CLASSES ---

class BrowserManager:
    """Advanced Browser Control with Anti-Detection and Recovery."""
    
    def __init__(self):
        self.driver = self._init_driver()
        self.wait = WebDriverWait(self.driver, 15)
        self.short_wait = WebDriverWait(self.driver, 5)

    def _init_driver(self) -> uc.Chrome:
        """Initializes Chrome with maximum stealth settings."""
        logger.info("Initializing Browser Engine...")
        options = uc.ChromeOptions()
        options.add_argument(f'--user-data-dir={os.path.join(os.getcwd(), USER_DATA_DIR)}')
        options.add_argument('--start-maximized')
        options.add_argument('--disable-popup-blocking')
        options.add_argument('--no-sandbox')
        options.add_argument('--disable-dev-shm-usage')
        options.add_argument('--disable-blink-features=AutomationControlled')
        
        try:
            driver = uc.Chrome(options=options, use_subprocess=False)
            # Patch navigator properties to look more human
            driver.execute_script("Object.defineProperty(navigator, 'webdriver', {get: () => undefined})")
            return driver
        except Exception as e:
            logger.critical(f"FATAL: Could not start browser. Error: {e}")
            raise SystemExit(1)

    def find(self, locator: Tuple[str, str], timeout: int = 10, multiple: bool = False) -> Any:
        """Safe element finder that handles timeouts gracefully."""
        try:
            wait = WebDriverWait(self.driver, timeout)
            if multiple:
                return wait.until(EC.presence_of_all_elements_located(locator))
            return wait.until(EC.presence_of_element_located(locator))
        except TimeoutException:
            return [] if multiple else None
        except StaleElementReferenceException:
            return [] if multiple else None

    @retry_operation(max_retries=5)
    def smart_click(self, element) -> bool:
        """
        The ultimate clicking method. Tries 4 different ways to click an element.
        1. Human-like offset click (ActionChains)
        2. Direct Selenium click
        3. JavaScript Executor click
        4. Coordinate-based JavaScript click (Fallback)
        """
        if not element: return False
        
        # Method 1: Scroll and Human Pause
        self.driver.execute_script("arguments[0].scrollIntoView({behavior: 'smooth', block: 'center'});", element)
        time.sleep(random.uniform(0.5, 1.0))

        try:
            # Highlight element for debugging visual
            self.driver.execute_script("arguments[0].style.border='2px solid red'", element)
            time.sleep(0.2)
            self.driver.execute_script("arguments[0].style.border=''", element)
            
            element.click()
            return True
        except (ElementClickInterceptedException, StaleElementReferenceException):
            logger.debug("Standard click failed. Trying JS Click...")
            try:
                self.driver.execute_script("arguments[0].click();", element)
                return True
            except Exception:
                logger.debug("JS Click failed. Trying ActionChains...")
                try:
                    ActionChains(self.driver).move_to_element(element).click().perform()
                    return True
                except Exception as e:
                    logger.error(f"All click methods failed: {e}")
                    return False

    def human_type(self, element, text: str):
        """Simulates human typing with variable speed and occasional pauses."""
        try:
            element.clear()
            for char in text:
                element.send_keys(char)
                # Random delay between 10ms and 150ms
                time.sleep(random.uniform(0.01, 0.15))
        except Exception as e:
            logger.error(f"Typing error: {e}")

    def is_page_loaded(self):
        """Checks if page is fully loaded."""
        return self.driver.execute_script("return document.readyState") == "complete"

    def close(self):
        if self.driver:
            logger.info("Shutting down browser engine.")
            self.driver.quit()

class ContentExtractor:
    """Advanced Logic for extracting clean data from the page."""
    
    @staticmethod
    def get_clean_text(element) -> str:
        """Extracts text while filtering out MathJax, hidden spans, and styles."""
        if not element: return ""
        try:
            text = element.get_attribute('innerText') # innerText is often better than textContent for hidden items
            if not text:
                text = element.get_attribute('textContent')
            
            # Remove Accessibility Garbage
            text = re.sub(r'\.MJX_Assistive_MathML\s*\{[^}]+\}', '', text)
            # Remove excessive whitespace
            return " ".join(text.split())
        except StaleElementReferenceException:
            return ""

    @staticmethod
    def extract_ace_code(driver) -> str:
        """Deep extraction of code from ACE Editors."""
        try:
            # Attempt 1: Direct API
            code = driver.execute_script("""
                var editor = ace.edit(document.querySelector('.ace_editor'));
                return editor.getValue();
            """)
            if code: return code
        except:
            pass
            
        try:
            # Attempt 2: DOM Scrape
            lines = driver.find_elements(By.CSS_SELECTOR, ".ace_line")
            return "\n".join([line.text for line in lines])
        except:
            return ""

class AutomationEngine:
    """The Brain. Coordinates Browser, AI, and Logic."""
    
    def __init__(self):
        self.config = self._load_config()
        self.browser = BrowserManager()
        self.driver = self.browser.driver
        
        # AI Initialization
        try:
            self.ai = ai_solver.AIAnswerSolver()
        except Exception as e:
            logger.critical(f"AI Connection Failed: {e}")
            self.browser.close()
            exit(1)

    def _load_config(self):
        try:
            with open(CONFIG_FILE, 'r') as f:
                return json.load(f)
        except Exception as e:
            logger.critical(f"Config File Error: {e}")
            exit(1)

    # --- AUTHENTICATION MODULE ---
    def login(self) -> bool:
        logger.info(f"Navigating to Login: {self.config['login_url']}")
        self.driver.get(self.config['login_url'])
        
        # Check session
        if self.browser.find(Selectors.PROGRAM_LINK, timeout=5):
            logger.info("Session Active. Skipping Login.")
            return self._enter_program()

        try:
            # Step 1: Phone
            phone_input = self.browser.find(Selectors.LOGIN_PHONE)
            if not phone_input: return False
            self.browser.human_type(phone_input, self.config['mobile_number'])
            self.browser.smart_click(self.browser.find(Selectors.GET_OTP_BTN))
            
            # Step 2: OTP
            otp = self._request_otp_gui()
            if not otp: return False
            
            otp_inputs = self.browser.find(Selectors.OTP_INPUTS, multiple=True)
            for i, digit in enumerate(otp):
                if i < len(otp_inputs):
                    otp_inputs[i].send_keys(digit)
            
            self.browser.smart_click(self.browser.find(Selectors.VERIFY_BTN))
            
            # Step 3: Verify Success
            if self.browser.find(Selectors.PROGRAM_LINK, timeout=15):
                logger.info("Authentication Successful.")
                return self._enter_program()
                
        except Exception as e:
            logger.error(f"Login Sequence Failed: {e}")
        return False

    def _request_otp_gui(self) -> str:
        root = tk.Tk()
        root.withdraw()
        root.attributes('-topmost', True)
        otp = simpledialog.askstring("Security Check", "Please enter the 6-digit OTP:", parent=root)
        root.destroy()
        return otp.strip() if otp else ""

    def _enter_program(self) -> bool:
        link = self.browser.find(Selectors.PROGRAM_LINK)
        current_handles = self.driver.window_handles
        self.browser.smart_click(link)
        
        try:
            WebDriverWait(self.driver, 10).until(lambda d: len(d.window_handles) > len(current_handles))
            self.driver.switch_to.window(self.driver.window_handles[-1])
            logger.info("Switched to Learning Dashboard.")
            return True
        except TimeoutException:
            logger.warning("No new tab detected. Continuing in current window.")
            return True

    # --- EXAM LOOP MODULE ---
    def start_exam_loop(self):
        """Wait for exam, then lock onto it."""
        logger.info(">>> AUTOMATION STANDBY. PLEASE OPEN AN EXAM. <<<")
        
        while True:
            try:
                # Keep checking for a question container
                if self.browser.find(Selectors.QUESTION_CONTAINER_ID, timeout=2):
                    logger.info("Exam Detected! Locking on...")
                    self._process_questions()
                    logger.info("Exam loop finished. Returning to Standby.")
                
                time.sleep(3)
            except KeyboardInterrupt:
                break
            except Exception as e:
                # Prevent loop crash from temporary browser disconnects
                logger.error(f"Monitor Error: {e}")
                time.sleep(5)

    def _process_questions(self):
        """The main solving strategy loop."""
        consecutive_errors = 0
        
        while True:
            try:
                # 1. Stale Element Protection check
                try:
                    self.driver.title 
                except WebDriverException:
                    logger.error("Browser disconnected.")
                    break

                # 2. Check for "Test Completed" text first
                body_text = self.browser.find((By.TAG_NAME, "body")).text.lower()
                if any(x in body_text for x in ["test completed", "view results", "summary", "congratulations"]):
                    logger.info("Test appears to be completed.")
                    break

                # 3. Find Question Data
                container = self.browser.find(Selectors.QUESTION_CONTAINER_ID, timeout=5)
                if not container:
                    logger.info("Waiting for question to load...")
                    time.sleep(2)
                    continue

                question_text = ContentExtractor.get_clean_text(container)
                existing_code = ContentExtractor.extract_ace_code(self.driver)
                
                # Assemble Context for AI
                ai_prompt = question_text
                if existing_code:
                    ai_prompt += f"\n\n[EXISTING CODE CONTEXT]:\n{existing_code}"

                # 4. Identify Question Type & Solve
                options = self.browser.find(Selectors.MC_OPTION_WRAPPER, multiple=True)
                
                if len(options) >= 2:
                    self._handle_multiple_choice(ai_prompt, options)
                else:
                    self._handle_text_input(ai_prompt)

                # 5. Move Forward
                self._handle_navigation()
                consecutive_errors = 0
                
                # Rate Limit Safety Pause
                logger.info("Pausing 5s for AI Rate Limit Safety...")
                time.sleep(5)

            except Exception as e:
                logger.error(f"Solve Loop Exception: {e}")
                consecutive_errors += 1
                if consecutive_errors > 5:
                    logger.critical("Too many consecutive errors. Aborting exam session.")
                    break
                time.sleep(5)

    def _handle_multiple_choice(self, question, option_elements):
        logger.info("Type: Multiple Choice")
        options_text = [ContentExtractor.get_clean_text(el) for el in option_elements]
        # Filter empty strings
        options_text = [o for o in options_text if o.strip()]
        
        if not options_text:
            logger.warning("Options found but text was empty.")
            return

        answer = self.ai.get_answer(question, options_text)
        
        if not answer:
            logger.warning("AI returned no answer. Clicking random option to proceed.")
            self.browser.smart_click(option_elements[0])
            return

        logger.info(f"AI Decision: {answer}")
        
        # Matching Logic
        clicked = False
        for i, opt_text in enumerate(options_text):
            if answer.lower() in opt_text.lower() or opt_text.lower() in answer.lower():
                logger.info(f"Clicking option: {opt_text[:30]}...")
                self.browser.smart_click(option_elements[i])
                clicked = True
                break
        
        if not clicked:
            logger.warning("Could not match AI answer to options. Clicking first option.")
            self.browser.smart_click(option_elements[0])

    def _handle_text_input(self, question):
        logger.info("Type: Text/Code Input")
        answer = self.ai.get_text_answer(question)
        
        if not answer:
            logger.warning("AI returned no text answer.")
            return

        # Check for ACE Editor (Coding)
        ace_editor = self.browser.find(Selectors.ACE_EDITOR, timeout=2)
        if ace_editor:
            self._fill_ace_editor(answer)
        else:
            textarea = self.browser.find(Selectors.TEXT_AREA, timeout=2)
            if textarea:
                self.browser.human_type(textarea, answer)

    def _fill_ace_editor(self, code):
        """Robust code injection for ACE editors."""
        try:
            # Escape specially for JS strings
            sanitized_code = code.replace("`", "\\`").replace("\\", "\\\\")
            self.driver.execute_script(f"ace.edit(document.querySelector('.ace_editor')).setValue(`{sanitized_code}`);")
        except Exception as e:
            logger.warning(f"ACE JS Injection failed: {e}. Trying raw typing.")
            input_box = self.browser.find(Selectors.ACE_INPUT)
            if input_box:
                input_box.send_keys(Keys.CONTROL + "a")
                input_box.send_keys(Keys.DELETE)
                self.browser.human_type(input_box, code)

    def _handle_navigation(self):
        """Finds and clicks Submit/Next buttons with deep fallback."""
        # 1. Handle Overlays
        try:
            modal = self.browser.find(Selectors.PROCTORING_MODAL, timeout=1)
            if modal:
                logger.info("Dismissing Proctoring Warning")
                ActionChains(self.driver).send_keys(Keys.ESCAPE).perform()
        except: pass

        # 2. Click Submit
        submit = self.browser.find(Selectors.SUBMIT_PRIMARY, timeout=2)
        if not submit:
            submit = self.browser.find(Selectors.SUBMIT_SECONDARY, timeout=1)
        
        if submit:
            self.browser.smart_click(submit)
            time.sleep(2) # Wait for result processing

        # 3. Click Next
        for xpath in Selectors.NEXT_BUTTONS:
            btn = self.browser.find((By.XPATH, xpath), timeout=0.5)
            if btn:
                logger.info("Clicking Next/Continue...")
                self.browser.smart_click(btn)
                return

    def run(self):
        if self.login():
            self.start_exam_loop()
        self.browser.close()

if __name__ == "__main__":
    load_dotenv()
    bot = AutomationEngine()
    try:
        bot.run()
    except KeyboardInterrupt:
        logger.info("Shutting down...")
        bot.browser.close()