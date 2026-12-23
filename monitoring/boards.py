"""Grafana'nın yerleşik panellerinden dosya provisioning için JSON üretir."""
import json
import sys
import re

if __package__:
    from .snapshots import live_sql, system_sql
else:
    from snapshots import live_sql, system_sql
from pathlib import Path

DS = dict(type="grafana-clickhouse-datasource",uid="traffic")
NAV = [("live","Canlı trafik merkezi"),("compare","Deney karşılaştırması"),("system","Sistem performansı")]
BLUE = "#73B8FF"
GREEN = "#53D9A1"
AMBER = "#FFBE55"
RED = "#FF717B"
PURPLE = "#AC9BFF"
TABLE_COLORS = {"Sabit":BLUE,"Eşik":GREEN,"Yöntem":GREEN,"MADQN":PURPLE,"QMIX":AMBER,"MAPPO":GREEN,"Spark¹":BLUE,"Uçtan uca":PURPLE}
COLORS = {"K1":BLUE,"K2":PURPLE,"K3":"#58D2DB",**TABLE_COLORS}
METHOD_COLORS = {key:TABLE_COLORS[key] for key in ("Sabit","Eşik","MADQN","QMIX","MAPPO")}
METHOD_COLORS["MAPPO"] = RED


def query(sql):
    sql = re.sub(r"\bAS (\w+)",lambda m:"AS `"+m[1]+"`",sql)
    return dict(datasource=DS,editorType="sql",queryType="sql",rawSql=sql,format=1,refId="A")


def variable(name,label,sql,default,caption=None):
    return dict(type="query",name=name,label=label,datasource=DS,refresh=1,
                definition=sql,query=query(sql),options=[],multi=False,includeAll=False,
                current=dict(text=caption or default,value=default,selected=True))


def board(index,variables):
    uid,title = NAV[index]
    return dict(uid="ka-"+uid,title=title,tags=["Kavşak Akışı"],schemaVersion=41,
        timezone="Europe/Istanbul",editable=False,refresh="5s" if index!=1 else "",
        timepicker=dict(hidden=True),time=dict(**{"from":"now-24h","to":"now"}),
        links=[dict(type="link",title=t,url="/d/ka-"+k,keepTime=False,includeVars=True)
               for k,t in NAV if k!=uid],panels=[],templating=dict(list=variables))


def override(field,**props):
    return dict(matcher=dict(id="byName",options=field),
                properties=[dict(id=k,value=v) for k,v in props.items()])


def mapping(values):
    return [dict(type="value",options={k:dict(text=k,color=c,index=i)
                                      for i,(k,c) in enumerate(values.items())})]


def panel(b,title,sql,pos,kind="table",color=BLUE,unit="none",values=None,desc="",widths=None):
    x,y,w,h=pos
    defaults=dict(color=dict(mode="fixed",fixedColor=color),unit=unit,decimals=0 if kind=="stat" else 1,noValue="—")
    overrides=[]
    options={}
    if kind=="stat":
        options=dict(colorMode="value",graphMode="none",textMode="value",justifyMode="center",
                     reduceOptions=dict(calcs=["lastNotNull"],fields="/.*/",values=False),
                     text=dict(valueSize=24),wideLayout=True)
        if values:
            defaults["mappings"]=mapping(values)
    if kind=="table":
        options=dict(showHeader=True,cellHeight="sm",footer=dict(show=False))
        defaults["custom"]=dict(align="auto",cellOptions=dict(type="auto"),minWidth=48)
        defaults.pop("unit")
        defaults.pop("decimals")
        for field in ("Bekleme sn","Hız km/sa","Doluluk %","Seyahat sn","Araç/sa","km/sa","Karar ms","Ortalama","P95","Min. iletim ms"):
            overrides.append(override(field,decimals=1))
        for field,width in (widths or {}).items():
            overrides.append(override(field,**{"custom.width":width}))
        method_colors = TABLE_COLORS | METHOD_COLORS if b["uid"]=="ka-compare" else TABLE_COLORS
        for field,colors in (("Yöntem",method_colors),
                             ("Yoğunluk",LEVELS),("Durum",STATES),("Sonuç",{"Başarılı":GREEN,"Başarısız":RED})):
            overrides.append(override(field,mappings=mapping(colors),**{"color":dict(mode="thresholds"),
                "custom.cellOptions":dict(type="color-text")}))
    if kind=="barchart":
        defaults.update(custom=dict(fillOpacity=88,lineWidth=0,axisPlacement="left",axisColorMode="text"))
        options=dict(orientation="vertical",showValue="never",groupWidth=0.82,barWidth=0.94,
            stacking="none",legend=dict(showLegend=True,placement="bottom",displayMode="list"),
            tooltip=dict(mode="multi",sort="desc"),xTickLabelRotation=-35 if "simülasyon sn" in title else 0,xTickLabelMaxLength=12)
        overrides.extend(override(k,color=dict(mode="fixed",fixedColor=v)) for k,v in (COLORS | METHOD_COLORS).items())
    b["panels"].append(dict(id=len(b["panels"])+1,title=title,type=kind,description=desc,
        gridPos=dict(x=x,y=y,w=w,h=h),datasource=DS,targets=[query(sql)],options=options,
        fieldConfig=dict(defaults=defaults,overrides=overrides)))


