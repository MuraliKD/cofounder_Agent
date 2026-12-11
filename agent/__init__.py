# Load .env before anything imports dapr: the Dapr SDK reads DAPR_GRPC_ENDPOINT / DAPR_API_TOKEN
# (Diagrid Catalyst mode) from the environment at import time.
from pathlib import Path

from dotenv import load_dotenv

load_dotenv(Path(__file__).resolve().parent.parent / ".env")
