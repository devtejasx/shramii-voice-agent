"""One place that creates the models. Everything runs on this computer through Ollama, with no API key."""
import os

from dotenv import load_dotenv
from langchain_ollama import ChatOllama, OllamaEmbeddings

load_dotenv()


def chat_model() -> ChatOllama:
    return ChatOllama(
        model=os.getenv("CHAT_MODEL", "qwen2.5:7b"),
        base_url=os.getenv("OLLAMA_URL", "http://localhost:11434"),
        temperature=0,
        num_ctx=4096,
        num_predict=400,
        keep_alive="30m",
        client_kwargs={"timeout": float(os.getenv("MODEL_TIMEOUT", "180"))},
    )


def embedding_model() -> OllamaEmbeddings:
    return OllamaEmbeddings(
        model=os.getenv("EMBED_MODEL", "all-minilm"),
        base_url=os.getenv("OLLAMA_URL", "http://localhost:11434"),
    )
