"""Run a converter-emitted Malloy model for each grouping and save one CSV and the generated SQL per query.

    python run_malloy.py MODEL.malloy DATA_DIR SPEC.json OUT_DIR
SPEC.json: {"fact": "store_sales", "metric": "productivity", "groups": {"total": [], "state": [["store", "s_state"]]}}
"""
import asyncio, json, os, sys
import malloy
from malloy.data.duckdb import DuckDbConnection

model_path, data_dir, spec_path, out = (os.path.abspath(x) for x in sys.argv[1:5])
spec = json.load(open(spec_path))
os.makedirs(out, exist_ok=True)
model = open(model_path).read()
for g, cols in spec["groups"].items():
    gb = "; ".join(f"group_by: {d}.{c}" for d, c in cols)
    model += f"query: q_{g} is {spec['fact']} -> {{ {gb + '; ' if gb else ''}aggregate: {spec['metric']} }}\n"


os.chdir(os.path.abspath(data_dir))  # the model names tables by file name, relative to the data directory


async def main():
    with malloy.Runtime() as rt:
        rt.add_connection(DuckDbConnection(home_dir=os.path.abspath(data_dir)))
        rt.load_source(model)
        for g in spec["groups"]:
            sql = await rt.get_sql(named_query=f"q_{g}")
            with open(os.path.join(out, f"{g}.sql"), "w") as f:
                f.write(sql[0] if isinstance(sql, (list, tuple)) else str(sql))
            res = await rt.run(named_query=f"q_{g}")
            res.df().to_csv(os.path.join(out, f"{g}.csv"), index=False)
            print("malloy", g, "ok")

asyncio.run(main())