LEVELS={"Düşük":GREEN,"Orta":AMBER,"Yüksek":RED,"Bekleniyor":BLUE}
STATES={"Erişilebilir":GREEN,"Son kayıt":BLUE,"Akış var":GREEN,"Canlı":GREEN,"Tamamlandı":BLUE,"Kesildi":RED,"Gecikmiş":AMBER,"Saat farkı":AMBER}
RUNVAR = variable("run","Koşu","""SELECT 'latest' AS __value,'Son koşu' AS __text UNION ALL
SELECT run_id,concat(scenario,' · ',controller,' · ',toString(seed),' · ',left(run_id,8))
FROM (SELECT * FROM traffic.runs ORDER BY started DESC)""","latest","Son koşu")
METHOD = "transform(controller,['fixed','threshold','madqn','qmix','mappo'],['Sabit','Eşik','MADQN','QMIX','MAPPO'],controller)"
def shared(b, title, pos, fields, scope="summary", kind="table", colors=None, widths=None, desc=""):
    """Grafana Dashboard kaynağı ilk panelin dönüştürülmemiş yanıtını paylaşır."""
    source = not b["panels"]
    sql = (live_sql if b["uid"]=="ka-live" else system_sql)() if source else ""
    panel(b,title,sql,pos,kind,values=colors,desc=desc,widths=widths)
    p = b["panels"][-1]
    if not source:
        p["datasource"] = dict(type="datasource",uid="-- Dashboard --")
        p["targets"] = [dict(panelId=1,refId="A",withTransforms=False)]
    names = fields.split(",")
    p["transformations"] = [
        dict(id="filterByValue",options=dict(type="include",match="all",filters=[
            dict(fieldName="scope",config=dict(id="equal",options=dict(value=scope)))])),
        dict(id="organize",options=dict(includeByName={k:True for k in names},
             indexByName={k:i for i,k in enumerate(names)}))]
    if kind=="xychart":
        p["pluginVersion"] = "11.1.0"  # Eski XY şemasına otomatik dönüşümü engelle.
        p["options"] = dict(mapping="auto",series=[{}],
            legend=dict(showLegend=True,displayMode="list",placement="bottom"),
            tooltip=dict(mode="multi",sort="desc"))
        cfg=p["fieldConfig"]
        cfg["defaults"].update(custom=dict(show="lines",lineWidth=2,pointSize=dict(fixed=4),
                                           axisPlacement="auto"),min=0)
        for k in names[1:]:
            label = k[1:] if k.startswith(("QK","WK")) else k
            cfg["overrides"].append(override(k,displayName=label,
                color=dict(mode="fixed",fixedColor=COLORS.get(label,BLUE))))


