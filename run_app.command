#!/bin/bash
# Double-click this file in Finder to start Hecaion (macOS).
cd "$(dirname "$0")" || exit 1

if [ ! -x ".venv/bin/streamlit" ]; then
  echo "First run: creating the Python environment and installing the packages (a few minutes)..."
  python3 -m venv .venv || { echo "Could not create the virtual environment. Please install Python 3.9 or newer."; exit 1; }
  .venv/bin/pip install --upgrade pip
  .venv/bin/pip install -r requirements.txt || exit 1
fi

echo "Opening Hecaion at http://localhost:8501  (close this window to stop the app)"
# open the browser once the server is up (headless mode skips Streamlit's first-run e-mail question)
(sleep 3; open "http://localhost:8501") &
.venv/bin/streamlit run app.py --server.address localhost --server.port 8501 --server.headless true --browser.gatherUsageStats false
