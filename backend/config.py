"""Application configuration and environment settings."""

import os
from dataclasses import dataclass, field


@dataclass
class AWSConfig:
    region: str = os.getenv("AWS_REGION", "us-east-1")
    bedrock_model_id: str = os.getenv("NOVA_MODEL_ID", "us.amazon.nova-2-lite-v1:0")
    embedding_model_id: str = os.getenv("NOVA_EMBEDDING_MODEL_ID", "amazon.nova-2-multimodal-embeddings-v1:0")
    s3_bucket: str = os.getenv("S3_BUCKET", "drone-mission-copilot")


@dataclass
class SimulatorConfig:
    update_interval: float = 2.0  # seconds between telemetry updates
    lat_range: tuple = (33.4, 33.6)
    lon_range: tuple = (-112.1, -111.9)
    altitude_range: tuple = (100, 500)
    speed_range: tuple = (20, 80)
    battery_drain_rate: float = 0.3  # percent per update


@dataclass
class RiskConfig:
    wind_threshold: float = 30.0  # km/h
    battery_critical: int = 20
    battery_warning: int = 40
    radar_danger_radius: float = 5.0  # km
    comm_range: float = 50.0  # km


@dataclass
class RAGConfig:
    enabled: bool = os.getenv("RAG_ENABLED", "true").lower() == "true"
    top_k: int = int(os.getenv("RAG_TOP_K", "4"))
    max_context_tokens: int = int(os.getenv("RAG_MAX_TOKENS", "2000"))
    chunk_size: int = 500
    chunk_overlap: int = 80


@dataclass
class SecurityConfig:
    api_key: str = os.getenv("API_KEY", "")  # Set via env var to enable auth
    rate_limit_per_minute: int = int(os.getenv("RATE_LIMIT_PER_MINUTE", "60"))
    rate_limit_expensive_per_minute: int = int(os.getenv("RATE_LIMIT_EXPENSIVE_PER_MINUTE", "10"))


@dataclass
class AppConfig:
    aws: AWSConfig = field(default_factory=AWSConfig)
    simulator: SimulatorConfig = field(default_factory=SimulatorConfig)
    risk: RiskConfig = field(default_factory=RiskConfig)
    rag: RAGConfig = field(default_factory=RAGConfig)
    security: SecurityConfig = field(default_factory=SecurityConfig)
    debug: bool = os.getenv("DEBUG", "false").lower() == "true"
    host: str = os.getenv("HOST", "0.0.0.0")
    port: int = int(os.getenv("PORT", "8000"))


config = AppConfig()
