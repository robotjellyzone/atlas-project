"""Manual refresh DAG for the fixed historical Olist public dataset.

Olist is a static historical snapshot, so this DAG is intentionally not scheduled
as a daily streaming ingestion process.
"""
from datetime import datetime

from airflow.operators.bash import BashOperator

from airflow import DAG

with DAG(
    dag_id="atlas_olist_refresh_and_quality",
    start_date=datetime(2026, 1, 1),
    schedule=None,
    catchup=False,
    tags=["atlas", "olist", "data-quality"],
) as dag:
    prepare = BashOperator(task_id="prepare_olist_tables", bash_command="python scripts/prepare_olist.py")
    quality = BashOperator(task_id="validate_olist_data", bash_command="python scripts/validate_olist.py")
    warehouse = BashOperator(task_id="build_duckdb_warehouse", bash_command="python scripts/build_warehouse.py")
    snapshot = BashOperator(task_id="compute_olist_kpis", bash_command="python scripts/check_kpis.py")
    prepare >> quality >> warehouse >> snapshot
