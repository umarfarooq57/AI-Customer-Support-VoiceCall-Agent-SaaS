import asyncio
import asyncpg

async def recreate_database():
    print("Connecting to default postgres database...")
    # Connect to the default 'postgres' database to manage other databases
    conn = await asyncpg.connect(
        "postgresql://postgres:ramU0011!!@127.0.0.1:5432/postgres"
    )
    
    print("Disconnecting active sessions on voiceagent_dev...")
    await conn.execute('''
        SELECT pg_terminate_backend(pg_stat_activity.pid)
        FROM pg_stat_activity
        WHERE pg_stat_activity.datname = 'voiceagent_dev'
          AND pid <> pg_backend_pid();
    ''')
    
    print("Dropping database voiceagent_dev (this removes EVERYTHING)...")
    await conn.execute("DROP DATABASE IF EXISTS voiceagent_dev;")
    
    print("Creating fresh database voiceagent_dev...")
    await conn.execute("CREATE DATABASE voiceagent_dev;")
    
    await conn.close()
    print("Database fully recreated from scratch! ✨")

if __name__ == "__main__":
    asyncio.run(recreate_database())
