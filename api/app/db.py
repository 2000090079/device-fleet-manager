from motor.motor_asyncio import AsyncIOMotorClient

from app.config import settings

_client = AsyncIOMotorClient(settings.mongo_uri)
database = _client[settings.mongo_db_name]

devices_collection = database["devices"]
deployments_collection = database["deployments"]
