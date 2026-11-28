import asyncio
import asyncpg

async def reset_database():
    print("Connecting to database...")
    conn = await asyncpg.connect(
        "postgresql://postgres:ramU0011!!@127.0.0.1:5432/voiceagent_dev"
    )
    
    print("Dropping public schema...")
    await conn.execute("DROP SCHEMA public CASCADE;")
    
    print("Recreating public schema...")
    await conn.execute("CREATE SCHEMA public;")
    
    print("Granting permissions...")
    await conn.execute("GRANT ALL ON SCHEMA public TO postgres;")
    await conn.execute("GRANT ALL ON SCHEMA public TO public;")
    
    await conn.close()
    print("Database reset successfully! ✨")

if __name__ == "__main__":
    asyncio.run(reset_database())
