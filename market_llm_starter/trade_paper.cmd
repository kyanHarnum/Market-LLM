@echo off
set "PROJ=D:\market_llm_starter"
set "PY=%PROJ%\.venv\Scripts\python.exe"
set "LOG=%PROJ%\logs\paper_trade.log"
pushd "%PROJ%"
"%PY%" -m src.main_paper >> "%LOG%" 2>&1
popd
