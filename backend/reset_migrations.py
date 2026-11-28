import os
import glob
import subprocess
import shutil

def reset_migrations():
    print("Cleaning up old migrations...")
    versions_dir = os.path.join("alembic", "versions")
    
    # Delete all python files in the versions directory
    for py_file in glob.glob(os.path.join(versions_dir, "*.py")):
        print(f"Deleting {py_file}...")
        os.remove(py_file)
        
    print("Old migrations deleted.")
    
    print("Generating a fresh, single migration from models.py...")
    subprocess.run([
        r".venv\Scripts\python.exe", "-m", "alembic", "revision", 
        "--autogenerate", "-m", "fresh_schema_setup"
    ], check=True)
    
    print("Applying the new migration to the database...")
    subprocess.run([
        r".venv\Scripts\python.exe", "-m", "alembic", "upgrade", "head"
    ], check=True)
    
    print("✅ Database migration completed successfully!")

if __name__ == "__main__":
    reset_migrations()
