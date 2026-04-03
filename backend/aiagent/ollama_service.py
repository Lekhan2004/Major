import ollama


class OllamaService:

    def __init__(self, model="mistral"):
        self.model = model

    def get_response(self, prompt: str) -> str:
        try:
            response = ollama.chat(
                model=self.model,
                messages=[
                    {
                        "role": "system",
                        "content": (
                            "You are a precise, rigorous AI assistant. "
                            "Follow ALL instructions in the user message exactly. "
                            "For math problems, never skip arithmetic steps."
                        ),
                    },
                    {
                        "role": "user",
                        "content": prompt,
                    },
                ],
                options={
                    "temperature": 0.1,
                    "num_predict": 2048,
                    "num_gpu": 99,
                    "num_thread": 10,
                },
            )
            return response["message"]["content"]
        except Exception as e:
            print(f"Ollama error (model={self.model}): {e}")
            raise Exception(f"Ollama service error: {str(e)}")

    def generate_embeddings(self, text: str) -> list:
        try:
            response = ollama.embeddings(model=self.model, prompt=text)
            return response["embedding"]
        except Exception as e:
            print(f"Ollama embedding error: {e}")
            raise Exception(f"Ollama embedding error: {str(e)}")
