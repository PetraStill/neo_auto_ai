"""One invocation, with independently repeatable remote verification."""
import argparse
import hashlib
import json
import os
import sys
import time
from datetime import datetime, timezone
from pathlib import Path
from uuid import UUID, uuid4

PROJECT = "hw3-travel-final-verification"
ROOT = Path(__file__).resolve().parent
RUNS = ROOT / "runs"
QUERY = "Перевір правила ETIAS та порахуй бюджет і конвертуй 500 EUR у UAH для Парижа."


def hashes():
    return {str(p.relative_to(ROOT)): hashlib.sha256(p.read_bytes()).hexdigest()
            for pattern in ("*.py", "tests/*.py", "*.sh")
            for p in sorted(ROOT.glob(pattern))}


def save(path, data):
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n")


EVIDENCE = ROOT / "docs" / "evidence"


def metadata_digest(metadata):
    canonical = json.dumps(metadata, ensure_ascii=False, sort_keys=True, separators=(",", ":"))
    return hashlib.sha256(canonical.encode()).hexdigest()


def verify_public(receipt):
    """Check all historical sources, the replacement verifier and both public documents."""
    expected = receipt["metadata"]["sha256"]
    current = hashes()
    manifest = dict((name, digest) for digest, name in
                    (line.split("  ", 1) for line in (EVIDENCE/"public.sha256").read_text().splitlines()))
    if current != manifest:
        raise RuntimeError("Published code changed")
    current["verify_trace.py"] = hashlib.sha256((EVIDENCE/"verify_trace.py.txt").read_bytes()).hexdigest()
    original = "".join(f"{digest}  {name}\n" for name, digest in sorted(expected.items()))
    if current != expected or original != (EVIDENCE/"final.sha256").read_text():
        raise RuntimeError("Historical code mismatch")
    export = json.loads((EVIDENCE/"langsmith_traces.json").read_text())
    if (any(export[k] != receipt[k] for k in ("name","run_id","metadata","redaction","answer"))
            or "project_path" in receipt["metadata"] or export["query"] != QUERY
            or export["trajectory"] != json.loads((EVIDENCE/"trace_steps.json").read_text())["trajectory"]):
        raise RuntimeError("Public evidence mismatch")
    return export


def verify(client, receipt, public=None):
    uid = UUID(receipt["run_id"])
    project = client.read_project(project_name=PROJECT)
    for attempt in range(20):
        try:
            root = client.read_run(uid, load_child_runs=True)
            if root.end_time and root.total_tokens and root.child_runs:
                break
        except Exception:
            if attempt == 19:
                raise
        time.sleep(2)
    else:
        raise RuntimeError("Incomplete trace")
    meta = root.extra["metadata"]
    expected = receipt["metadata"]
    if public is not None:
        full = {k:meta[k] for k in [*expected, "project_path"]}
        if metadata_digest(full) != receipt["redaction"]["original_metadata_sha256"]:
            raise RuntimeError("Original metadata mismatch")
    if not (root.id == root.trace_id == uid and root.parent_run_id is None
            and root.session_id == project.id and project.name == PROJECT
            and root.name == receipt["name"] and root.status == "success"
            and all(meta.get(k) == v for k,v in expected.items())
            and (public is not None or hashes() == expected["sha256"]) and meta["homework"] == 3
            and root.inputs["user_query"] == QUERY
            and root.outputs["final_answer"] == receipt["answer"] and receipt["answer"]):
        raise RuntimeError("Root provenance mismatch")
    nodes = sorted((n for n in root.child_runs if n.parent_run_id == uid), key=lambda n:n.start_time)
    researcher = next(n for n in nodes if n.name == "researcher")
    planner = next(n for n in nodes if n.name == "planner")
    if not (researcher.end_time <= planner.start_time and researcher.outputs["results"]
            and researcher.outputs["results"] == planner.inputs["results"]):
        raise RuntimeError("Handoff mismatch")
    data = dict(id=str(uid),run_id=str(uid),name=root.name,project=project.name,
                project_id=str(project.id),url=client.get_run_url(run=root),
                metadata={k:meta[k] for k in expected},status=root.status,
                start=root.start_time.isoformat(),end=root.end_time.isoformat(),
                seconds=(root.end_time-root.start_time).total_seconds(),
                tokens=root.total_tokens,prompt_tokens=root.prompt_tokens,
                completion_tokens=root.completion_tokens,query=QUERY,
                answer=root.outputs["final_answer"],trajectory=root.outputs["trajectory"],
                handoff=researcher.outputs["results"],
                nodes=[dict(name=n.name,id=str(n.id),seconds=(n.end_time-n.start_time).total_seconds(),
                            tokens=n.total_tokens) for n in nodes])
    if public is None:
        save(RUNS/"langsmith_traces.json",data)
    elif {**data, "redaction":receipt["redaction"]} != public:
        raise RuntimeError("Remote data differs from published evidence")
    print("verified",uid)


def main():
    parser = argparse.ArgumentParser()
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--read-only",action="store_true",help="Verify the published run via LangSmith")
    mode.add_argument("--offline",action="store_true",help="Check published files without network access")
    args = parser.parse_args()
    if args.read_only or args.offline:
        receipt = json.loads((EVIDENCE/"receipt.json").read_text())
        public = verify_public(receipt)
        if args.offline:
            print("Local integrity only", receipt["run_id"])
            return
    os.environ.update(LANGSMITH_PROJECT=PROJECT,LANGSMITH_TRACING="true")
    from .config import load_settings
    load_settings()
    from langsmith import Client
    client = Client()
    if args.read_only:
        verify(client,receipt,public)
        return
    RUNS.mkdir(exist_ok=True)
    path = RUNS/"receipt.json"
    if not args.read_only:
        from . import mas_langgraph as graph
        from langchain_core.tracers.langchain import wait_for_all_tracers
        if Path(graph.__file__).resolve() != ROOT/"mas_langgraph.py":
            raise RuntimeError("Wrong module")
        uid = uuid4()
        name = f"HW3-travel-{datetime.now(timezone.utc):%Y%m%dT%H%M%SZ}-{uid.hex[:10]}"
        metadata = dict(homework=3,project_directory=ROOT.name,sha256=hashes(),
                        model=os.getenv("LLM_MODEL","gpt-5.2"),python=sys.version.split()[0])
        receipt = dict(run_id=str(uid),name=name,metadata=metadata)
        save(path, receipt)
        print(name,uid,flush=True)
        state = graph.compile_app().invoke(graph._state_defaults(QUERY,str(uid)),
            config=dict(run_id=uid,run_name=name,metadata=metadata,configurable=dict(thread_id=str(uid))))
        receipt["answer"] = state["final_answer"]
        save(path,receipt)
        wait_for_all_tracers()
    verify(client,json.loads(path.read_text()))


if __name__ == "__main__":
    main()
