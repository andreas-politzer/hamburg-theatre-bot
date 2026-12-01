import json
import os
import urllib.request

from dotenv import load_dotenv
from llama_index.embeddings.huggingface import HuggingFaceEmbedding
from llama_index.llms.anthropic import Anthropic

from src.config import (
    EMBEDDING_CACHE_PATH,
    EMBEDDING_MAX_LENGTH,
    EMBEDDING_MODEL_NAME,
    LLM_BACKEND,
    LLM_EFFORT,
    LLM_MAX_NEW_TOKENS,
    LLM_MODEL,
    LOCAL_LLM_API_BASE,
    LOCAL_LLM_CONTEXT,
    LOCAL_LLM_MAX_NEW_TOKENS,
)

# Load environment variables from the .env file
load_dotenv()


def _local_model_id() -> str:
    """Fragt den laufenden llama-server, welches Modell er gerade bedient."""

    with urllib.request.urlopen(f"{LOCAL_LLM_API_BASE}/models", timeout=5) as response:
        return json.load(response)["data"][0]["id"]


def active_llm_name() -> str:
    """Name des aktiven Modells (fuer Ergebnisdateien, dateinamentauglich)."""

    if LLM_BACKEND == "local":
        return _local_model_id().replace("/", "_").replace(":", "_")
    return LLM_MODEL


def initialise_llm(backend: str | None = None, context_window: int | None = None):
    """Initialises the LLM (Anthropic API or local llama-server). Without arguments the config decides."""

    if (backend or LLM_BACKEND) == "local":
        # Import erst hier, damit der Haiku-Weg das Paket nicht braucht
        from llama_index.llms.openai_like import OpenAILike

        return OpenAILike(
            model=_local_model_id(),
            api_base=LOCAL_LLM_API_BASE,
            api_key="none",
            is_chat_model=True,
            context_window=context_window or LOCAL_LLM_CONTEXT,
            max_tokens=LOCAL_LLM_MAX_NEW_TOKENS,
            temperature=0.1,
            timeout=900.0,  # lange Listen brauchen auf dem Mac mehr als die 60 s des Standard-Clients
            max_retries=0,
        )

    api_key: str | None = os.getenv("ANTHROPIC_API_KEY")

    if not api_key:
        raise ValueError(
            "ANTHROPIC_API_KEY not found. Make sure it's set in your .env file.",
        )

    return Anthropic(
        api_key=api_key,
        model=LLM_MODEL,
        # Claude's thinking counts towards this limit as well as its answer
        max_tokens=LLM_MAX_NEW_TOKENS,
        # How thoroughly Claude works on a request (see the challenges)
        additional_kwargs={"output_config": {"effort": LLM_EFFORT}},
    )


def get_embedding_model() -> HuggingFaceEmbedding:
    """Loads the embedding model (downloaded once, then cached locally)."""

    EMBEDDING_CACHE_PATH.mkdir(parents=True, exist_ok=True)
    return HuggingFaceEmbedding(
        model_name=EMBEDDING_MODEL_NAME,
        cache_folder=str(EMBEDDING_CACHE_PATH),
        max_length=EMBEDDING_MAX_LENGTH,
    )
