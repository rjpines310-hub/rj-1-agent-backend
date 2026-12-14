from pathlib import Path
from pydantic_settings import BaseSettings, SettingsConfigDict

class Settings(BaseSettings):
    anthropic_api_key: str
    rj1_model: str = "claude-sonnet-5-5"
    rj1_workspace: str = "./workspace"
    rj1_max_steps: int = 8
    rj1_max_file_bytes: int = 200_000
    rj1_max_read_bytes: int = 30_000
    rj1_max_command_seconds: int = 30
    rj1_allowed_commands: str = "python,pytest,php,node,npm,git"
    rj1_api_token: str = ""

    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    @property
    def workspace(self) -> Path:
        path = Path(self.rj1_workspace).expanduser().resolve()
        path.mkdir(parents=True, exist_ok=True)
        return path

    @property
    def allowed_commands(self) -> set[str]:
        return {x.strip().lower() for x in self.rj1_allowed_commands.split(",") if x.strip()}

settings = Settings()
