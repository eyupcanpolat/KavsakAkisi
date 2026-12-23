import * as T from 'three';
import {OrbitControls} from '/vendor/OrbitControls.js';

const box = new T.BoxGeometry();
const sphere = new T.IcosahedronGeometry(1, 0);
const cylinder = new T.CylinderGeometry(1, 1, 1, 8);
const cone = new T.ConeGeometry(1, 1, 6);
const light = color => new T.MeshBasicMaterial({color});
const matte = color => new T.MeshLambertMaterial({color, side:T.DoubleSide});
const color = new T.Color();
const object = new T.Object3D();
const up = new T.Vector3(0, 1, 0);

function matrix(x, y, z, sx, sy, sz, yaw=0, roll=0) {
  object.position.set(x,y,z);
  object.rotation.set(0,yaw,roll,'YXZ');
  object.scale.set(sx,sy,sz);
  object.updateMatrix();
  return object.matrix;
}

function batch(parent, geometry, material, instances) {
  if (!instances.length) return null;
  const mesh = new T.InstancedMesh(geometry, material, instances.length);
  instances.forEach(([x,y,z,sx,sy,sz,yaw,tint], i) => {
    mesh.setMatrixAt(i,matrix(x,y,z,sx,sy,sz,yaw));
    if (tint) mesh.setColorAt(i,color.set(tint));
  });
  parent.add(mesh);
  return mesh;
}

function surface(parent, vertices, material) {
  if (!vertices.length) return;
  const geometry = new T.BufferGeometry();
  geometry.setAttribute('position', new T.Float32BufferAttribute(vertices,3));
  geometry.computeVertexNormals();
  parent.add(new T.Mesh(geometry,material));
}

function segments(points) {
  return points.slice(1).flatMap(([x,z],i) => {
    const [a,b]=points[i], n=Math.hypot(x-a,z-b);
    return n ? [[a,b,x,z,n,(x-a)/n,(z-b)/n]] : [];
  });
}

function ribbon(vertices, points, width, y, shift=0, dashed=false) {
  const edges=segments(points);
  if (!dashed) {
    if (!edges.length) return;
    const ends=[];
    for (let i=0;i<=edges.length;i++) {
      const before=edges[Math.max(i-1,0)], after=edges[Math.min(i,edges.length-1)];
      const [x,z]=i<edges.length?after:before.slice(2,4);
      const nx=-before[6]-after[6],nz=before[5]+after[5];
      const norm=Math.hypot(nx,nz);
      const ux=norm?nx/norm:-after[6],uz=norm?nz/norm:after[5];
      const miter=1/Math.max(.67,ux*-after[6]+uz*after[5]);
      ends.push([-1,1].map(side=>{
        const d=(shift+side*width/2)*miter;
        return [x+ux*d,y,z+uz*d];
      }));
    }
    for (let i=1;i<ends.length;i++) {
      const [a,d]=ends[i-1], [b,c]=ends[i];
      vertices.push(...a,...c,...b,...a,...d,...c);
    }
    return;
  }
  let along=0;
  for (const [x,z,,,length,dx,dz] of edges) {
    const at=(s,side)=>[x+dx*s-dz*(shift+side*width/2),y,z+dz*s+dx*(shift+side*width/2)];
    function strip(first,last) {
      const a=at(first,-1),b=at(last,-1),c=at(last,1),d=at(first,1);
      vertices.push(...a,...c,...b,...a,...d,...c);
    }
    for (let start=Math.floor(along/8)*8; start<along+length; start+=8) {
      const first=Math.max(0,start-along),last=Math.min(length,start+3.4-along);
      if (last>first) strip(first,last);
    }
    along+=length;
  }
}