def live():
    b=board(0,[RUNVAR])
    for i,(title,field) in enumerate([("Akış durumu","Durum"),("Senaryo · yöntem · tohum · koşu","Kimlik"),
            ("Simülasyon · sn","Simülasyon"),("Son ölçümün yaşı","Güncellik")]):
        shared(b,title,(i*6,0,6,3),field,kind="stat",colors=STATES)
    b["panels"][1]["options"]["text"]["valueSize"]=19
    for i,name in enumerate(["Newtonstraße","Groß-Berliner Damm","Am Studio"]):
        shared(b,f"K{i+1}  /  {name}",(9+i*5,3,5,4),f"DK{i+1}",kind="stat",colors=LEVELS,
               desc="Son kararın yoğunluğu. Sabit kontrolde son Spark penceresinin anlık sınıfı.")
    shared(b,"TraCI   /   bekleme sn · hız km/sa · doluluk %",(9,7,15,6),
           "Kod,Plan,Faz,Hareket,Araç,Kuyruk,Bekleme,Hız,Doluluk","junction",
           widths={"Kod":53,"Faz":50,"Hareket":151,"Araç":53,"Kuyruk":70},
           desc="Bekleme araç başına anlık ortalama. Araç yoksa bekleme ve hız tanımsızdır.")
    for i,(name,prefix) in enumerate([("Kuyruk · araç","Q"),("Bekleme · sn/araç","W")]):
        shared(b,name+"   /   simülasyon sn",(12*i,13,12,8),
               "Sn,"+",".join(prefix+j for j in ("K1","K2","K3")),"curve","xychart",
               desc="10 saniyelik ortalamalar. Bekleme araç gözlemiyle ağırlıklıdır. Son grup tamamlanmamış olabilir.")
    shared(b,"Karar akışı   /   eşik kontrolü",(0,21,15,8),
           "Sn,Kod,Yoğunluk,İstek,Hedef,Gerekçe","decision",widths={"Sn":62,"Kod":60},
           desc="Sabit kontrolde karar üretilmez.")
    shared(b,"Doğrulanan geçişler   /   TraCI",(15,21,9,8),"Sn,Kod,Önceki,Hedef","action",
           widths={"Sn":60,"Kod":60},desc="Yalnız geri okuması başarılı geçişler.")
    b["panels"].append(dict(id=13,title="Berlin   /   Rudower Chaussee",type="text",
        gridPos=dict(x=0,y=3,w=9,h=10),options=dict(mode="html",
        content='<img width="100%" height="313" alt="K1 K2 K3 kavşakları" src="/public/img/kavsak.svg">')))
    return b


