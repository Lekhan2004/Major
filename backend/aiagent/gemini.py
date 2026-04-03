import os
import google.generativeai as genai

class GeminiService:
    def __init__(self):
        # 1 apikey
        api_key = os.getenv("GEMINI_API_KEY")
        if not api_key:
            raise ValueError("GEMINI_API_KEY not found in environment variables")

        # 2 conifigure
        genai.configure(api_key=api_key)

        # 3 gemini flash 2.5 model
        self.model_name = "gemini-2.5-flash"
        self.model = genai.GenerativeModel(self.model_name)

    def get_response(self, user_message: str) -> str:
        try:
            # 4 generate content
            response = self.model.generate_content(user_message)
            
            # 5 text extraction
            if response and response.text:
                return response.text.strip()
            return "Error: Model returned an empty response (possibly filtered)."
            
        except Exception as e:
           
            return f"Error communicating with Gemini: {str(e)}"

#quick test
if __name__ == "__main__":
    service = GeminiService()
    print(service.get_response("Say hello in one short sentence."))