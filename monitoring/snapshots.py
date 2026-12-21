"""Her yenilemede tek koşu, tek FINAL okuması ve panel başına seçilecek satırlar."""

SOURCE = """(
    SELECT kind AS k,run_id,scenario,controller,seed,junction_id AS j,
        sim_s AS s,if(kind='raw',intDiv(sim_s+9,10)*10,sim_s) AS bin,
        at_ms,origin,plan,phase,direction,level,vehicles,queue,waiting,speed,occupancy,
        processing_ms,delivery_ms,total_ms,quality,
        if(kind IN ('control','events','metrics','action'),payload,'') AS body
    FROM traffic.records FINAL
    WHERE run_id=if(${run:sqlstring}='latest',
        (SELECT run_id FROM traffic.events WHERE JSONExtractString(payload,'event_type')='run_start'
         ORDER BY at_ms DESC,run_id DESC LIMIT 1),${run:sqlstring})
    AND kind IN ('raw','metrics','control','receipt','action','events')
)"""

COMMON = """
    any(run_id) AS selected_id,
    left(selected_id,8) AS Koşu,
    concat(any(scenario),' · ',transform(any(controller),['threshold','fixed'],['Eşik','Sabit'],any(controller)),
           ' · ',toString(any(seed))) AS Deney,
    maxIf(s,k='raw') AS Simülasyon,
    countIf(k='raw') AS Ham,
    countIf(k='control') AS Karar,
    countIf(k='metrics') AS Pencere,
    countIf(k='action') AS Geçiş,
    argMaxIf(body,at_ms,k='events' AND JSONExtractString(body,'event_type')='run_end') AS finish,
    intDiv(toUnixTimestamp64Milli(now64(3))-maxIf(at_ms,k='raw'),1000) AS age,
    multiIf(selected_id='','Koşu bekleniyor',finish!='',if(JSONExtractBool(finish,'success'),'Tamamlandı','Kesildi'),
        Ham=0,'Ölçüm bekleniyor',age<0,'Saat farkı',age>15,'Gecikmiş','Canlı') AS Durum,
    multiIf(Ham=0,'Ölçüm bekleniyor',age<60,concat(toString(age),' sn'),
        concat(toString(intDiv(age,60)),' dk')) AS Güncellik
"""


def system_sql():
    # İlk çıktı anındaki örnekler başlangıç sayacıdır. Zaman farkı yalnız Spark saatinde.
    return f"""SELECT * EXCEPT(batches,finish) FROM (SELECT if(grouping(bin)=1,'summary','curve') AS scope, {COMMON},
        groupArrayIf((at_ms,JSONExtractUInt(body,'sample_count')),k='metrics' AND origin='kafka') AS batches,
        arrayMin(x->x.1,batches) AS t0,arrayMax(x->x.1,batches)-t0 AS span_ms,
        arraySum(x->if(x.1>t0,x.2,0),batches) AS processed,
        multiIf(empty(batches),'Spark bekleniyor',span_ms<1000,'Ölçüm sürüyor',
            toString(round(processed*1000./nullIf(span_ms,0),1))) AS Hız,
        countIf(k='events') AS Olay,
        count(total_ms) AS Kabul,
        countIf(k='receipt' AND quality='monotonic') AS Monoton,
        round(avgOrNull(total_ms),1) AS Ortalama,
        round(quantileExactOrNull(0.95)(total_ms),1) AS P95,
        countIf(k='metrics' AND isNotNull(processing_ms)) AS Spark,
        round(avgOrNullIf(processing_ms,k='metrics'),1) AS İşleme,
        round(quantileExactOrNullIf(0.95)(processing_ms,k='metrics'),1) AS İşlemeP95,
        count(delivery_ms) AS İletimAdedi,
        round(avgOrNull(delivery_ms),1) AS İletim,
        round(quantileExactOrNull(0.95)(delivery_ms),1) AS İletimP95,
        countIf(delivery_ms<0) AS Negatif,
        round(minOrNull(delivery_ms),1) AS EnDüşük,
        countIf(k='metrics' AND processing_ms<0) AS Negatifİşleme,
        JSONExtract(finish,'control_stats','timeouts','Nullable(UInt32)') AS Aşım,
        JSONExtract(finish,'control_stats','foreign','Nullable(UInt32)') AS Yabancı,
        JSONExtract(finish,'control_stats','invalid','Nullable(UInt32)') AS Geçersiz,
        bin AS Sn
    FROM {SOURCE}
    GROUP BY GROUPING SETS ((),(bin))
    HAVING scope='summary' OR Kabul>0
    ORDER BY bin)"""


