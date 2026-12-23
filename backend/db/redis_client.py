import redis.asyncio as redis

from config.settings import REDIS_URL

redis_client = redis.from_url(REDIS_URL)

