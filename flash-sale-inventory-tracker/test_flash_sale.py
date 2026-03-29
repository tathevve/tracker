from flash_sale import FlashSaleInventory
import threading
import time

def simulate_user(service, user_id, results):
    result = service.purchase(user_id)
    results.append(result)

def run_concurrent_test():
    service = FlashSaleInventory()
    service.init_stock()
    
    results = []
    threads = []
    start_time = time.time()
    
    for user_id in range(2000):
        t = threading.Thread(target=simulate_user, args=(service, f"user_{user_id}", results))
        threads.append(t)
        t.start()
    
    for t in threads:
        t.join()
    
    elapsed = time.time() - start_time
    
    successes = [r for r in results if r.success]
    failures = [r for r in results if not r.success]
    
    print(f"Total attempts: {len(results)}")
    print(f"Successful purchases: {len(successes)}")
    print(f"Failed purchases: {len(failures)}")
    print(f"Oversold: {500 - len(successes)}")
    print(f"Time taken: {elapsed:.2f} seconds")
    
    final_stock = service.redis.get(service.INVENTORY_KEY)
    print(f"Final stock in Redis: {final_stock}")

if __name__ == "__main__":
    run_concurrent_test()