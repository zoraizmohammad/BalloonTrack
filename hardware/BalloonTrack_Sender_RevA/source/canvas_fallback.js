// Offline 2D renderer for environments without WebGL. Uses the same CAD mesh and pose transforms.
function renderLabels(){
 $('labels').innerHTML='';if(!$('labelsToggle').checked||$('isolate').checked)return;
 for(let item of[['Yaw bearing / drive',[0,-90,62],'fixed'],['Pitch pivot · z 330',[0,105,330],'yaw'],['Photo-estimate Sender',[10,24,403],'pitch'],['Pi + ESP32',[-180,148,55],'fixed'],['C270 + SEN0581',[188,95,174],'fixed']]){
  let q=project(apply(gm(item[2]),item[1]));if(q[2]>0&&q[0]>0&&q[0]<C.clientWidth&&q[1]>40&&q[1]<C.clientHeight-20){let el=document.createElement('div');el.className='label3d';el.textContent=item[0];el.style.left=q[0]+'px';el.style.top=q[1]+'px';$('labels').append(el);}
 }
}
function drawCanvas(){
 const ctx=C.getContext('2d'),dpr=Math.min(devicePixelRatio||1,2),W=C.clientWidth,H=C.clientHeight;
 C.width=Math.round(W*dpr);C.height=Math.round(H*dpr);ctx.setTransform(dpr,0,0,dpr,0,0);ctx.fillStyle='#eff5f8';ctx.fillRect(0,0,W,H);
 const eye=[target[0]+dist*Math.cos(el)*Math.cos(az),target[1]+dist*Math.cos(el)*Math.sin(az),target[2]+dist*Math.sin(el)],eyeDir=V3.norm(V3.sub(eye,target));VP=mul(persp(W/H),view(eye,target));
 function ln(points,col,width=1){ctx.strokeStyle=col;ctx.lineWidth=width;ctx.beginPath();points.map(project).forEach((p,i)=>i?ctx.lineTo(p[0],p[1]):ctx.moveTo(p[0],p[1]));ctx.stroke();}
 for(let j=-300;j<=300;j+=50){ln([[j,-300,-13],[j,300,-13]],'#d8e3e9');ln([[-300,j,-13],[300,j,-13]],'#d8e3e9');}
 let faces=[];const light=V3.norm([.4,-.5,1]);
 for(let i=0;i<parts.length;i++){
  let p=parts[i];if(!visible(p,i))continue;let m=partMatrix(p),wv=p.vertices.map(v=>apply(m,v).slice(0,3)),sv=wv.map(project),c=(i===chosen?[.95,.71,.25]:rgb(p.color)).map(x=>x*255);
  for(let t of p.triangles){let n=V3.norm(V3.cross(V3.sub(wv[t[1]],wv[t[0]]),V3.sub(wv[t[2]],wv[t[0]])));if(V3.dot(n,eyeDir)<=0)continue;let shade=.69+.31*Math.max(0,V3.dot(n,light));faces.push({p:t.map(k=>sv[k]),d:t.reduce((s,k)=>s+sv[k][2],0)/3,c:'rgb('+c.map(v=>Math.round(v*shade)).join(',')+')',a:p.kind==='payload'&&$('ghost').checked?.25:1});}
 }
 faces.sort((a,b)=>b.d-a.d);for(let f of faces){ctx.globalAlpha=f.a;ctx.fillStyle=f.c;ctx.beginPath();ctx.moveTo(f.p[0][0],f.p[0][1]);ctx.lineTo(f.p[1][0],f.p[1][1]);ctx.lineTo(f.p[2][0],f.p[2][1]);ctx.closePath();ctx.fill();ctx.strokeStyle=f.c;ctx.lineWidth=.4;ctx.stroke();}ctx.globalAlpha=1;
 if($('wires').checked&&!$('isolate').checked)for(let w of DATA.wires){let ps=w.points.map(a=>apply(gm(a.group),a.p).slice(0,3));ln(ps,w.color,2);}
 renderLabels();$('yv').textContent=Math.round(yaw*180/Math.PI)+'°';$('pv').textContent=Math.round(pitch*180/Math.PI)+'°';$('poseNote').textContent=ex>0?'Exploded positions are assembly illustrations, not valid operating poses.':'360° slider span is a geometric preview, not approval for endless rotation.';window.BALLOONTRACK_READY=true;window.BALLOONTRACK_RENDERED=true;
}
