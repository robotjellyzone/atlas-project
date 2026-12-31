.PHONY: install prepare quality warehouse api ui mcp adk test eval lint
install:
	python -m pip install -e ".[dev,agents,mcp,observability]"
prepare:
	python scripts/prepare_olist.py
quality:
	python scripts/validate_olist.py
warehouse:
	python scripts/build_warehouse.py
api:
	uvicorn atlas.api.main:app --reload --host 0.0.0.0 --port 8000
ui:
	streamlit run dashboard/app.py
mcp:
	python -m atlas.mcp.server
adk:
	adk web atlas_adk --port 8002
test:
	pytest -q
eval:
	python scripts/run_evaluation.py
lint:
	ruff check .
