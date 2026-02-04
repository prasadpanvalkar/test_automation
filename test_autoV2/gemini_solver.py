import google.generativeai as genai
import os
import time
import json
import re
import requests
import base64
from io import BytesIO
from PIL import Image
from dotenv import load_dotenv
from functools import wraps

class GeminiSolver:
    def __init__(self):
        """Initialize with a pool of models for rotation."""
        load_dotenv()
        api_key = os.getenv('GEMINI_API_KEY')
        if not api_key:
            raise ValueError("GEMINI_API_KEY not found in .env file")
        
        genai.configure(api_key=api_key)
        
        # ROTATION POOL: If one hits a rate limit, we instantly switch to the next.
        # This effectively triples your rate limit.
        self.model_names = [
            "gemini-2.0-flash-exp",   # Primary: Smartest & Fastest
            "gemini-1.5-flash",       # Backup 1: Stable standard
            "gemini-1.5-flash-8b",    # Backup 2: Designed for high-volume (very high rate limits)
            "gemini-2.0-flash-lite-preview-02-05" # Backup 3: New lite model
        ]
        
        self.generation_config = {
            "temperature": 0.1,
            "top_p": 0.95,
            "top_k": 40,
            "max_output_tokens": 8192,
        }
        
        print(f"[AI] Initialized with {len(self.model_names)} models in rotation pool.")

    def _generate_with_rotation(self, content_parts):
        """
        Tries to generate content using the model pool. 
        If Model A fails (429), it instantly tries Model B.
        """
        last_error = None
        
        for model_name in self.model_names:
            try:
                # Instantiate the specific model on the fly
                model = genai.GenerativeModel(
                    model_name, 
                    generation_config=self.generation_config
                )
                
                # Attempt generation
                response = model.generate_content(content_parts)
                return response
                
            except Exception as e:
                error_str = str(e)
                if "429" in error_str or "Quota" in error_str:
                    print(f"[AI] ⚠️ Rate limit on {model_name}. Switching to next model...")
                    continue # Try next model immediately
                elif "404" in error_str:
                    print(f"[AI] ❌ Model {model_name} not found. Removing from pool.")
                    continue
                else:
                    # For other errors (like 500 or safety), likely model specific, so try next
                    print(f"[AI] Error on {model_name}: {e}. Switching...")
                    last_error = e
                    continue
        
        # If we ran out of models
        print("[AI] ❌ ALL models rate limited or failed. Waiting 10s...")
        time.sleep(10)
        raise last_error if last_error else Exception("All models failed")

    def _process_images(self, image_input):
        """Converts image URLs or base64 to PIL Images."""
        processed_images = []
        if not image_input: return []
        if not isinstance(image_input, list): image_input = [image_input]
            
        for img_item in image_input:
            try:
                if img_item.startswith('http'):
                    response = requests.get(img_item, timeout=10)
                    img = Image.open(BytesIO(response.content))
                    processed_images.append(img)
                elif img_item.startswith('data:image'):
                    header, encoded = img_item.split(",", 1)
                    data = base64.b64decode(encoded)
                    img = Image.open(BytesIO(data))
                    processed_images.append(img)
            except: pass 
        return processed_images

    def get_answer(self, question, options, images=None):
        """Solves Multiple Choice Questions."""
        content_parts = [f"""
        Select the correct answer from the options.
        QUESTION: {question}
        OPTIONS: {json.dumps(options)}
        INSTRUCTIONS: Return ONLY a JSON object: {{"answer": "Exact Option Text"}}
        """]
        
        if images:
            content_parts.extend(self._process_images(images))

        try:
            response = self._generate_with_rotation(content_parts)
            
            # Clean markdown formatting (```json ... ```)
            text = response.text.replace('```json', '').replace('```', '').strip()
            
            try:
                result = json.loads(text)
                return self._match_option(result.get("answer", ""), options)
            except json.JSONDecodeError:
                return self._match_option(text, options)
                
        except Exception as e:
            print(f"[AI] Fatal Error: {e}")
            return None

    def get_text_answer(self, question, images=None):
        """Solves Coding/Text Questions."""
        content_parts = [f"""
        QUESTION: {question}
        INSTRUCTIONS: Provide ONLY the direct answer or code. No explanation. No markdown blocks.
        """]
        
        if images:
            content_parts.extend(self._process_images(images))
            
        try:
            response = self._generate_with_rotation(content_parts)
            text = response.text.strip()
            
            # Strip markdown if AI ignored instructions
            if "```" in text:
                match = re.search(r'```(?:\w+)?\n(.*?)```', text, re.DOTALL)
                return match.group(1).strip() if match else text.replace('```', '').strip()
            return text
            
        except Exception as e:
            print(f"[AI] Fatal Error: {e}")
            return None

    def _match_option(self, ai_text, options):
        """Matches AI output to the closest valid option."""
        if not options or not ai_text: return ai_text
        ai_clean = ai_text.lower().strip()
        
        for opt in options:
            if opt.lower().strip() == ai_clean: return opt
        for opt in options:
            if opt.lower().strip() in ai_clean or ai_clean in opt.lower().strip(): return opt
            
        return ai_text

# Alias for compatibility
class AIAnswerSolver(GeminiSolver):
    pass