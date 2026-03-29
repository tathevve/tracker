import redis
import time
from dataclasses import dataclass

@dataclass
class PurchaseResult:
    success: bool
    remaining_stock: int
    message: str
    latency_ms: float

class FlashSaleInventory:
    def __init__(self, redis_host='localhost', redis_port=6379):
        self.redis = redis.Redis(
            host=redis_host,
            port=redis_port,
            decode_responses=True,
            connection_pool=redis.BlockingConnectionPool(max_connections=50)
        )
        self.INVENTORY_KEY = "flash_sale:stock"
        self.USER_PURCHASED_PREFIX = "flash_sale:user:"
        self.TOTAL_STOCK = 500

    def init_stock(self):
        """Call once before the flash sale starts."""
        self.redis.set(self.INVENTORY_KEY, self.TOTAL_STOCK)
        print(f"Stock initialized to {self.TOTAL_STOCK}")

    def purchase(self, user_id: str) -> PurchaseResult:
        """
        Atomic purchase using a Lua script.
        This guarantees no overselling and no race conditions.
        """
        start = time.time()
        
        lua = """
        local stock_key = KEYS[1]
        local user_key = KEYS[2]
        
        -- Check if this user already bought
        if redis.call('EXISTS', user_key) == 1 then
            return {-1, redis.call('GET', stock_key) or 0}
        end
        
        -- Decrement stock atomically
        local remaining = redis.call('DECR', stock_key)
        
        if remaining >= 0 then
            -- Success: mark user as purchased (expires in 1 day)
            redis.call('SETEX', user_key, 86400, '1')
            return {1, remaining}
        else
            -- Oversold condition – rollback
            redis.call('INCR', stock_key)
            return {0, redis.call('GET', stock_key) or 0}
        end
        """
        
        script = self.redis.register_script(lua)
        
        try:
            status, remaining = script(
                keys=[self.INVENTORY_KEY, f"{self.USER_PURCHASED_PREFIX}{user_id}"],
                args=[]
            )
            latency = (time.time() - start) * 1000
            
            if status == 1:
                return PurchaseResult(True, int(remaining), "Purchase successful", latency)
            elif status == -1:
                return PurchaseResult(False, int(remaining), "User already bought", latency)
            else:
                return PurchaseResult(False, int(remaining), "Out of stock", latency)
        except Exception as e:
            return PurchaseResult(False, 0, f"Error: {e}", 0)