function districtRoads(scene, network) {
  const fill=[], asphalt=[], sidewalk=[], tracks=[], stripes=[], crossing=[];
  for (const points of network.polygons) {
    const triangles=T.ShapeUtils.triangulateShape(points.map(([x,z])=>new T.Vector2(x,z)),[]);
    for (const triangle of triangles) for (const i of triangle) fill.push(points[i][0],.016,points[i][1]);
  }
  for (const lane of network.lanes) {
    const {points,width,kind}=lane;
    if (kind==='walk_area') continue;
    if (kind==='walk') {
      ribbon(sidewalk,points,width,.084);
    } else if (kind==='rail') {
      ribbon(asphalt,points,width,.03);
      for (const side of [-.72,.72]) ribbon(tracks,points,.1,.065,side);
    } else if (kind==='crossing') {
      const [x,z]=points[0], [a,b]=points.at(-1);
      const d=Math.hypot(a-x,b-z);
      for (let p=.7;p<d-.5;p+=1.25) {
        const dx=(a-x)/d,dz=(b-z)/d;
        ribbon(crossing,[[x+dx*p,z+dz*p],[x+dx*(p+.52),z+dz*(p+.52)]],Math.min(3,width),.094);
      }
    } else {
      ribbon(asphalt,points,width+.09,.03);
      if (lane.divider) ribbon(stripes,points,.12,.055,width/2,true);
    }
  }
  surface(scene,fill,matte(0x454e5a));
  surface(scene,asphalt,matte(0x454e5a));
  surface(scene,sidewalk,matte(0x8b8790));
  surface(scene,tracks,matte(0x9da4ad));
  surface(scene,stripes,light(0xbcc8ce));
  surface(scene,crossing,light(0xc9c7b9));
}

function pointDistance(x,z,[a,b,c,d]) {
  const u=c-a,v=d-b;
  const p=T.MathUtils.clamp(((x-a)*u+(z-b)*v)/(u*u+v*v),0,1);
  return Math.hypot(x-a-p*u,z-b-p*v);
}

function inPolygon(x,z,points) {
  let inside=false;
  for (let i=0,j=points.length-1;i<points.length;j=i++) {
    const [a,b]=points[i],[c,d]=points[j];
    if ((b>z)!==(d>z) && x<(c-a)*(z-b)/(d-b)+a) inside=!inside;
  }
  return inside;
}

function glowTexture() {
  const canvas=document.createElement('canvas');
  canvas.width=canvas.height=64;
  const ctx=canvas.getContext('2d');
  const fade=ctx.createRadialGradient(32,32,0,32,32,31);
  fade.addColorStop(0,'rgba(255,223,155,.63)');
  fade.addColorStop(.45,'rgba(255,194,112,.30)');
  fade.addColorStop(1,'rgba(255,194,112,0)');
  ctx.fillStyle=fade;
  ctx.fillRect(0,0,64,64);
  const texture=new T.CanvasTexture(canvas);
  texture.colorSpace=T.SRGBColorSpace;
  return texture;
}

