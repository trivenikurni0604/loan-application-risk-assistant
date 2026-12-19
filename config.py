
from pathlib import Path

# Project root directory
BASE_DIR = Path(__file__).resolve().parent

# Data directories
DATA_DIR = BASE_DIR / "data"
POLICY_DIR = DATA_DIR / "policies"
APPLICATION_DIR = DATA_DIR / "applications"

# Ollama configuration
OLLAMA_BASE_URL = "http://localhost:11434"

LLM_MODEL = "qwen2.5:3b"
EMBEDDING_MODEL = "nomic-embed-text"

# LLM parameters
TEMPERATURE = 0

# RAG configuration
CHUNK_SIZE = 1000
CHUNK_OVERLAP = 150
TOP_K = 4

# Ensure required directories exist
POLICY_DIR.mkdir(parents=True, exist_ok=True)
APPLICATION_DIR.mkdir(parents=True, exist_ok=True)
