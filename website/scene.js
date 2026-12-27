import * as T from 'three'
import gsap from 'gsap'

// Coordinates are in portrait-plane units. z points toward the viewer.
export function create(canvas, running, prices) {
 const pts=[],col=[],kind=[],size=[],seed=[]
 let rnd=171
 const R=()=> (rnd=rnd*16807%2147483647)/2147483647
 const tau=2*Math.PI,s=Math.sin,c=Math.cos
 function push(x,y,z,k,a,d=1){
   pts.push(x,y,z);kind.push(k);size.push(d);seed.push(R()*tau)
   let warm=k===1? .35+.3*s(y*.023+x*.017) : .3+.4*c(x*.01)
   col.push(a,k===0?a*.93:a*(.33+.32*warm),k===0?a*.87:a*.14)
 }
 // A continuous palm/forearm and individually tapered, flexed digits.
 function limb(path,steps,around,shade){
   const v=path.map(p=>new T.Vector3(...p)),curve=new T.CatmullRomCurve3(v)
   for(let i=0;i<steps;i++){
     let u=i/steps,f=u*(v.length-1),j=Math.floor(f),l=f-j
     let p=curve.getPoint(u),t=curve.getTangent(u)
     let h=new T.Vector3(-t.y,t.x,0).normalize(),w=new T.Vector3().crossVectors(t,h)
     let radius=path[j][3]*(1-l)+path[j+1][3]*l,depth=path[j][4]*(1-l)+path[j+1][4]*l
     for(let k=0;k<around;k++){
       let theta=tau*(k+R()*.52)/around+.27*s(u*9)+.12*s(4*u+3*k/around)
       let b=s(theta),a=c(theta), fuzz=R()<.055?R()*20:1.35
       let q=p.clone().addScaledVector(h,a*radius).addScaledVector(w,b*depth)
       let intensity=(.14+.56*Math.abs(a)**4+.26*Math.max(0,-a)+.16*b)*(.25+R()*.89)*shade
       if(b<0)intensity*=.39
       push(q.x+(R()-.5)*fuzz,q.y+(R()-.5)*fuzz,q.z,0,intensity, .65+R()*1.4)
     }
   }
 }
 limb([[492,362,0,76,98],[365,291,0,66,79],[243,227,0,53,67],[155,194,0,49,58],[100,184,0,61,84],[37,180,0,64,105],[-22,175,0,47,109],[-69,170,0,33,96],[-88,167,0,14,70]],400,160,1)
 limb([[-15,164,-78,32,38],[-90,123,-91,20,22],[-144,69,-90,15,17],[-161,26,-85,12,15],[-165,16,-84,3,4]],151,59,1.05)
 limb([[-32,165,-32,31,33],[-122,137,-40,22,22],[-192,85,-42,17,20],[-222,34,-34,13,16],[-231,26,-31,4,5]],165,62,1.25)
 limb([[-37,176,19,32,32],[-137,158,13,22,24],[-218,114,20,18,21],[-259,66,24,14,15],[-269,59,22,3,4]],175,64,1.45)
 limb([[-25,198,72,33,29],[-119,186,81,19,20],[-187,166,88,15,16],[-232,137,87,10,13],[-240,135,88,3,3]],135,59,1.2)
 limb([[138,186,26,42,45],[78,170,75,45,50],[18,138,106,32,37],[-14,91,122,23,24],[-61,62,137,16,20],[-72,62,138,5,6]],175,76,1.6)
 // Orb and fine latitude traces
 for(let i=0;i<24500;i++){
   let a=R()*tau,v=2*R()-1,b=Math.sqrt(1-v*v),r=119+(R()-.5)*4
   if(i<12000){v=Math.round(v*19)/19;b=Math.sqrt(1-v*v)}
   let x=b*c(a),z=b*s(a)
   push(r*x,r*v,z*r,1,(.12+.61*(1-Math.abs(z))**3)*(.32+R()),1.3)
 }
 for(let j=0;j<3;j++)for(let i=0;i<1320;i++){
   let a=tau*i/1320,r=164+j*27,h=r*c(a),v=39*s(a),t=-.31+j*.24
   push(h*c(t)-v*s(t),h*s(t)+v*c(t),r*s(a),2,(.08+.6*R())*(.6+.4*c(a+j)),1.25)
 }
 for(let i=0;i<2700;i++)push((R()-.5)*830,(R()-.5)*760,(R()-.5)*300,3,R()**2*.74,1+R()*2)
 // Match the chart's 600 by 154 viewBox and its 16px vertical inset.
 const low=Math.min(...prices),range=Math.max(...prices)-low||1
 const line=new Float32Array(size.length*2)
 for(let i=0;i<size.length;i++){
   const f=R()*(prices.length-1),j=Math.floor(f)
   const value=prices[j]+(prices[j+1]-prices[j])*(f-j)
   line[i*2]=600*f/(prices.length-1)-300
   line[i*2+1]=61-122*(value-low)/range+(R()-.5)*(R()**3*26+1.4)
 }
 const mouse={x:0,y:0,burst:0},target={x:0,y:0}
 let canvas2d,renderer,scene,camera,uniforms,geo,mat
 try {
   if(!canvas.getContext('webgl2',{alpha:true,antialias:true})) throw Error()
   renderer=new T.WebGLRenderer({canvas,alpha:true,antialias:true})
   scene=new T.Scene();camera=new T.OrthographicCamera(-390,390,360,-360,1,2000);camera.position.z=1000
   geo=new T.BufferGeometry()
   for(const [name,values,n] of [['position',pts,3],['tone',col,3],['part',kind,1],['diam',size,1],['seed',seed,1]]) geo.setAttribute(name,new T.Float32BufferAttribute(values,n))
   geo.setAttribute('destination',new T.BufferAttribute(line,2))
   uniforms={merge:{value:0},time:{value:0},pointer:{value:new T.Vector2()},burst:{value:0},scale:{value:1}}
   mat=new T.ShaderMaterial({uniforms,transparent:true,depthWrite:false,blending:T.AdditiveBlending,
   vertexShader:`
   attribute float part,diam,seed; attribute vec3 tone; attribute vec2 destination; uniform float merge;
   varying vec3 v; uniform float time,burst,scale; uniform vec2 pointer;
   mat2 turn(float a){return mat2(cos(a),sin(a),-sin(a),cos(a));}
   void main(){
    vec3 p=position;
    if(part==0.){
      p.yz=turn(.24*pointer.y+.052*sin(time*.64))*p.yz;
      p.xz=turn(.25*pointer.x+.04*sin(time*.37))*p.xz;
      p.y+=5.*sin(.87*time);
    }else if(part<3.){
      if(part==1.){p.xz=turn(time*.17+pointer.x*.5)*p.xz;p.xy=turn(-.23)*p.xy;}
      else p.xy=turn(.16*sin(time*.4+seed*.001)+pointer.y*.23)*p.xy;
      p.xy+=vec2(-27.+pointer.x*14.,-88.+9.*sin(time)+pointer.y*12.);
    }else{p.y+=23.*sin(time*.48+seed);p.x+=20.*cos(time*.37+seed);}
    p+=burst*vec3(sin(seed*43.+time),cos(seed*15.+time),sin(seed*7.))* (65.+27.*seed);
    v=tone*(.84+.22*sin(time*1.9+seed))*(1.-burst*.36);
    float t=smoothstep(0.,1.,clamp(merge*1.25-seed*.0395,0.,1.));
    p.xy=mix(p.xy,destination,t);
    p.y+=sin(t*3.14159)*sin(destination.x*.014+time*.55+seed*.15)*42.;
    v=mix(v,vec3(.105,.092,.098),t);
    gl_Position=projectionMatrix*modelViewMatrix*vec4(p.x,-p.y,p.z,1.);
    gl_PointSize=max(1.,diam*scale);
   }`,fragmentShader:`
   varying vec3 v;
   void main(){float d=length(gl_PointCoord-.5);gl_FragColor=vec4(v,1.-smoothstep(.18,.51,d));}`})
   scene.add(new T.Points(geo,mat))
 }catch(err){canvas2d=canvas.getContext('2d')}
 let time=0,prev=0,frame,visible=true,dirty=true
 const hero=canvas.closest('.hero'),stage=canvas.parentElement
 const reduced=matchMedia('(prefers-reduced-motion: reduce)')
 let merge=0,lastProgress=-1,baseX,baseY
 const ease=t=>{t=Math.min(1,Math.max(0,t));return t*t*(3-2*t)}
 const markets=document.getElementById('markets'), chart=markets.querySelector('.bigchart')
 const actions=hero.querySelector('.actions')
 let progress,velocity=0,lastTick=0,end,endX,endY,scale
 function measure(){
   const box=chart.getBoundingClientRect()
   end=Math.max(1,markets.getBoundingClientRect().top+window.scrollY)
   endX=box.left+box.width/2
   endY=window.scrollY+box.top+box.height/2
   scale=780*box.width/(600*canvas.clientWidth)
   lastProgress=-1
 }
 function updateHero(now){
   const scroll=Math.max(0,window.scrollY)
   const enabled=running.current&&!reduced.matches
   const goal=enabled?Math.min(1,scroll/end):0
   const dt=(now-lastTick)/1000
   lastTick=now
   // Exact critically damped response. Wheel steps ease into place without overshoot.
   if(progress===undefined||!enabled||dt>.4||scroll>end+120){
     progress=goal;velocity=0
   }else if(progress!==goal||velocity){
     const rate=16,offset=progress-goal,k=velocity+rate*offset,decay=Math.exp(-rate*dt)
     progress=goal+(offset+k*dt)*decay
     velocity=(velocity-rate*k*dt)*decay
     if(Math.abs(progress-goal)<.00015&&Math.abs(velocity)<.004){progress=goal;velocity=0}
   }
   const p=progress
   if(p===lastProgress&&scroll===lastScroll)return
   lastScroll=scroll
   if(p===1&&lastProgress===1)return
   lastProgress=p
   // Interpolate in viewport space, then meet the chart in document space.
   const enter=ease(p/.72),land=ease((p-.48)/.43)
   const lag=enabled?Math.min(scroll,end)-p*end:0
   const x=baseX+(endX-baseX)*ease(p/.91)
   const y=(baseY+(innerHeight*.44-baseY)*enter)*(1-land)+land*(endY-p*end+Math.min(0,end-scroll))
   const zoom=1+.065*Math.sin(Math.PI*ease(p/.91))+(scale-1)*land
   merge=ease((p-.055)/.79)
   const style=hero.style
   style.setProperty('--flight','translate3d('+(x-baseX)+'px,'+(enabled?y+scroll-baseY:0)+'px,0) scale('+zoom+')')
   style.setProperty('--lift',(lag-64*enter)+'px')
   style.setProperty('--copy',1-ease((p-.045)/.37))
   style.setProperty('--hand',(1-.73*ease((p-.28)/.33)+.38*ease((p-.66)/.23))*(1-ease((p-.89)/.11)))
   style.setProperty('--line',1-ease((p-.025)/.32))
   stage.style.pointerEvents=p>.12?'none':''
   actions.style.pointerEvents=p>.43?'none':''
   dirty=true
 }
 let lastScroll=-1
 function resize(){
   hero.style.removeProperty('--flight')
   const box=stage.getBoundingClientRect()
   baseX=box.left+box.width/2
   baseY=box.top+window.scrollY+box.height/2
   measure()
   let n=Math.max(550,Math.round(canvas.clientWidth*Math.min(1.6,devicePixelRatio)))
   if(renderer){renderer.setSize(n,n*720/780,false);uniforms.scale.value=n/780*1.25}
   else {canvas.width=n;canvas.height=n*720/780}
   dirty=true
 }
 function render(){
   const spread=mouse.burst+.16*s(Math.PI*merge)
   if(renderer){
     uniforms.merge.value=merge;uniforms.time.value=time; uniforms.pointer.value.set(mouse.x,mouse.y);uniforms.burst.value=spread
     renderer.render(scene,camera)
   }else if(canvas2d){
     let ctx=canvas2d,n=canvas.width/780
     ctx.setTransform(n,0,0,n,390*n,360*n);ctx.clearRect(-390,-360,780,720);ctx.fillStyle='#ff985a';ctx.globalCompositeOperation='lighter'
     for(let i=0;i<size.length;i+=2){
       let x=pts[i*3],y=pts[i*3+1],z=pts[i*3+2],k=kind[i],d=size[i]
       if(k===0){x+=mouse.x*z*.22;y+=mouse.y*z*.2+5*s(.87*time)}
       else if(k<3){if(k===1)x=x*c(time*.16)+z*s(time*.16);x+=-27+14*mouse.x;y+=-88+9*s(time)+12*mouse.y}
       else y+=20*s(time*.6+seed[i])
       const t=ease(merge*1.25-seed[i]*.0395)
       x=(x+spread*170*s(seed[i]*3+time))*(1-t)+line[2*i]*t
       y=(y+spread*160*c(seed[i]*7+time))*(1-t)+line[2*i+1]*t+42*s(t*Math.PI)*s(line[i*2]*.014+time*.55+seed[i]*.15)
       ctx.fillStyle=k===0?"#fff3e7":"#ff7a35";ctx.globalAlpha=Math.min(1,col[i*3]*.69*(1-t)+.06*t)
       ctx.fillRect(x,y,d,d)
     }
   }
 }
 function loop(now){
   frame=requestAnimationFrame(loop)
   if(!visible)return
   updateHero(now)
   if(((!running.current||lastProgress===1)&&!dirty)||(!renderer&&now-prev<31))return
   const follow=1-Math.exp(-.005*(now-prev))
   time+=Math.min(.055,(now-prev)/1000);prev=now;dirty=false
   mouse.x+=(target.x-mouse.x)*follow;mouse.y+=(target.y-mouse.y)*follow
   render()
 }
 function move(e){target.x=e.clientX/innerWidth*2-1;target.y=e.clientY/innerHeight*2-1}
 function burst(){if(running.current)gsap.fromTo(mouse,{burst:0},{burst:1,duration:.75,yoyo:true,repeat:1,ease:'power2.inOut',overwrite:true})}
 let obs=new IntersectionObserver(([entry])=>visible=entry.isIntersecting,{rootMargin:"100% 0px"})
 const layout=new ResizeObserver(measure)
 for(const el of [hero,chart,markets,hero.nextElementSibling])layout.observe(el)
 obs.observe(hero);resize();loop(performance.now());window.addEventListener('resize',resize);window.addEventListener('pointermove',move);canvas.parentElement.onclick=burst
 return ()=>{gsap.killTweensOf(mouse);obs.disconnect();layout.disconnect();cancelAnimationFrame(frame);window.removeEventListener('pointermove',move);window.removeEventListener('resize',resize);renderer?.dispose();geo?.dispose();mat?.dispose()}
}
