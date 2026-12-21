from pydantic import SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict
from typing import Optional

class Settings(BaseSettings):
    ENVIRONMENT: str = "development"
    
    # Database
    DATABASE_URL: str = "sqlite+aiosqlite:///./database/fin_analytics.db"
    
    # Security
    JWT_SECRET: str
    JWT_EXPIRE_MINUTES: int = 60
    
    # Integrations
    PIERRE_API_KEY: Optional[str] = None
    BRAPI_API_KEY: Optional[SecretStr] = None
    # Explicit personal-local opt-in; certificates live outside the financial DB.
    LOCAL_LEDGER_ENABLED: bool = False
    LOCAL_LEDGER_CERTIFICATE_FILE: Optional[str] = None
    LOCAL_LEDGER_HEALTH_CERTIFICATE_FILE: Optional[str] = None
    LOCAL_LEDGER_HEALTH_ISSUANCE_ENABLED: bool = False
    LOCAL_LEDGER_INSTALLATION_FILE: Optional[str] = None
    WEALTH_SCOPE_CERTIFICATE_FILE: Optional[str] = None
    WEALTH_SCOPE_INSTALLATION_FILE: Optional[str] = None
    WEALTH_SCOPE_ENABLED: bool = False
    PLANNING_HEALTH_READ_ONLY_ENABLED: bool = False
    GEMINI_API_KEY: Optional[str] = None
    OPENAI_API_KEY: Optional[str] = None
    MYPROFIT_USERNAME: Optional[str] = None
    MYPROFIT_PASSWORD: Optional[str] = None
    YFINANCE_ENABLED: bool = True
    # Explicit development-only fake explanation; never enables a real model.
    PLANNING_EXPLANATION_DEMO_ENABLED: bool = False
    PLANNING_GEMINI_LAB_ENABLED: bool = False
    PLANNING_COMPARISON_DEMO_ENABLED: bool = False
    PLANNING_GEMINI_LAB_PRIVATE_FILE: Optional[str] = None
    # Explicit local-only Ollama diagnostic configuration; execution stays suspended by default.
    OLLAMA_LOCAL_ENDPOINT: str = "http://127.0.0.1:11434"
    OLLAMA_EXECUTION_ENABLED: bool = False
    # Dedicated operational AI audit storage & R4 server gate (remain unprovisioned/closed by default).
    AI_OPERATIONAL_AUDIT_DIR: Optional[str] = None
    AI_OPERATIONAL_AUDIT_CONFIG_FILE: Optional[str] = None
    AI_R4_GATE_OPEN: bool = False

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
        case_sensitive=True
    )

settings = Settings()