function city(scene,network) {
  const [left,top,right,bottom]=network.bounds;
  const roads=network.lanes.flatMap(lane=>segments(lane.points).map(s=>[s,lane.width/2]));
  const polygons=network.polygons.map(points=>[points,segments([...points,points[0]])]);
  const occupied=[];
  function clear(x,z,r) {
    return !roads.some(([seg,width])=>pointDistance(x,z,seg)<r+width)
      && !polygons.some(([points,border])=>inPolygon(x,z,points) || border.some(s=>pointDistance(x,z,s)<r))
      && !occupied.some(([a,b,c])=>Math.hypot(x-a,z-b)<r+c);
  }
  let seed=101;
  function random() {
    seed=(Math.imul(seed,1664525)+1013904223)>>>0;
    return seed/4294967296;
  }
  const buildings=[], roofs=[], plots=[], windows=[], trunks=[], crowns=[], poles=[], lamps=[], glows=[];
  const facades=[0x7c8497,0x939292,0x91877c,0x697887,0x879486,0x777382];
  const warm=[0xffdaa0,0xbacded,0xf5bd80,0xdae2db];
  for (let z=top-50;z<bottom+50;z+=33) for (let x=left-48;x<right+48;x+=36) {
    const a=x+(random()-.5)*20,b=z+(random()-.5)*20;
    const w=10+random()*13,d=11+random()*12;
    const radius=Math.hypot(w,d)/2+2.2;
    if (random()<.26 || !clear(a,b,radius)) continue;
    occupied.push([a,b,radius]);
    const yaw=random()<.56 ? -.62 : .1;
    const levels=2+Math.floor(random()**1.5*9), height=levels*2.75;
    buildings.push([a,height/2+.27,b,w,height,d,yaw,facades[Math.floor(random()*facades.length)]]);
    plots.push([a,.1,b,w+3.4,.2,d+3.4,yaw,0x49535e]);
    roofs.push([a,height+.5,b,w+.36,.55,d+.36,yaw,0x535e72]);
    if (levels>4) roofs.push([a,height+1.2,b,w*.32,1.3,d*.41,yaw,0x626a7c]);
    const sin=Math.sin(yaw),cos=Math.cos(yaw);
    for (const wall of [0,1,2,3]) {
      const length=wall%2 ? d : w;
      for (let floor=0;floor<levels;floor++) for (let j=-length/2+1.7;j<length/2-1;j+=2.65) {
        const lit=random()>.53;
        const u=wall%2 ? (wall===1?1:-1)*(w/2+.035) : j;
        const v=wall%2 ? j : (wall===0?1:-1)*(d/2+.035);
        windows.push([a+cos*u+sin*v,1.8+floor*2.75,b-sin*u+cos*v,1.27,1.07,.075,
                      yaw+(wall%2)*Math.PI/2,lit ? warm[Math.floor(random()*warm.length)] : 0x253746]);
      }
    }
  }
  const main=network.lanes.filter(l=>l.kind==='walk').flatMap(l=>segments(l.points));
  for (const [a,b,,,len,dx,dz] of main) {
    for (let p=7;p<len-4;p+=28) {
      for (const side of [-1,1]) {
        const x=a+dx*p-side*dz*3.8,z=b+dz*p+side*dx*3.8;
        if (!clear(x,z,2.35)) continue;
        occupied.push([x,z,7.8]);
        if (random()<.46) {
          poles.push([x,2.7,z,.12,5.4,.12]);
          lamps.push([x,5.4,z,.55,.16,.48]);
          glows.push([x,z]);
        } else {
          const h=4.2+random()*3.5;
          trunks.push([x,h*.24,z,.18,h*.48,.18]);
          crowns.push([x,h*.74,z,2.1,h*.37,2.1,random(),random()>.5?0x50736b:0x45665b]);
        }
      }
    }
  }
  for (let i=0;i<380;i++) {
    const x=left-48+random()*(right-left+96),z=top-48+random()*(bottom-top+96);
    if (!clear(x,z,3.6)) continue;
    const h=3.5+random()*4.4;
    if (clear(x,z,4.3)) plots.push([x,.045,z,6.8,.09,4.8,-.62,0x465a55]);
    occupied.push([x,z,5.7]);
    trunks.push([x,h*.25,z,.16,h*.5,.16]);
    crowns.push([x,h*.75,z,2.4,h*.42,2.4,random(),random()>.5?0x557c70:0x668374]);
  }
  batch(scene,box,matte(0xffffff),plots);
  batch(scene,box,matte(0xffffff),buildings);
  batch(scene,box,matte(0xffffff),roofs);
  batch(scene,box,light(0xffffff),windows);
  batch(scene,cylinder,matte(0x654f48),trunks);
  batch(scene,sphere,matte(0xffffff),crowns);
  batch(scene,cylinder,matte(0x5f7280),poles);
  batch(scene,box,light(0xffdc9a),lamps);
  const plane=new T.PlaneGeometry(1,1);
  plane.rotateX(-Math.PI/2);
  return batch(scene,plane,new T.MeshBasicMaterial({map:glowTexture(),transparent:true,depthWrite:false}),
               glows.map(([x,z])=>[x,.11,z,16,1,16]));
}

