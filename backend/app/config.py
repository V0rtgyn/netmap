from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    # Umum
    app_env: str = "development"
    mock_mode: bool = True
    poll_interval: float = 3.0

    # Redis
    redis_url: str = "redis://localhost:6379/0"

    # Path konfigurasi perangkat
    devices_yaml_path: str = "/app/config/devices.yaml"

    # Proxmox VE
    proxmox_host: str = "https://localhost:8006"
    proxmox_token_id: str = ""
    proxmox_token_secret: str = ""
    proxmox_verify_ssl: bool = False


settings = Settings()
