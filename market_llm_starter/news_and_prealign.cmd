@echo off
set "PROJ=D:\market_llm_starter"
set "PY=%PROJ%\.venv\Scripts\python.exe"
set "LOG=%PROJ%\logs\news_prealign.log"
pushd "%PROJ%"
"%PY%" -c "from src.news_fetcher import fetch_news_for_universe; import json; from src.config import Config; print(fetch_news_for_universe(Config().symbols, lookback_hours=12))" >> "%LOG%" 2>&1
popd