function installSignals(scene,network) {
  const posts=[], panels=[], lampData=[], indices=[], stop=[];
  const lanes=new Map(network.lanes.map(l=>[l.id,l]));
  for (const [name,{heads}] of Object.entries(network.junctions)) {
    for (const {x,z,heading,offset,index,lane} of heads) {
      const dx=Math.sin(heading),dz=Math.cos(heading);
      const a=x-dx*.95+dz*offset,b=z-dz*.95-dx*offset;
      posts.push([a,1.58,b,.095,3.16,.095]);
      panels.push([a,3.2,b,.59,.67,.31,heading]);
      lampData.push([a,3.23,b,.36,.36,.36]);
      indices.push([name,index]);
    }
    for (const id of new Set(heads.map(h=>h.lane))) {
      const road=lanes.get(id);
      if (road.kind==='road') ribbon(stop,road.points.slice(-2).map((p,i,points)=>{
        if (i===1) return p;
        const end=points[1], d=Math.hypot(p[0]-end[0],p[1]-end[1]);
        const k=Math.min(1,.45/(d||1));
        return [end[0]+k*(p[0]-end[0]),end[1]+k*(p[1]-end[1])];
      }),road.width*.8,.074);
    }
  }
  surface(scene,stop,light(0xe1ded2));
  batch(scene,cylinder,matte(0x465266),posts);
  batch(scene,box,matte(0x283449),panels);
  const bulbs=batch(scene,sphere,light(0xffffff),lampData.map(a=>[...a,0,0x485265]));
  const states={G:0x59f5aa,g:0x36a784,y:0xffc35c,Y:0xffc35c,r:0xff665a,R:0xff665a,u:0xf88a45,o:0x8f7b4d,O:0x485265};
  return junctions=>{
    indices.forEach(([name,index],i)=>bulbs.setColorAt(i,color.set(states[junctions[name]?.state[index]]??0x485265)));
    bulbs.instanceColor.needsUpdate=true;
  };
}

const carPaint=[0xd0e3ed,0x9cb6ce,0xb94a4b,0x6b929e,0xd6a56c,0x6b819e,0xd5cdb4,0x90938f];
const wheels=[[-.5,.32,.29],[.5,.32,.29],[-.5,.32,-.29],[.5,.32,-.29]];
const lights=[[-.32,.49,.493],[.32,.49,.493]];
const tail=[[-.34,.49,-.493],[.34,.49,-.493]];
const body=[[
  box,matte(0xffffff),[[0,.57,0,.94,.53,1,0],[0,.99,0,.69,.15,.45,0]],true
],[
  box,matte(0x48687d),[[0,.84,0,.72,.31,.51,0]]
],[
  cylinder,matte(0x18202a),wheels.map(([x,y,z])=>[x,y,z,.31,.24,.31,Math.PI/2])
],[
  box,light(0xffedba),lights.map(([x,y,z])=>[x,y,z,.22,.16,.038,0])
],[
  box,light(0xff4e46),tail.map(([x,y,z])=>[x,y,z,.23,.135,.038,0])
]];