def compare():
    variables=[]
    filters=[]
    for k,label,field in [("experiment","Deney","experiment"),("scenario","Senaryo","scenario"),
                          ("seed","Tohum","toString(seed)"),("method","Sonuç yöntemi",METHOD)]:
        variables.append(variable(k,label,f"SELECT 'Tümü' UNION ALL SELECT DISTINCT {field} FROM traffic.results ORDER BY 1","Tümü"))
        v="${"+k+":sqlstring}"
        filters.append(f"({v}='Tümü' OR {field}={v})")
    variables.insert(0,variable("phase","Aşama","SELECT 'Nihai' UNION ALL SELECT 'Arşiv'","Nihai"))
    b=board(1,variables)
    phase = """((run_id IN (SELECT run_id FROM traffic.records FINAL WHERE kind='result'
        AND JSONExtractString(payload,'phase')='final')) = (${phase:sqlstring}='Nihai'))"""
    where=" AND ".join([phase,*filters])
    pairs=" AND ".join([phase,*filters[:3]])
    selected = "transform(${method:sqlstring},['MADQN','QMIX','MAPPO'],['madqn','qmix','mappo'],'threshold')"
    for i,(label,metric) in enumerate([("Bekleme","wait_pct"),("Kuyruk","queue_pct"),("CO₂","co2_pct")]):
        panel(b,label+"   /   sabite göre ortalama",(f"""SELECT
            multiIf(n=0,'Eşleşme yok',change<0,concat('İyileşme %',toString(-change)),
                    change>0,concat('Kötüleşme %',toString(change)),'Değişmedi') AS Özet
            FROM (SELECT count({metric}) AS n, round(avgOrNull({metric}),2) AS change
                  FROM traffic.comparison WHERE {pairs} AND controller={selected})"""),
              (i*8,0,8,3),"stat",desc="Tümü ve Sabit seçiminde Eşik karşılaştırılır. Her geçerli çiftin yüzde değişiminin eşit ağırlıklı ortalaması. Sıfır referanslar dışarıda kalır.")
        b["panels"][-1]["fieldConfig"]["defaults"]["mappings"]=[
            dict(type="regex",options=dict(pattern=f"^({word}.*)$",result=dict(color=color,text="$1",index=n)))
            for n,(word,color) in enumerate([("İyileşme",GREEN),("Kötüleşme",RED),("Değişmedi",BLUE)])]
    for i,(title,field) in enumerate([("Bekleme  ·  sn/araç","wait_s"),("Kuyruk  ·  araç","avg_queue"),("CO₂  ·  kg","co2")]):
        series = ", ".join(
            f"round(avgOrNull(if(controller='{method}',{field},NULL)),2) AS `{label}`"
            for method,label in zip(("fixed","threshold","madqn","qmix","mappo"), METHOD_COLORS))
        panel(b,title,f"""SELECT scenario AS Senaryo,{series}
              FROM traffic.results WHERE {pairs} AND (
                (controller='fixed' AND (experiment,conditions,scenario,seed) IN
                  (SELECT experiment,conditions,scenario,seed FROM traffic.comparison WHERE {pairs}
                   AND (${{method:sqlstring}}='Tümü' OR controller={selected})))
                OR (controller!='fixed' AND (experiment,conditions,scenario,seed,controller) IN
                  (SELECT experiment,conditions,scenario,seed,controller FROM traffic.comparison WHERE {pairs}
                   AND (${{method:sqlstring}}='Tümü' OR controller={selected}))))
              GROUP BY scenario ORDER BY scenario""",(8*i,3,8,7),"barchart",
              desc="Sabit referans ile aynı deney, senaryo, tohum ve girdilerle eşleşen yöntemler.")
    panel(b,"Sabit yönteme göre fark   /   eşleşen çiftler  ·  %",f"""SELECT experiment AS Deney,scenario AS Senaryo,
        seed AS Tohum,{METHOD} AS Yöntem,round(wait_pct,2) AS Bekleme,round(duration_pct,2) AS Seyahat,
        round(queue_pct,2) AS Kuyruk,round(flow_pct,2) AS Akış,round(co2_pct,2) AS CO₂
        FROM traffic.comparison WHERE {pairs} AND (${{method:sqlstring}} IN ('Tümü','Sabit') OR controller={selected}) ORDER BY scenario,seed""",(0,10,24,8),widths={"Deney":164},
        desc="100 × (yöntem − sabit) / sabit. Akışta artış, diğer ölçümlerde azalma olumlu. Sıfır referans tanımsızdır.")
    for field in ("Bekleme","Seyahat","Kuyruk","Akış","CO₂"):
        negative,positive = (RED,GREEN) if field=="Akış" else (GREEN,RED)
        b["panels"][-1]["fieldConfig"]["overrides"].append(override(field, decimals=2,
            color=dict(mode="thresholds"),thresholds=dict(mode="absolute",steps=[
                dict(value=None,color=negative),dict(value=0,color=BLUE),dict(value=0.01,color=positive)]),
            **{"custom.cellOptions":dict(type="color-text")}))
    panel(b,"Deney sonuçları   /   trafik ve yolculuk",f"""SELECT experiment AS Deney,scenario AS Senaryo,seed AS Tohum,
        {METHOD} AS Yöntem,round(wait_s,2) AS `Bekleme sn`,round(avg_queue,2) AS Kuyruk,
        round(duration_s,2) AS `Seyahat sn`,round(flow,1) AS `Araç/sa`,round(velocity*3.6,2) AS `km/sa`,
        stops AS Duruş,round(co2,2) AS `CO₂ kg` FROM traffic.results WHERE {where}
        ORDER BY experiment DESC,scenario,seed,controller""",(0,18,24,9),widths={"Deney":156})
    panel(b,"Tamamlanma ve kontrol gecikmesi",f"""SELECT experiment AS Deney,scenario AS Senaryo,seed AS Tohum,
        {METHOD} AS Yöntem,arrived AS Varan,unfinished AS Tamamlanmayan,teleport AS Teleport,round(total_ms,1) AS `Karar ms`,
        nullIf(model,'') AS Model,run_id AS Koşu
        FROM (SELECT * FROM traffic.results WHERE {where}) LEFT ANY JOIN
            (SELECT run_id,JSONExtract(payload,'teleports','Nullable(UInt32)') AS teleport,
                if(JSONExtractString(payload,'model_sha256')='','',
                concat('ep',toString(JSONExtractUInt(payload,'model_episode')),' / ',
                    toString(JSONExtractUInt(payload,'model_seed')),' / ',
                    substring(JSONExtractString(payload,'model_sha256'),1,12))) AS model
             FROM traffic.records FINAL WHERE kind='result') USING (run_id)
        ORDER BY experiment DESC,scenario,seed,controller""",(0,27,24,8),
        widths={"Deney":156,"Koşu":300})
    return b


