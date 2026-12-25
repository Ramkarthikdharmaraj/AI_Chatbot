import os
from types import SimpleNamespace

os.environ.setdefault("GEMINI_API_KEY", "test-only")
os.environ.setdefault("JWT_SECRET", "t" * 48)
os.environ.setdefault("DATABASE_URL", "sqlite://")

from app.config import Settings
from app.services.gemini import GeminiProvider


def test_gemini_chat_and_embeddings_use_distinct_models():
    settings = Settings(gemini_api_key="test-only", jwt_secret="t" * 48,
                        gemini_model="chat-model", gemini_embedding_model="vector-model")
    provider = GeminiProvider(settings)
    calls = []
    def embed(**kwargs):
        calls.append(kwargs)
        return SimpleNamespace(embeddings=[SimpleNamespace(values=[0.0, 1.0])])
    def generate(**kwargs):
        calls.append(kwargs)
        return SimpleNamespace(text='{"answer":"Grounded","supported":true,"chunk_ids":[7]}',
                               usage_metadata=SimpleNamespace(prompt_token_count=12, candidates_token_count=4))
    provider.client = SimpleNamespace(models=SimpleNamespace(embed_content=embed, generate_content=generate))
    assert provider.embed(["text"]) == [[0.0, 1.0]]
    answer = provider.answer("question", "[7] excerpt")
    assert answer.chunk_ids == [7]
    assert (answer.input_tokens, answer.output_tokens) == (12, 4)
    assert calls[0]["model"] == "vector-model"
    assert calls[1]["model"] == "chat-model"
    assert "Answer only" in calls[1]["config"]["system_instruction"]
    assert "[7] excerpt" in calls[1]["contents"]