class Cars {
  constructor(scene) {
    this.scene=scene;
    this.meshes=[];
    this.capacity=0;
    this.transform=new T.Matrix4();
    this.rotation=new T.Quaternion();
    this.pose=new T.Vector3();
    this.scale=new T.Vector3(1,1,1);
    this.states=new Map();
  }
  accept(frame,now,interval) {
    const next=new Map();
    for (const [id,x,z,angle,speed,length,width] of frame.cars) {
      let paint=0;
      for (const c of id) paint=(Math.imul(paint,31)+c.charCodeAt(0))>>>0;
      const yaw=Math.PI-T.MathUtils.degToRad(angle);
      const target={x:x-Math.sin(yaw)*length*.5,z:z-Math.cos(yaw)*length*.5,yaw};
      const previous=this.states.get(id);
      const start=previous ? this.poseAt(previous,now) : target;
      const valid=Math.hypot(target.x-start.x,target.z-start.z)<Math.max(28,speed*2.4);
      next.set(id,{start:valid?start:target,target,startTime:now,interval,length,width,paint:carPaint[paint%carPaint.length]});
    }
    this.states=next;
    if (next.size>this.capacity) {
      this.capacity=Math.max(64,2**Math.ceil(Math.log2(next.size)));
      for (const mesh of this.meshes) { this.scene.remove(mesh); mesh.dispose(); }
      this.meshes=body.map(([g,m,p])=>{
        const mesh=new T.InstancedMesh(g,m,p.length*this.capacity);
        mesh.instanceMatrix.setUsage(T.DynamicDrawUsage);
        mesh.frustumCulled=false;
        mesh.count=0;
        this.scene.add(mesh);
        return mesh;
      });
    }
  }
  poseAt(car,now) {
    const {start,target,interval,startTime}=car;
    const t=T.MathUtils.clamp((now-startTime)/interval,0,1);
    const spin=Math.atan2(Math.sin(target.yaw-start.yaw),Math.cos(target.yaw-start.yaw));
    return {x:T.MathUtils.lerp(start.x,target.x,t),z:T.MathUtils.lerp(start.z,target.z,t),yaw:start.yaw+spin*t};
  }
  render(now) {
    this.meshes.forEach((mesh,k)=>mesh.count=this.states.size*body[k][2].length);
    let index=0;
    for (const car of this.states.values()) {
      const {x,z,yaw}=this.poseAt(car,now);
      this.transform.compose(this.pose.set(x,.06,z),this.rotation.setFromAxisAngle(up,yaw),this.scale);
      this.meshes.forEach((mesh,k)=>{
        const parts=body[k][2];
        parts.forEach(([a,b,c,w,h,d,roll],i)=>{
          const slot=index*parts.length+i;
          mesh.setMatrixAt(slot,matrix(a*car.width,b,c*car.length,w*car.width,h,d*car.length,0,roll).premultiply(this.transform));
          if (body[k][3]) mesh.setColorAt(slot,color.set(car.paint));
        });
      });
      index++;
    }
    for (const mesh of this.meshes) {
      mesh.instanceMatrix.needsUpdate=true;
      if (mesh.instanceColor) mesh.instanceColor.needsUpdate=true;
    }
  }
}

function renderClosure(scene,network) {
  const groups=new Map();
  let current=null;
  return id=>{
    if (id===current) return;
    if (groups.has(current)) groups.get(current).visible=false;
    current=id;
    if (!id) return;
    if (groups.has(id)) { groups.get(id).visible=true; return; }
    const lane=network.lanes.find(l=>l.id===id);
    if (!lane) return;
    const group=new T.Group();
    groups.set(id,group);
    scene.add(group);
    const tint=[], marks=[], cones=[];
    ribbon(tint,lane.points,lane.width*.88,.11);
    const mat=new T.MeshBasicMaterial({color:0xe69645,transparent:true,opacity:.37,side:T.DoubleSide});
    surface(group,tint,mat);
    for (const [x,z,,,n,dx,dz] of segments(lane.points)) {
      for (let s=2;s<n-2;s+=5) {
        const a=x+s*dx,b=z+s*dz;
        ribbon(marks,[[a+.89*dz,b-.89*dx],[a+1.35*dx-.89*dz,b+1.35*dz+.89*dx]],.29,.14);
        cones.push([a-.87*dz,.49,b+.87*dx,.42,.98,.42]);
      }
    }
    surface(group,marks,light(0xffdd9e));
    batch(group,cone,light(0xfaba69),cones);
  };
}

