import json, sys, glob
sys.argv = ["x"]
exec(open(sys_path := __file__.replace("offline_sig.py", "offline_harness.py")).read().split('if __name__=="__main__":')[0])
out = {}
for f in sorted(glob.glob("tests/theaterbot_questions_[3-9].json")):
    for q in json.load(open(f, encoding="utf-8")):
        nodes, plan, flt = run(q["question"])
        out[str(q["id"])] = [q["question"], [plan and plan["kind"], flt.get("needs_events"), bool(flt.get("lexical")), flt.get("production"), (plan or {}).get("total"), len(nodes)]]
json.dump(out, open(sys.stdout.fileno(), "w", closefd=False), ensure_ascii=False)
