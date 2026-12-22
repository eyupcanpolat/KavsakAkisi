"""Bağımsız Docker kabul testi. Normal birim testleri servis başlatmaz."""
import argparse
import csv
import json
from pathlib import Path
import subprocess
import time
from urllib.request import Request,urlopen

ROOT=Path(__file__).resolve().parents[1]


def compose(*args,capture=False):
    result=subprocess.run(["docker","compose",*args],cwd=ROOT,check=True,timeout=180,
                          stdout=subprocess.PIPE if capture else None,encoding="utf8")
    return result.stdout


def query(sql):
    return [json.loads(s) for s in compose("exec","-T","clickhouse","clickhouse-client",
            "--query",sql+" FORMAT JSONEachRow",capture=True).splitlines()]


def check(condition, label):
    if not condition:
        raise AssertionError(label)


def verify(folder):
    manifest=json.loads((folder/"manifest.json").read_text())
    expected={}
    for e in manifest["runs"]:
        if e["status"]!="ok":
            continue
        path=folder/e["folder"]
        if (path/"producer.json").exists():
            producer=json.loads((path/"producer.json").read_text())
            expected[producer["run_id"]]=(path,e,producer)
        else:
            from monitoring.history import digest
            check(e["control"] in ("fixed","madqn","qmix","mappo"),e["control"])
            if e["control"]!="fixed":
                policy=json.loads((path/"policy.json").read_text())
                check(policy.get("algorithm","madqn")==e["control"] and
                      policy["model_sha256"]==e["model_sha256"],e["folder"])
            expected["archive-"+digest([folder.name,e["folder"]])[:32]]=(path,e,None)
    check(len(expected)>0,"Deney bulunamadı")
    results=query("SELECT * FROM traffic.results")
    archived={r["run_id"]:r for r in results}
    check(len(archived)==len(results),"Sonuç tekrarı")
    counts=query("SELECT kind,run_id,count() AS n FROM traffic.records FINAL GROUP BY kind,run_id")
    lookup={(r["run_id"],r["kind"]):int(r["n"]) for r in counts}
    verified=query("""SELECT a.run_id AS run_id,a.id AS id,a.plan AS plan,a.sim_s AS sim_s
        FROM traffic.actions a INNER JOIN traffic.decisions d ON a.id=d.id AND a.run_id=d.run_id AND a.plan=d.plan
        INNER JOIN traffic.samples s ON a.run_id=s.run_id AND a.junction_id=s.junction_id AND a.sim_s=s.sim_s
        WHERE s.phase=0 AND s.plan=a.plan""")
    for run,(path,e,producer) in expected.items():
        summary=json.loads((path/"summary.json").read_text())
        result=archived[run]
        check(result["experiment"]==folder.name and int(result["seed"])==e["seed"]
              and result["controller"]==e["control"] and result["scenario"]==e["scenario"],run)
        for field,source in dict(wait_s="mean_waiting_s",duration_s="mean_duration_s",avg_queue="mean_queue_vehicles",
                flow="active_veh_h",velocity="mean_speed_m_s",stops="total_stops",co2="co2_total_kg",
                arrived="arrived",unfinished="unfinished").items():
            check(result[field]==summary[source],(run,field))
        if producer is None:
            check(lookup.get((run,"result"))==1,run)
            continue
        from streaming.schemas import CONFIG
        size=CONFIG["window_seconds"]
        windows=len(CONFIG["approaches"])*((producer["total_steps"]+size-1)//size)
        decisions=windows if e["control"]=="threshold" else 0
        for k,n in dict(raw=producer["raw"],metrics=windows,receipt=decisions,control=decisions,
                        events=producer["events"],action=e["changes"]).items():
            check(lookup.get((run,k),0)==n,(run,k,n))
        if decisions:
            with (path/"control_actions.csv").open(encoding="utf8") as file:
                ids={(r["decision_id"],r["actual_plan"],int(r["applied_s"])) for r in csv.DictReader(file)
                     if r["verified"]=="True"}
            check(ids=={(a["id"],a["plan"],a["sim_s"]) for a in verified if a["run_id"]==run},run)
    print(folder.name,len(expected),"OK",flush=True)


def dashboard_checks():
    """Provision edilmiş sorguları Grafana eklentisinden çalıştır."""
    base = "http://127.0.0.1:3301"
    for uid in ("ka-live","ka-system","ka-compare"):
        with urlopen(base+"/api/dashboards/uid/"+uid,timeout=15) as response:
            board=json.load(response)["dashboard"]
        variables={v["name"]:v["current"]["value"] for v in board["templating"]["list"]}
        for panel in board["panels"]:
            for q in panel.get("targets",[]):
                if "rawSql" not in q:
                    continue
                for name,value in variables.items():
                    q["rawSql"]=q["rawSql"].replace("${"+name+":sqlstring}","'"+str(value).replace("'","''")+"'")
                body=json.dumps({"queries":[q],"from":"now-24h","to":"now"}).encode()
                req=Request(base+"/api/ds/query",data=body,headers={"Content-Type":"application/json"})
                try:
                    with urlopen(req,timeout=30) as response:
                        item=json.load(response)["results"]["A"]
                except Exception as exc:
                    raise RuntimeError((uid,panel["title"],getattr(exc,"read",lambda:b"")()[:500])) from exc
                check(not item.get("error"),item.get("error"))
        print(uid,len(board["panels"]),"OK")


def outage():
    from control.side_test import main
    compose("stop","clickhouse")
    try:
        run = main()["run_id"]
    finally:
        compose("up","-d","--no-deps","--wait","clickhouse")
    deadline=time.monotonic()+100
    while time.monotonic()<deadline:
        rows=query("""SELECT run_id, countIf(kind='raw') AS samples,countIf(kind='receipt') AS receipts,
            countIf(kind='action') AS changes FROM traffic.records FINAL WHERE scenario='side_test'
            GROUP BY run_id ORDER BY max(at_ms) DESC LIMIT 1""")
        if (rows and rows[0]["run_id"]==run and int(rows[0]["samples"])==339
                and int(rows[0]["receipts"])==36 and int(rows[0]["changes"])>=1):
            print("Kesinti sonrası",rows[0])
            return
        time.sleep(3)
    raise TimeoutError("Yazıcı kayıtları tamamlamadı")


if __name__=="__main__":
    parser=argparse.ArgumentParser()
    parser.add_argument("folder",type=Path)
    parser.add_argument("--outage",action="store_true")
    args=parser.parse_args()
    compose("config","-q")
    verify(args.folder)
    if args.outage:
        outage()
        verify(args.folder)
    dashboard_checks()
    for url in ("api/datasources/uid/traffic/health","api/search?type=dash-db"):
        with urlopen("http://127.0.0.1:3301/"+url,timeout=20) as response:
            data=json.load(response)
        if isinstance(data,list):
            check({"ka-live","ka-system","ka-compare"}<={d["uid"] for d in data},url)
        else:
            check(data["status"]=="OK",url)
        print(url,"OK")
