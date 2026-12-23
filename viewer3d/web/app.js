import {createScene} from './scene.js';

const get = id => document.getElementById(id);
const methods = {fixed:'Fixed-Time',threshold:'Threshold',madqn:'MADQN',qmix:'QMIX',mappo:'MAPPO'};
const plans = {fixed:'Dengeli',main:'Ana yol',side:'Yan yol'};
const statusText = {waiting:'SUMO bekleniyor',live:'Canlı',finished:'Tamamlandı',
                    unavailable:'Telemetri durdu',disconnected:'Bağlantı yok'};
const trNumber = new Intl.NumberFormat('tr-TR',{maximumFractionDigits:1});

function status(state) {
  const connection=get('connection');
  if (connection.dataset.state===state) return;
  connection.dataset.state=state;
  connection.textContent=statusText[state];
}

function notice(message) {
  const el=get('notice');
  el.textContent=message;
  el.hidden=!message;
}

function update(frame) {
  const s=frame.second;
  get('time').textContent=s==null?'—':
    `${Math.floor(s/60)}:${String(s%60).padStart(2,'0')}`;
  get('vehicles').textContent=frame.active??'—';
  get('speed').textContent=frame.speed_kmh==null?'—':trNumber.format(frame.speed_kmh);
  for (const key of ['K1','K2','K3']) {
    const junction=frame.junctions[key];
    get(`${key}-queue`).textContent=junction?.queue??'—';
    get(`${key}-plan`).textContent=plans[junction?.plan]??junction?.plan??'—';
  }
  const closure=get('closure');
  closure.hidden=!frame.closed_lane;
  closure.textContent=frame.closed_lane?`Şerit kapalı · ${frame.closed_lane}`:'';
}

async function getJSON(url) {
  const response=await fetch(url,{cache:'no-store',signal:AbortSignal.timeout(2000)});
  if (!response.ok) throw new Error(`HTTP ${response.status}`);
  return response.status===204?null:response.json();
}

async function start() {
  let network;
  try {
    network=await getJSON('/api/network');
  } catch {
    status('disconnected');
    notice('Yerel izleyiciye yeniden bağlanılıyor…');
    setTimeout(start,800);
    return;
  }
  get('scenario').textContent=network.scenario;
  get('method').textContent=methods[network.method];
  let scene;
  try {
    scene=createScene(get('map'),network);
  } catch (error) {
    console.error(error);
    status('unavailable');
    notice('3B sahne açılamadı. WebGL 2 destekleyen bir tarayıcı kullanın.');
    return;
  }
  notice('');
  const views=[...document.querySelectorAll('[data-view]')];
  function focus(name) {
    scene.focus(name);
    for (const button of views) button.setAttribute('aria-pressed',String(button.dataset.view===name));
  }
  for (const button of views) button.addEventListener('click',()=>focus(button.dataset.view));
  get('reset').addEventListener('click',()=>focus('overview'));
  get('quality').addEventListener('change',event=>scene.setQuality(event.target.value));
  get('fullscreen').addEventListener('click',async()=>{
    try {
      if (document.fullscreenElement) await document.exitFullscreen();
      else await get('viewer').requestFullscreen();
    } catch (error) {
      console.warn(error);
    }
  });
  document.addEventListener('fullscreenchange',()=>{
    get('fullscreen').setAttribute('aria-pressed',String(!!document.fullscreenElement));
  });
  let fpsStart=performance.now(), frames=0;
  function render(now) {
    scene.render(now);
    frames++;
    const elapsed=now-fpsStart;
    if (elapsed>=1000) {
      get('fps').textContent=`${Math.round(frames*1000/elapsed)} FPS`;
      frames=0;
      fpsStart=now;
    }
    requestAnimationFrame(render);
  }
  let sequence=-1, current='waiting';
  async function poll() {
    let delay=130;
    try {
      const frame=await getJSON(`/api/frame?after=${sequence}`);
      if (frame) {
        sequence=frame.sequence;
        current=frame.status;
        update(frame);
        const interval=Math.min(1000,Math.max(100,1000*(frame.elapsed_s??1/network.speed)));
        scene.accept(frame,performance.now(),interval);
      }
      status(current);
      notice(current==='unavailable'?'SUMO çalışmaya devam ediyor. Son alınan görüntü gösteriliyor.':'');
      if (current==='finished' || current==='unavailable') delay=650;
    } catch {
      status('disconnected');
      notice('Bağlantı kesildi. Son alınan görüntü gösteriliyor.');
      delay=700;
    }
    setTimeout(poll,delay);
  }
  requestAnimationFrame(render);
  poll();
}

start();
