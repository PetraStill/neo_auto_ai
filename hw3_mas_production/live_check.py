"""One real model query against an isolated test store."""
from pathlib import Path
from tempfile import TemporaryDirectory
from uuid import uuid4
import json
from . import booking_store as store
from .mas_langgraph import compile_app, _run_query, RUNS_DIR


def main():
    previous = store.BOOKINGS_FILE
    with TemporaryDirectory() as tmp:
        store.BOOKINGS_FILE = Path(tmp)/"test.json"
        try:
            app = compile_app()
            tid = uuid4().hex
            query = "Забронюй готель у Парижі на 2027-05-10/2027-05-12 за 150 USD."
            state = _run_query(app,query,tid)
            assert state["__interrupt__"] and not store.list_bookings()
            args = state["__interrupt__"][0].value["args"]
            assert args == dict(hotel="Hotel Lumiere",dates="2027-05-10/2027-05-12",total_cost=150,currency="USD")
            result = _run_query(app,"",tid,{"action":"approve"})
            [row] = store.list_bookings()
            assert all(row[k] == v for k,v in args.items())
            assert row["id"]=="BK-0001" and row["id"] in result["final_answer"] and row["status"]=="confirmed"
            out = dict(query=query,mode="OpenAI + scripted approval",record=row,trajectory=result["trajectory"])
            (RUNS_DIR/"live_booking.json").write_text(json.dumps(out,ensure_ascii=False,indent=2))
        finally:
            store.BOOKINGS_FILE = previous


if __name__=="__main__":
    main()
