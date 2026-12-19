/* Metric, local-plane sketching. Not a survey, legal entitlement or road design. */
const R=6378137, RAD=Math.PI/180, EPS=1e-7;
const clamp=(v,lo,hi)=>Math.min(hi,Math.max(lo,v));
const cross=(a,b,c)=>(b[0]-a[0])*(c[1]-a[1])-(b[1]-a[1])*(c[0]-a[0]);
const dot=(a,b,c)=>(a[0]-c[0])*(b[0]-c[0])+(a[1]-c[1])*(b[1]-c[1]);
const area=poly=>Math.abs(poly.reduce((s,p,i)=>{const q=poly[(i+1)%poly.length];return s+p[0]*q[1]-q[0]*p[1]},0))/2;
const dist=(p,a,b)=>{const l=(b[0]-a[0])**2+(b[1]-a[1])**2; const t=l?clamp(dot(p,b,a)/l,0,1):0;return Math.hypot(p[0]-a[0]-t*(b[0]-a[0]),p[1]-a[1]-t*(b[1]-a[1]))};
function inside(p,ring){let hit=false;for(let i=0,j=ring.length-1;i<ring.length;j=i++){const a=ring[i],b=ring[j];if(dist(p,a,b)<EPS)return false;if((a[1]>p[1])!==(b[1]>p[1])&&p[0]<(b[0]-a[0])*(p[1]-a[1])/(b[1]-a[1])+a[0])hit=!hit}return hit}
const on=(p,a,b)=>Math.abs(cross(a,b,p))<EPS&&dist(p,a,b)<EPS;
function intersects(a,b,c,d){const x=cross(a,b,c),y=cross(a,b,d),z=cross(c,d,a),w=cross(c,d,b);return ((x>EPS&&y< -EPS||x< -EPS&&y>EPS)&&(z>EPS&&w< -EPS||z< -EPS&&w>EPS))||on(c,a,b)||on(d,a,b)||on(a,c,d)||on(b,c,d)}
const rect=(x,y,w,h)=>[[x,y],[x+w,y],[x+w,y+h],[x,y+h]];
/** Reject any shape outside parcel, crossing a boundary, or within assumed buffer. */
export function rectFits(quad,ring,buffer=0){
 if(!quad.every(p=>inside(p,ring)))return false;
 for(let i=0;i<ring.length;i++){const a=ring[i],b=ring[(i+1)%ring.length];for(let j=0;j<4;j++){const c=quad[j],d=quad[(j+1)%4];if(intersects(a,b,c,d))return false;if(buffer>0&&Math.min(dist(a,c,d),dist(b,c,d),dist(c,a,b),dist(d,a,b))<buffer-EPS)return false}}
 return true;
}
export function createLocalFrame(geometry){
 if(geometry?.type!=='Polygon'||geometry.coordinates?.length!==1)throw Error('รองรับ Polygon วงเดียวเท่านั้น (ไม่รองรับช่องว่างภายใน)');
 let coords=geometry.coordinates[0];if(!Array.isArray(coords)||coords.length<4||coords.length>1001)throw Error('ขอบเขตไม่ถูกต้องหรือมีจุดมากเกินไป');
 if(coords.some(p=>!Array.isArray(p)||p.length<2||!Number.isFinite(p[0])||!Number.isFinite(p[1])||Math.abs(p[0])>180||Math.abs(p[1])>85))throw Error('พิกัดไม่ถูกต้อง');
 if(coords[0][0]!==coords.at(-1)[0]||coords[0][1]!==coords.at(-1)[1])throw Error('ขอบเขตไม่ปิด'); coords=coords.slice(0,-1);
 const lon=coords.reduce((s,p)=>s+p[0],0)/coords.length,lat=coords.reduce((s,p)=>s+p[1],0)/coords.length;
 const k=R*RAD, kx=k*Math.cos(lat*RAD),ring=coords.map(p=>[(p[0]-lon)*kx,(p[1]-lat)*k]);
 if(Math.max(...ring.map(p=>Math.hypot(...p)))>15000||area(ring)<1)throw Error('แปลงใหญ่เกินขอบเขตการประมาณแบบท้องถิ่น หรือพื้นที่เป็นศูนย์');
 for(let i=0;i<ring.length;i++){if(Math.hypot(ring[i][0]-ring[(i+1)%ring.length][0],ring[i][1]-ring[(i+1)%ring.length][1])<EPS)throw Error('ขอบเขตมีจุดซ้ำ');for(let j=i+2;j<ring.length;j++){if(i===0&&j===ring.length-1)continue;if(intersects(ring[i],ring[(i+1)%ring.length],ring[j],ring[(j+1)%ring.length]))throw Error('ขอบเขตตัดตัวเอง')}}
 return {ring,area:area(ring),toLngLat:p=>[lon+p[0]/kx,lat+p[1]/k],center:[lon,lat]};
}
export const defaults={width:10,depth:20,road:8,buffer:1,rotation:0,shiftX:0,shiftY:0,parkPct:5};
export function generateLayout(frame,input={},overrides={}){
 const p={...defaults,...input};for(const [key,min,max] of [['width',3,60],['depth',5,100],['road',3,30],['buffer',0,30],['rotation',0,359],['shiftX',0,100],['shiftY',-100,100],['parkPct',0,50]]){
  if(!Number.isFinite(p[key]))throw Error('ค่าควบคุมไม่ถูกต้อง: '+key);p[key]=clamp(p[key],min,max)}
 const angle=p.rotation*RAD,c=Math.cos(angle),s=Math.sin(angle),rot=([x,y])=>[x*c-y*s,x*s+y*c],inv=([x,y])=>[x*c+y*s,-x*s+y*c];
 const ring=frame.ring.map(inv),minX=Math.min(...ring.map(v=>v[0])),maxX=Math.max(...ring.map(v=>v[0])),minY=Math.min(...ring.map(v=>v[1])),maxY=Math.max(...ring.map(v=>v[1]));
 const lots=[],roads=[];let scans=0,truncated=false,started=false;
 const step=2*p.depth+p.road, margin=p.buffer+.05;
 // A single internal spine joins the parallel road branches. No claim of public access.
 const spineX=minX+margin+Math.max(0,p.shiftX); const startY=minY+margin+p.shiftY;
 const add=(arr,id,quad,kind,a)=>arr.push({id,quad:quad.map(rot),kind,area:a});
 const limit=Math.min(12000,Math.max(80,Math.floor(240000/ring.length)));
 for(let row=Math.max(0,Math.floor((minY-startY)/step));startY+row*step+step<=maxY+EPS;row++){
  if(++scans>limit){truncated=true;break} const y=startY+row*step;
  const q=rect(spineX,y,p.road,step);
  if(!rectFits(q,ring,p.buffer)){if(started)break;continue}
  started=true;add(roads,'spine-'+row,q,'road',p.road*step);
  for(let col=0;spineX+p.road+(col+1)*p.width<=maxX+EPS;col++){
   if(++scans>limit||lots.length>=600){truncated=true;break}
   const x=spineX+p.road+col*p.width, r=rect(x,y+p.depth,p.width,p.road);
   if(!rectFits(r,ring,p.buffer))break;
   add(roads,`road-${row}-${col}`,r,'road',p.width*p.road);
   for(const [side,py] of [['a',y],['b',y+p.depth+p.road]]){
    const l=rect(x,py,p.width,p.depth);if(rectFits(l,ring,p.buffer))add(lots,`lot-${row}-${col}-${side}`,l,'lot',p.width*p.depth);
   }
  }
  if(truncated)break;
 }
 // Reserve a user-defined percentage of total site by converting generated lots.
 // This is an illustrative design target, NOT a statutory park formula.
 const parkTarget=frame.area*p.parkPct/100;
 let assigned=0; const defaultPark=new Set();
 for(const l of [...lots].sort((a,b)=>a.id.localeCompare(b.id,undefined,{numeric:true}))){if(assigned+EPS>=parkTarget)break;defaultPark.add(l.id);assigned+=l.area}
 const parcels=lots.map(l=>({...l,kind:overrides[l.id]&&['lot','park','reserve'].includes(overrides[l.id])?overrides[l.id]:defaultPark.has(l.id)?'park':'lot'}));
 const sum=(kind)=>parcels.filter(l=>l.kind===kind).reduce((a,l)=>a+l.area,0);
 const saleable=sum('lot'),park=sum('park'),roadArea=roads.reduce((a,l)=>a+l.area,0),reserve=sum('reserve');
 const other=Math.max(0,frame.area-saleable-park-roadArea-reserve);
 return {boundary:frame.ring,params:p,lots:parcels,roads,area:frame.area,saleable,park,roadArea,reserve,other,parkTarget,units:parcels.filter(l=>l.kind==='lot').length,truncated,scans};
}
export function exportLayout(frame,layout){
 const feature=(l)=>{const ring=l.quad.map(frame.toLngLat);return {type:'Feature',properties:{id:l.id,kind:l.kind,area_m2:l.area,illustrative:true},geometry:{type:'Polygon',coordinates:[[...ring,ring[0]]]}}};
 return {type:'FeatureCollection',features:[...layout.roads,...layout.lots].map(feature),properties:{illustrative:true,params:layout.params,area_m2:layout.area,saleable_m2:layout.saleable,park_m2:layout.park,road_area_m2:layout.roadArea,units:layout.units}};
}

/** Try four orientations of the longest boundary edge, with a modest offset.
 * Heuristic starter, not global optimization. */
export function suggestLayout(frame,params={}){
 const ring=frame.ring; let longest=0,angle=0;
 for(let i=0;i<ring.length;i++){const a=ring[i],b=ring[(i+1)%ring.length],dx=b[0]-a[0],dy=b[1]-a[1],l=Math.hypot(dx,dy);if(l>longest){longest=l;angle=Math.atan2(dy,dx)/RAD-90}}
 let best=null; for(const turn of [0,90,180,270]){const rotation=(Math.round(angle+turn)%360+360)%360;for(const shiftX of [0,Math.min(30,(params.width||defaults.width))]){const trial=generateLayout(frame,{...params,rotation,shiftX,shiftY:0});if(!best||trial.units>best.units||(trial.units===best.units&&trial.roadArea<best.roadArea)){best=trial}if(trial.truncated)return best.params}}
 return best?.params||{...defaults,...params};
}
