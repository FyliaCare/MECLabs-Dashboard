@echo off
REM Activate virtual environment if exists
IF EXIST .venv\Scripts\activate.bat (
    call .venv\Scripts\activate.bat
)
REM Run Streamlit app
streamlit run app.py
pause