def system():
    b=board(2,[RUNVAR])
    for i,(title,field) in enumerate([("İşlenen kayıt / gerçek sn","Hız"),("Spark penceresi","Pencere"),
            ("Kontrol kararı","Karar"),("Doğrulanmış geçiş","Geçiş")]):
        shared(b,title,(i*6,0,6,3),field,kind="stat",
               desc="Spark'ın ilk çıktı anından sonra işlenen tekil örnekler / geçen Spark saniyesi. En az 1 sn gerekir." if i==0 else "")
    b["panels"][0]["fieldConfig"]["defaults"]["noValue"]="Ölçüm bekleniyor"
    shared(b,"Koşu   /   simülasyon sn ve gerçek veri yaşı",(0,3,14,4),
           "Koşu,Deney,Durum,Simülasyon,Güncellik",colors=STATES,widths={"Deney":164})
    shared(b,"Kafka   /   tekil kayıtlar",(14,3,10,4),"Ham,Pencere,Karar,Olay")
    shared(b,"Uçtan uca karar gecikmesi   /   aynı makine · ms",(0,7,12,4),
           "Kabul,Monoton,Ortalama,P95",desc="Kabul sayısı, monoton sayaçla ölçülenler ve tüm kabul sürelerinin ortalaması ile P95. Önceki koşular yerel UTC kullanır.")
    shared(b,"Kontrol   /   bitiş kaydı",(12,7,12,4),"Durum,Aşım,Geçersiz,Yabancı",
           desc="Yabancı koşu mesajları hata değildir. Aşım ve ret bilgileri bitişte gelir.")
    shared(b,"Uçtan uca gecikme · ms   /   simülasyon sn",(0,11,24,7),
           "Sn,Ortalama","curve","xychart")
    b["panels"].append(dict(id=10,title="",type="text",gridPos=dict(x=0,y=18,w=24,h=2),
        options=dict(mode="markdown",content="**Saat farkı uyarısı**   ·   Windows ve Docker saatleri farklı olabilir. Negatif iletim süreleri bu farktan kaynaklanır. Aşağıdaki tek yönlü ölçümler güvenilir değildir.")))
    shared(b,"Tek yönlü iletim   /   saat farkı olabilir · ms",(0,20,13,4),
           "İletimAdedi,İletim,İletimP95,Negatif,EnDüşük")
    shared(b,"Spark işleme   /   saat farkı olabilir · ms",(13,20,11,4),
           "Spark,İşleme,İşlemeP95,Negatifİşleme")
    panel(b,"Veri kalitesi   /   tüm akışlar", """SELECT multiIf(kind='dlq','Spark DLQ',kind='duplicate','Tekrar',
        position(payload,'total_steps')>0,'Eski şema','Geçersiz') AS Sınıf,count() AS Kayıt
        FROM traffic.records FINAL WHERE kind IN ('dlq','duplicate','invalid') GROUP BY 1""",(0,24,9,7))
    panel(b,"Servis gözlemleri  /  gerçek zaman", """SELECT 'ClickHouse' AS Servis, 'Erişilebilir' AS Durum,
        toString(now()) AS UTC UNION ALL
        SELECT multiIf(kind='health','Kafka ve yazıcı',kind='metrics','Spark','Karar servisi'),
        if(dateDiff('second',max(ingested),now())<35,'Akış var','Son kayıt'),toString(max(ingested))
        FROM traffic.records FINAL WHERE origin='kafka' AND kind IN ('health','metrics','control') GROUP BY kind""",
        (9,24,15,7),desc="Kafka üstveri yanıtı ve ClickHouse yazımı izlenir. Spark ile karar hizmetinde son çıktı alım zamanı gösterilir. Sessizlik tek başına arıza değildir.")
    return b


if __name__=="__main__":
    path=Path(sys.argv[1])
    path.mkdir(parents=True,exist_ok=True)
    for build in (live,compare,system):
        (path/(build.__name__+".json")).write_text(json.dumps(build(),ensure_ascii=False),encoding="utf8")
