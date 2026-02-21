"""
Application configuration — loaded from environment variables.
Databricks Apps inject workspace context automatically.
"""

from functools import lru_cache
from pydantic_settings import BaseSettings


class Settings(BaseSettings):
    """App settings sourced from env vars / Databricks App config."""

    # Databricks
    databricks_host: str = ""
    databricks_token: str = ""  # Managed identity preferred
    sql_warehouse_id: str = ""
    sql_warehouse_http_path: str = ""

    # Unity Catalog
    uc_catalog: str = "governance"
    uc_schema: str = "data_contracts"
    uc_quarantine_schema: str = "quarantine"

    # Azure Key Vault
    key_vault_url: str = ""

    # ADO integration
    ado_org_url: str = ""  # e.g. https://dev.azure.com/org
    ado_pat_secret_name: str = "ado-service-principal-pat"
    ado_webhook_secret_name: str = "ado-webhook-shared-secret"

    # Entra ID / Graph
    entra_tenant_id: str = ""
    entra_client_id: str = ""
    entra_client_secret_name: str = "entra-reader-client-secret"
    admin_group_id: str = ""
    auditor_group_id: str = ""

    # LLM
    llm_endpoint_name: str = ""  # Databricks Model Serving endpoint
    llm_model_id: str = "databricks-dbrx-instruct"
    llm_max_tokens: int = 4096
    llm_temperature: float = 0.2

    # App
    app_url: str = ""  # External URL for links in notifications
    debug: bool = False
    log_level: str = "INFO"

    # Rate limits
    rate_limit_standard: int = 100  # per min per user
    rate_limit_llm: int = 10
    rate_limit_dq_trigger: int = 5

    class Config:
        env_file = ".env"
        env_file_encoding = "utf-8"


@lru_cache()
def get_settings() -> Settings:
    return Settings()
