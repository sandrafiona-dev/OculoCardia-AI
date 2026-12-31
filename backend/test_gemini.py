import google.generativeai as genai
import os

GEMINI_API_KEY = os.getenv("GEMINI_API_KEY")
if not GEMINI_API_KEY:
    raise RuntimeError("GEMINI_API_KEY environment variable is not set.")
genai.configure(api_key=GEMINI_API_KEY)

try:
    print("Listing available models...")
    models = genai.list_models()
    for m in models:
        print(f"Model ID: {m.name}")
except Exception as e:
    print(f"Error listing models: {e}")
