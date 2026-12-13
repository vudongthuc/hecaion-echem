@echo off
REM Double-click to start Hecaion on Windows.
cd /d "%~dp0"
if not exist ".venv\Scripts\streamlit.exe" (
  echo First run: creating the Python environment and installing the packages...
  python -m venv .venv || (echo Could not create the virtual environment. Please install Python 3.9 or newer. & pause & exit /b 1)
  .venv\Scripts\python -m pip install --upgrade pip
  .venv\Scripts\pip install -r requirements.txt || (pause & exit /b 1)
)
echo Opening Hecaion at http://localhost:8501  (close this window to stop the app)
REM open the browser once the server is up (headless mode skips Streamlit's first-run e-mail question)
start "" /min cmd /c "timeout /t 4 /nobreak >nul & start http://localhost:8501"
.venv\Scripts\streamlit run app.py --server.address localhost --server.port 8501 --server.headless true --browser.gatherUsageStats false
pause
