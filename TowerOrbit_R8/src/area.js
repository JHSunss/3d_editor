/* R6 web quadrature for the analytic tower generator. Reference archives are scored in Python.
   The full triangle buffers are read-only. The derivative weights apply to targets only. */
(function(G){
"use strict";
const A=G.Tower,{add,sub,mul,unit,dot,dist,random}=A;
function arrays(n){
 return {P:new Float64Array(n*3),N:new Float64Array(n*3),face:new Int32Array(n),
   object:new Int32Array(n),zone:new Int32Array(n),keep:new Uint8Array(n).fill(1),fin:new Uint8Array(n)}
}
function clusters(s,m,gap=.020){
 const banks=[],by=new Map(),fac=new Float64Array(m.owner.length).fill(1),stamp=new Int32Array(m.owner.length).fill(-1);
 for(let i=0;i<s.parts.length;i++){
   const p=s.parts[i],box=p.shapes[0];
   if(!["radio","panel"].includes(p.kind)||p.shapes.length<6)continue;
   if(p.shapes.some(q=>q.kind!=="box")||p.shapes.length*12!==m.fo[i+1]-m.fo[i])throw Error("箱体组件必须由箱形实体构成");
   const rows=new Map(),axis=box.ax[1];
   for(let j=1;j<p.shapes.length;j++){
     const q=p.shapes[j];
     if(q.d[1]>.0082)continue;
     const key=[...q.d,dot(q.c,box.ax[0]),dot(q.c,box.ax[2])].map(x=>Math.round(x*1e5)).join(";");
     if(!rows.has(key))rows.set(key,[]);
     rows.get(key).push({q,start:m.fo[i]+j*12,y:dot(q.c,axis)});
   }
   for(const row of rows.values()){
     row.sort((a,b)=>a.y-b.y);
     for(let a=0;a<row.length;){
       let b=a;
       const w=row[a].q.d[1];
       while(b+1<row.length&&row[b+1].y-row[b].y<=w+gap+1e-8)b++;
       if(b-a+1>=5){
          const bankId=banks.length,q=row[a].q;
          const normal=mul(box.ax[0],dot(sub(q.c,box.c),box.ax[0])>=0?1:-1);
          const lo=row[a].y-w/2,hi=row[b].y+w/2;
          const desc={i,key:p.id,lo,hi,normal,e:axis,z:box.ax[2],centerZ:dot(q.c,box.ax[2]),halfZ:q.d[2]/2,
                       base:dot(q.c,normal)-q.d[0]/2,depth:q.d[0],n:b-a+1,w,maxGap:0};
          banks.push(desc);
          if(!by.has(i))by.set(i,[]);
          by.get(i).push(desc);
          for(let j=a;j<=b;j++){
             const L=j>a?Math.max(0,row[j].y-row[j-1].y-w):0;
             const R=j<b?Math.max(0,row[j+1].y-row[j].y-w):0;
             desc.maxGap=Math.max(desc.maxGap,L,R);
             const span=1+.5*(L+R)/w;
             for(let v=0;v<12;v++){
               const f=row[j].start+v;
               stamp[f]=bankId;
               // Only the two furthest lateral walls count. The tips and ends represent the pitch.
               fac[f]=v<2?Number(j===a):v===4||v===5?Number(j===b):span;
             }
          }
       }
       a=b+1;
     }
   }
 }
 return {banks,by,fac,stamp,gap};
}
function prepare(s,m,gap=.020){
 const weights=clusters(s,m,gap);
 const n=m.owner.length,V=m.V,F=m.F;
 const score=new Float64Array(n),key=new Float64Array(n*6),sort=Array.from({length:7},()=>[]);
 for(let f=0;f<n;f++){
    const i=3*F[3*f],j=3*F[3*f+1],k=3*F[3*f+2];
    for(let a=0;a<3;a++){
      key[6*f+a]=V[i+a]+V[j+a]+V[k+a];key[6*f+a+3]=Math.min(V[i+a],V[j+a],V[k+a]);
    }
    const ax=V[j]-V[i],ay=V[j+1]-V[i+1],az=V[j+2]-V[i+2],bx=V[k]-V[i],by=V[k+1]-V[i+1],bz=V[k+2]-V[i+2];
    const x=ay*bz-az*by,y=az*bx-ax*bz,z=ax*by-ay*bx;
    score[f]=.5*Math.sqrt(x*x+y*y+z*z);
    if(score[f]>1e-14)sort[s.parts[m.owner[f]].zone].push(f);
 }
 const ranks=A.canonicalOrder?.(s,m,key);
 const cmp=ranks?((a,b)=>ranks[a]-ranks[b]):(a,b)=>{a*=6;b*=6;return key[a+2]-key[b+2]||key[a]-key[b]||key[a+1]-key[b+1]||
          key[a+5]-key[b+5]||key[a+3]-key[b+3]||key[a+4]-key[b+4]};
 sort.forEach(q=>q.sort(cmp));
 return {weights,score,sort,cmp,m,s,ranks};
}
function weightsFor(b,ix,macro){
 const idx=[],cdf=[];let total=0;
 for(const k of ix){
   const w=b.score[k]*(macro?b.weights.fac[k]:1);
   if(w<=1e-14)continue;
   total+=w;idx.push(k);cdf.push(total)
 }
 if(!idx.length)throw Error("评价区域内没有可以抽样的实体");
 return {idx,cdf,total};
}
function fillDraw(b,draw,offset,n,zone,pool,seed,macro){
 const {idx,cdf,total}=pool,{m}=b,{F,V}=m,{P,N}=draw,rng=random((seed+zone*912383)>>>0);
 let part=0;
 for(let j=0;j<n;j++){
   const r=total*(j+rng())/n;
   while(part<cdf.length-1&&cdf[part]<r)part++;
   const face=idx[part],x=3*F[3*face],y=3*F[3*face+1],z=3*F[3*face+2],i=offset+j;
   const ax=V[y]-V[x],ay=V[y+1]-V[x+1],az=V[y+2]-V[x+2],bx=V[z]-V[x],by=V[z+1]-V[x+1],bz=V[z+2]-V[x+2];
   const u=Math.sqrt(rng()),v=rng(),l=3*i,len=2*b.score[face];
   for(let h=0;h<3;h++)P[l+h]=V[x+h]*(1-u)+V[y+h]*u*(1-v)+V[z+h]*u*v;
   N[l]=(ay*bz-az*by)/len;N[l+1]=(az*bx-ax*bz)/len;N[l+2]=(ax*by-ay*bx)/len;
   draw.face[i]=face;draw.zone[i]=zone;draw.object[i]=m.owner[face];
   draw.fin[i]=Number(b.weights.stamp[face]>=0);
   if(macro&&!draw.fin[i]&&b.weights.by.has(m.owner[face])){
      const p=[P[l],P[l+1],P[l+2]],q=[N[l],N[l+1],N[l+2]];
      for(const t of b.weights.by.get(m.owner[face])){
         const d=dot(p,t.e),g=dot(p,t.normal);
         if(d>=t.lo-1e-7&&d<=t.hi+1e-7&&Math.abs(dot(p,t.z)-t.centerZ)<=t.halfZ+1e-7&&g>=t.base-.005&&g<=t.base+Math.min(.006,t.depth*.45)&&Math.abs(dot(q,t.normal))>=.75){
            draw.keep[i]=0;break
         }
      }
   }
 }
}
function areaDraw(b,n,seed,metric="macro"){
 if(metric==="unit")return A.samples(b.s,b.m,n,seed);
 const use=metric==="macro",draw=arrays(n*7);
 draw.metres=[];draw.budget=n;draw.seed=seed;draw.metric=metric;
 for(let j=0;j<7;j++){
   const w=weightsFor(b,b.sort[j],use);
   fillDraw(b,draw,j*n,n,j,w,seed,use);
   draw.metres.push(w.total/n)
 }
 return draw
}
function areaDomain(s,draw,tree,count=512){
 const mask=A.domain(s,draw,tree,count);
 if(draw.keep)for(let i=0;i<mask.length;i++)if(!draw.keep[i])mask[i]=0;
 return mask
}
function infoAreas(result,draw,mask,banks){
 result.metric=draw.metric||"unit";
 result.banks=banks.map(g=>({key:g.key,n:g.n,width:g.w,depth:g.depth,maxGap:g.maxGap}));
 for(const [j,u] of result.groups.entries()){
   if(!draw.metres)continue;
   let n=0,f=0;
   for(let i=j*draw.budget;i<(j+1)*draw.budget;i++){
     n+=draw.keep[i];f+=mask[i]&&draw.fin[i]?1:0
   }
   u.area=u.outer*draw.metres[j];u.drawArea=n*draw.metres[j];u.fins=f*draw.metres[j]
 }
 return result
}
function extents(b,seed,which="raw24"){
 const items=[],{s,m}=b,N=3072,C=which==="shell96"?96:24;
 for(let i=0;i<s.parts.length;i++){
   const p=s.parts[i];if(!["radio","panel"].includes(p.kind))continue;
   const ix=Array.from({length:m.fo[i+1]-m.fo[i]},(_,j)=>m.fo[i]+j).sort(b.cmp);
   const obj=p.shapes[0],center=obj.c,axes=[0,1,2].sort((a,b)=>obj.d[a]-obj.d[b]).map(q=>obj.ax[q]);
   const lo=[1e8,1e8,1e8],hi=[-1e8,-1e8,-1e8];
   for(let v=m.vo[i];v<m.vo[i+1];v++){
     const x=sub([m.V[3*v],m.V[3*v+1],m.V[3*v+2]],center);
     for(let k=0;k<3;k++){let u=dot(x,axes[k]);lo[k]=Math.min(lo[k],u);hi[k]=Math.max(hi[k],u)}
   }
   items.push({i,ix,center,axes,lo,hi,key:p.id,size:lo.map((a,k)=>hi[k]-a)})
 }
 const temp=arrays(items.length*6*C);
 let offset=0;
 for(const d of items){
    const draw=arrays(N);fillDraw(b,draw,0,N,3,weightsFor(b,d.ix,true),seed+120138,true);
    const pool=Array.from({length:6},()=>[]);
    const access=which!=="raw24"&&s.parts[d.i].shapes.length>1;
    const tree=access?A.makeBVH({V:m.V,F:m.F.subarray(3*m.fo[d.i],3*m.fo[d.i+1])}):null;
    const views=[];
    if(tree)for(let x=-1;x<=1;x++)for(let y=-1;y<=1;y++)for(let z=-1;z<=1;z++){
      if(x||y||z)views.push(mul(unit(add(mul(d.axes[0],x),add(mul(d.axes[1],y),mul(d.axes[2],z)))),5))
    }
    for(let j=0;j<N;j++)if(draw.keep[j]){
       if(tree){
          const pos=3*j;
          let visible=false;
          for(const q of views){
            if(Math.abs(draw.N[pos]*q[0]+draw.N[pos+1]*q[1]+draw.N[pos+2]*q[2])<1.)continue;
            if(tree.clear(draw.P[pos],draw.P[pos+1],draw.P[pos+2],q[0],q[1],q[2],draw.face[j]-m.fo[d.i])){visible=true;break}
          }
          if(!visible)continue
       }
       const x=sub([draw.P[3*j],draw.P[3*j+1],draw.P[3*j+2]],d.center);
       for(let k=0;k<3;k++){
         const v=dot(x,d.axes[k]);
         if(Math.abs(v-d.lo[k])<=.020000001)pool[2*k].push(j);
         if(Math.abs(v-d.hi[k])<=.020000001)pool[2*k+1].push(j)
       }
    }
    d.sides=[];
    for(const xs of pool){
      const n=Math.min(C,xs.length);
      d.sides.push([offset,n]);
      for(let a=0;a<n;a++){
        const j=xs[Math.floor((a+.5)*xs.length/n)],k=offset++;
        for(const f of ["face","object","zone"])temp[f][k]=draw[f][j];
        for(const f of ["N","P"])for(let g=0;g<3;g++)temp[f][3*k+g]=draw[f][3*j+g];
      }
    }
    delete d.ix;
 }
 const draw={};for(const [k,a] of Object.entries(temp))draw[k]=a.subarray(0,(["P","N"].includes(k)?3:1)*offset);
 draw.extentOnly=true;
 return {draw,items,which,mask:new Uint8Array(offset).fill(1)}
}
function checkExtents(s,tree,extra,route,pose){
 const st=A.evaluate(s,tree,extra.draw,extra.mask,route,pose).result;
 const P=extra.draw.P;let pass=0;const rows=[];
 for(const item of extra.items){
    const res=item.sides.map(([start,n])=>{
       let ok=false,seen=0;
       for(let a=start;a<start+n;a++)if(st[a]===4){
         seen++;
         for(let j=start;j<a&&!ok;j++)if(st[j]===4){
           const x=P[3*a]-P[3*j],y=P[3*a+1]-P[3*j+1],z=P[3*a+2]-P[3*j+2];
           if(x*x+y*y+z*z+1e-15>=.02*.02)ok=true;
         }
       }
       return {ok,seen,n}
    });
    const count=res.filter(q=>q.ok).length;
    pass+=Number(count===6);
    rows.push({key:item.key,i:item.i,count,res,size:item.size});
 }
 return {pass,total:rows.length,all:pass===rows.length,rows,which:extra.which};
}
Object.assign(A,{prepareArea:prepare,areaDraw,areaDomain,infoAreas,extents,checkExtents});
})(globalThis);
