from pydantic_settings import BaseSettings


class Settings(BaseSettings):
    mongo_uri: str = "mongodb://mongodb:27017"
    mongo_db_name: str = "fleet_manager"

    ansible_project_dir: str = "/ansible"
    ansible_inventory: str = "/ansible/inventory/hosts.ini"
    ansible_private_data_dir: str = "/runner"

    class Config:
        env_prefix = "FLEET_"


settings = Settings()
