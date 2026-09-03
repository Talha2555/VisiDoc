import redis

def flush_all_cache():
    r = redis.Redis(host="redis", port=6379, db=0)
    print("=== FLUSHING ENTIRE REDIS CACHE (L1 EXACT + L2 SEMANTIC) ===")
    
    # 1. Drop the semantic_cache index and all its documents
    try:
        r.execute_command("FT.DROPINDEX", "semantic_cache", "DD")
        print("Successfully dropped 'semantic_cache' index and deleted all underlying document entries.")
    except Exception as e:
        print(f"Note on FT.DROPINDEX semantic_cache: {e}")

    # 2. Delete any leftover doc:semantic_cache:* keys
    cursor = 0
    deleted_semantic = 0
    while True:
        cursor, keys = r.scan(cursor=cursor, match="doc:semantic_cache:*", count=100)
        if keys:
            r.delete(*keys)
            deleted_semantic += len(keys)
        if cursor == 0:
            break
    print(f"Scanned and deleted {deleted_semantic} leftover doc:semantic_cache:* keys.")

    # 3. Delete all exact_cache:* keys
    cursor = 0
    deleted_exact = 0
    while True:
        cursor, keys = r.scan(cursor=cursor, match="exact_cache:*", count=100)
        if keys:
            r.delete(*keys)
            deleted_exact += len(keys)
        if cursor == 0:
            break
    print(f"Scanned and deleted {deleted_exact} exact_cache:* keys.")

    # 4. Verify indices and keys
    try:
        indices = r.execute_command("FT._LIST")
        print("Active RediSearch indices:", indices)
    except Exception as e:
        print("FT._LIST error:", e)

    remaining_sem = r.keys("doc:semantic_cache:*")
    remaining_exact = r.keys("exact_cache:*")
    print(f"Remaining doc:semantic_cache:* keys: {len(remaining_sem)}")
    print(f"Remaining exact_cache:* keys: {len(remaining_exact)}")
    print("=== REDIS CACHE FLUSH COMPLETE ===")

if __name__ == "__main__":
    flush_all_cache()