def live_sql():
    series = []
    for j in ("K1","K2","K3"):
        series.extend([
            f"avgOrNullIf(queue,k='raw' AND j='{j}') AS Q{j}",
            f"sumIf(waiting*vehicles,k='raw' AND j='{j}')/nullIf(sumIf(vehicles,k='raw' AND j='{j}'),0) AS W{j}",
            f"transform(argMaxIf(level,s,j='{j}' AND ((k='metrics' AND controller='fixed') OR k='control')), "
            f"['LOW','MEDIUM','HIGH'],['Düşük','Orta','Yüksek'],'Bekleniyor') AS D{j}"])
    return f"""SELECT * EXCEPT(sample,finish) FROM (SELECT multiIf(grouping(bin)=1 AND grouping(j)=1,'summary',
        grouping(bin)=1,'junction',grouping(j)=1,'curve',Karar>0,'decision','action') AS scope,
        {COMMON}, concat(Deney,' · ',`Koşu`) AS Kimlik, {','.join(series)}, bin AS Sn,j AS Kod,
        argMaxIf(tuple(plan,phase,direction,vehicles,queue,waiting,speed,occupancy),s,k='raw') AS sample,
        transform(sample.1,['fixed','main','side'],['Dengeli','Ana yol','Yan yol'],'—') AS Plan,
        sample.2 AS Faz,sample.3 AS Hareket,toUInt32(sample.4) AS Araç,toUInt32(sample.5) AS Kuyruk,
        round(sample.6,1) AS Bekleme,round(sample.7*3.6,1) AS Hız,round(sample.8,1) AS Doluluk,
        transform(anyIf(level,k='control'),['LOW','MEDIUM','HIGH'],['Düşük','Orta','Yüksek'],'—') AS Yoğunluk,
        transform(JSONExtractString(anyIf(body,k='control'),'decision_type'),
            ['KEEP_CURRENT','CHANGE_PLAN','WAIT_HYSTERESIS','WAIT_MIN_INTERVAL','PREVENT_STARVATION'],
            ['Koru','Değiştir','Eşik bekle','Süre bekle','Uzun bekleme'],'—') AS İstek,
        transform(JSONExtractString(anyIf(body,k='control'),'reason'),
            ['balanced','high_main','high_side','exit_blocked'],
            ['Dengeli','Ana yol yoğun','Yan yol yoğun','Çıkış dolu'],'Uzun bekleme') AS Gerekçe,
        transform(anyIf(plan,k IN ('control','action')),['fixed','main','side'],['Dengeli','Ana yol','Yan yol'],'—') AS Hedef,
        transform(JSONExtractString(anyIf(body,k='action'),'current_plan'),
            ['fixed','main','side'],['Dengeli','Ana yol','Yan yol'],'—') AS Önceki
    FROM {SOURCE}
    GROUP BY GROUPING SETS ((),(j),(bin),(bin,j,k))
    HAVING scope='summary' OR (scope IN ('junction','curve') AND Ham>0)
        OR (scope IN ('decision','action') AND Karar+`Geçiş`>0)
    ORDER BY if(scope='curve',toInt64(bin),-toInt64(bin)),j)"""
