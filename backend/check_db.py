"""Quick script to test PostgreSQL connectivity."""
import asyncio
import asyncpg

async def test_connections():
    # Try common credential combinations
    combos = [
        ("postgres", "postgres"),
        ("postgres", "password"),
        ("postgres", "admin"),
        ("postgres", "12345"),
        ("postgres", "123456"),
        ("postgres", ""),
        ("user", "password"),
    ]
    
    for user, pwd in combos:
        try:
            conn = await asyncpg.connect(
                host="127.0.0.1",
                port=5432,
                user=user,
                password=pwd,
                database="postgres",  # default db
                timeout=3
            )
            print(f"SUCCESS! user={user}, password={pwd}")
            
            # Check if voiceagent_dev database exists
            rows = await conn.fetch("SELECT datname FROM pg_database WHERE datname = 'voiceagent_dev'")
            if rows:
                print("  -> voiceagent_dev database EXISTS")
            else:
                print("  -> voiceagent_dev database DOES NOT EXIST")
            
            # List all databases
            all_dbs = await conn.fetch("SELECT datname FROM pg_database WHERE datistemplate = false")
            print(f"  -> All databases: {[r['datname'] for r in all_dbs]}")
            
            # List roles
            roles = await conn.fetch("SELECT rolname FROM pg_roles WHERE rolcanlogin = true")
            print(f"  -> Login roles: {[r['rolname'] for r in roles]}")
            
            await conn.close()
            return  # Stop after first success
        except Exception as e:
            print(f"FAILED: user={user}, password={pwd} -> {type(e).__name__}: {e}")

asyncio.run(test_connections())