export function createScene(host,network) {
  const scene=new T.Scene();
  scene.background=new T.Color(0x15233d);
  scene.fog=new T.Fog(0x253651,450,1060);
  const renderer=new T.WebGLRenderer({antialias:true,powerPreference:'high-performance'});
  renderer.setClearColor(scene.background);
  host.prepend(renderer.domElement);
  const camera=new T.PerspectiveCamera(43,1,.6,1600);
  const orbit=new OrbitControls(camera,renderer.domElement);
  orbit.enableDamping=true;
  orbit.dampingFactor=.12;
  orbit.maxPolarAngle=Math.PI*.46;
  orbit.minDistance=23;
  orbit.maxDistance=990;
  scene.add(new T.HemisphereLight(0xd5e4ff,0x9b8d7e,2.25));
  const moon=new T.DirectionalLight(0xffe4bc,1.45);
  moon.position.set(-165,235,105);
  scene.add(moon);
  const ground=new T.Mesh(new T.PlaneGeometry(3000,3000),matte(0x343f4d));
  ground.rotateX(-Math.PI/2);
  scene.add(ground);
  districtRoads(scene,network);
  const glows=city(scene,network);
  const signal=installSignals(scene,network);
  const cars=new Cars(scene);
  const closure=renderClosure(scene,network);
  const labels=Object.entries(network.junctions).map(([id,{center}])=>{
    const el=document.createElement('span');
    el.className='point';
    el.textContent=id;
    host.append(el);
    return [el,new T.Vector3(center[0],5.8,center[1])];
  });
  let quality='medium', view=null;
  const approach=new T.Vector3(), offset=new T.Vector3(), projection=new T.Vector3();
  const presets={
    overview:{at:[10,-4],offset:[145,310,356]},
    ...Object.fromEntries(Object.entries(network.junctions).map(([k,v])=>[k,{at:v.center,offset:[41,63,73]}]))
  };
  function focus(name, immediate=false) {
    const {at,offset}=presets[name];
    view={target:new T.Vector3(at[0],0,at[1]),camera:new T.Vector3(offset[0]+at[0],offset[1],offset[2]+at[1])};
    if (immediate) {
      camera.position.copy(view.camera);
      orbit.target.copy(view.target);
      orbit.update();
      view=null;
    }
  }
  orbit.addEventListener('start',()=>{view=null;});
  function size() {
    const {clientWidth:w,clientHeight:h}=host;
    if (!w || !h) return;
    renderer.setPixelRatio(quality==='low'?.82:Math.min(devicePixelRatio,1.2));
    renderer.setSize(w,h,false);
    camera.aspect=w/h;
    camera.updateProjectionMatrix();
  }
  new ResizeObserver(size).observe(host);
  focus('overview',true);
  return {
    focus,
    setQuality(value) {
      quality=value;
      if (glows) glows.visible=value==='medium';
      size();
    },
    accept(frame,now,interval) { cars.accept(frame,now,interval); signal(frame.junctions); closure(frame.closed_lane); },
    render(now) {
      if (view) {
        orbit.target.lerp(view.target,.13);
        camera.position.lerp(view.camera,.13);
        if (camera.position.distanceTo(view.camera)<.2) view=null;
      }
      orbit.update();
      cars.render(now);
      renderer.render(scene,camera);
      camera.getWorldDirection(approach);
      for (const [el,point] of labels) {
        offset.copy(point).sub(camera.position);
        const p=projection.copy(point).project(camera);
        el.hidden=offset.dot(approach)<0 || Math.abs(p.x)>1 || Math.abs(p.y)>1;
        if (!el.hidden) {
          el.style.left=`${(p.x+1)*50}%`;
          el.style.top=`${(1-p.y)*50}%`;
        }
      }
    }
  };
}
