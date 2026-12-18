"""Настоящий старый REST→gRPC клиент: заглушки без exclude_ids, отдельный процесс."""
import sys
from pathlib import Path
import uvicorn
import recommendations_pb2

assert "exclude_ids" not in recommendations_pb2.RecommendationRequest.DESCRIPTOR.fields_by_name
sys.path.insert(1, str(Path(__file__).resolve().parents[1] / "microservices/marketplace"))

if __name__ == "__main__":
    uvicorn.run("marketplace:app", host="127.0.0.1", port=int(sys.argv[1]))
