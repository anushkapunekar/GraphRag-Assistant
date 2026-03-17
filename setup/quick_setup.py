"""
Quick setup script for lightweight GraphRAG Assistant
"""
import os
import sys
import subprocess
import json

def run_command(command, description):
    """Run a command and handle errors"""
    print(f"\n🔄 {description}...")
    try:
        result = subprocess.run(command, shell=True, check=True, capture_output=True, text=True)
        print(f"✅ {description} completed successfully")
        return result.stdout
    except subprocess.CalledProcessError as e:
        print(f"❌ {description} failed: {e}")
        print(f"Error output: {e.stderr}")
        return None

def check_python():
    """Check Python version"""
    print("🐍 Checking Python version...")
    version = sys.version_info
    if version.major >= 3 and version.minor >= 8:
        print(f"✅ Python {version.major}.{version.minor}.{version.micro} found")
        return True
    else:
        print("❌ Python 3.8+ required")
        return False

def setup_python_env():
    """Setup Python virtual environment"""
    print("\n🐍 Setting up Python environment...")
    
    # Create virtual environment
    if not os.path.exists("venv"):
        run_command("python -m venv venv", "Creating virtual environment")
    else:
        print("✅ Virtual environment already exists")
    
    # Activate and install dependencies
    if os.name == 'nt':  # Windows
        activate_cmd = "venv\\Scripts\\activate && "
    else:  # Unix
        activate_cmd = "source venv/bin/activate && "
    
    # Install basic requirements
    requirements = [
        "fastapi==0.104.1",
        "uvicorn[standard]==0.24.0",
        "aiohttp==3.9.1",
        "sentence-transformers==2.2.2",
        "spacy==3.7.2",
        "numpy==1.24.3",
        "pydantic==2.5.0"
    ]
    
    for req in requirements:
        run_command(f"{activate_cmd} pip install {req}", f"Installing {req}")
    
    # Download spaCy model
    run_command(f"{activate_cmd} python -m spacy download en_core_web_sm", "Downloading spaCy model")

def setup_nodejs():
    """Setup Node.js environment"""
    print("\n📦 Setting up Node.js environment...")
    
    # Check if Node.js is installed
    node_check = run_command("node --version", "Checking Node.js")
    if not node_check:
        print("❌ Node.js not found. Please install Node.js from https://nodejs.org/")
        return False
    
    print(f"✅ Node.js {node_check.strip()} found")
    
    # Install frontend dependencies
    os.chdir("frontend")
    run_command("npm install", "Installing frontend dependencies")
    os.chdir("..")
    
    return True

def create_env_file():
    """Create environment file"""
    print("\n📝 Creating environment configuration...")
    
    env_content = """# Lightweight Configuration
USE_SQLITE=true
USE_ONLINE_LLM=true

# Choose your LLM provider (uncomment one):
LLM_PROVIDER=groq
# LLM_PROVIDER=openai
# LLM_PROVIDER=huggingface

# API Keys (get these from the respective providers):
# Groq (free tier available): https://console.groq.com/
GROQ_API_KEY=your_groq_api_key_here

# OpenAI (paid): https://platform.openai.com/
# OPENAI_API_KEY=your_openai_api_key_here

# HuggingFace (free): https://huggingface.co/settings/tokens
# HUGGINGFACE_API_KEY=your_huggingface_api_key_here
"""
    
    with open(".env", "w") as f:
        f.write(env_content)
    
    print("✅ Environment file created")
    print("📝 Please edit .env file and add your API key")

def create_startup_script():
    """Create startup script"""
    print("\n🚀 Creating startup script...")
    
    if os.name == 'nt':  # Windows
        script_content = """@echo off
echo Starting GraphRAG Assistant (Lightweight)...

echo Starting backend...
cd backend
..\\venv\\Scripts\\activate
python app/lightweight_main.py

pause
"""
        script_name = "start_lightweight.bat"
    else:  # Unix
        script_content = """#!/bin/bash
echo "Starting GraphRAG Assistant (Lightweight)..."

echo "Starting backend..."
cd backend
source ../venv/bin/activate
python app/lightweight_main.py
"""
        script_name = "start_lightweight.sh"
    
    with open(script_name, "w") as f:
        f.write(script_content)
    
    if os.name != 'nt':
        os.chmod(script_name, 0o755)
    
    print(f"✅ Startup script created: {script_name}")

def main():
    """Main setup function"""
    print("🚀 GraphRAG Assistant - Lightweight Setup")
    print("=" * 50)
    
    # Change to project directory
    os.chdir(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
    
    # Check prerequisites
    if not check_python():
        return False
    
    # Setup Python environment
    setup_python_env()
    
    # Setup Node.js (optional for frontend)
    if not setup_nodejs():
        print("⚠️  Frontend setup skipped. You can still use the API directly.")
    
    # Create configuration files
    create_env_file()
    create_startup_script()
    
    print("\n" + "=" * 50)
    print("🎉 Setup completed!")
    print("\n📋 Next steps:")
    print("1. Edit .env file and add your API key")
    print("2. Run the startup script:")
    if os.name == 'nt':
        print("   start_lightweight.bat")
    else:
        print("   ./start_lightweight.sh")
    print("3. Open http://localhost:8000 in your browser")
    print("4. Click 'Ingest Documents' to process the sample data")
    print("5. Start asking questions!")
    
    print("\n📊 Space usage:")
    print("- Python packages: ~500MB")
    print("- Node.js packages: ~200MB")
    print("- Data: ~50MB")
    print("- Total: ~750MB")
    
    print("\n💡 Tips:")
    print("- Use Groq for free, fast LLM access")
    print("- The system uses SQLite instead of Neo4j to save space")
    print("- Documents are stored in data/documents/")
    print("- API documentation: http://localhost:8000/docs")

if __name__ == "__main__":
    main()
