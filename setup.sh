#!/bin/bash

# Remove the sudo apt requirements by installing cmake natively inside Python!
echo "Building Python virtual environment (venv)..."
python3 -m venv venv

echo "Activating venv..."
source venv/bin/activate

echo "Installing CMake natively & extracting requirements..."
# This bypasses the need for the administrator password completely 
pip install cmake
pip install -r requirements.txt

echo "Dependencies built! Starting Flask Server on port 5000..."
python app.py
