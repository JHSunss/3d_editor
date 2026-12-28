/* Rule editor. Edits a whole recurring schedule, with no arbitrary station masks. */
(function(G){
"use strict";
const A=G.Tower,$=x=>document.getElementById(x);
const fmt=x=>String(A.round(x,2)),show=(x,y)=>Math.abs(x-y)<.005?fmt(x):fmt(x)+" → "+fmt(y);
const tag=(name,text)=>"<label>"+name+text+"</label>";
function normalize(v,T){
 if(!v||v.id!=="CUSTOM7"||v.mode!=="U"||!v.manual||!Array.isArray(v.rings7))throw Error("分圈参数无效");
 const rings7=v.rings7.map(q=>{
   const t={};for(const k of ["n","r","z","p","span","dr","phase","every","start","second"]){
     if(!Object.hasOwn(q,k))continue;
     if(!Number.isFinite(q[k]))throw Error("分圈数值不正确");
     t[k]=q[k]
   }
   if(!Number.isFinite(t.p)||t.p>0||t.p< -78)throw Error("第一俯仰应在 −78° 至 0° 之间");
   if(t.every&&(t.second===undefined||t.second>0||t.second< -78))throw Error("第二角度应在 −78° 至 0° 之间");
   if(q.replace)t.replace=true;
   return t
 });
 const row={mode:"U",id:"CUSTOM7",manual:true,rings7};
 const out=A.scheduled(row,A.observation(T));
 if(!out.order)throw Error("相邻两圈实际高度范围交叠或间隔小于 1 m");
 return row;
}
function desc(route,i){
 const n=A.ringLength(route,i),a=A.shotPattern(route,i,0),b=A.shotPattern(route,i,n-1),q=route.rings[i];
 const stride=route.intervals?.[i]??(q[3]==null?0:1);
 const first=(route.starts?.[i]||0)+1;
 const swap=route.swaps?.[i]||false;
 const base=fmt(q[2])+"°";
 let pitch=base;
 if(stride){
   const periodic=stride===1?"每站":("第 "+first+" 站起每 "+stride+" 站");
   pitch=base+"，"+periodic+(swap?"改为 ":"加拍 ")+fmt(q[3])+"°"
 }
 return {n,a,b,pitch,stride,swap,frameCount:n+(!swap&&stride?n/stride:0),
   radius:show(a.radius,b.radius),height:show(a.height,b.height),phase:fmt((route.phases?.[i]||0)*360/n)};
}
function table7(route){
 let t='<div class="turnSet7">'+route.rings.map((row,i)=>{
  const x=desc(route,i);
  return '<button class="turn compact7" data-ring="'+i+'"><span class="turnKey">'+(i+1)+'</span><span class="ring7"><b>'+x.n+' 站　'+x.frameCount+' 张</b><span>半径 '+x.radius+' m</span><span>相对高 '+x.height+' m</span><span>'+x.pitch+'</span></span></button>'
 }).join("")+'</div>';
 return t+'<div class="help">从第一站到末站，标高按起飞点换算。箭头表示匀步变化，拍摄前停稳。</div>'
}
function bind(env){
 const {M,V,open,close,press,updateRoute,configureCounts,setStop,notify,download}=env;
 const clear=()=>{$("modal").classList.remove("wide7")};
 $("modal").addEventListener("close",clear);
 function expose(){
    if(!M.route)return;
    const r=M.route;
    const b=V.bundle;
    const shots=b.stops.map((s,i)=>({
       i:i+1,ring:s.ring+1,j:s.station+1,a:s.photos.map(h=>b.frames[h].pitch),tag:s.photos.map(n=>"P"+A.index(n+1,3)),
       xyz:s.center,r:s.radius
    }));
    const rows=shots.map(t=>'<tr><td><button class="text-btn" data-spot="'+(t.i-1)+'">'+t.ring+' / '+t.j+' ↗</button></td><td>'+t.tag.join(" · ")+'</td><td>'+fmt(t.r)+'</td><td>'+fmt(t.xyz[2])+'</td><td>'+t.a.map(fmt).join(" / ")+'</td></tr>').join("");
    open("曝光顺序 · "+b.stops.length+" 个独立光心",'<p>横向朝向标心点，各圈等角。表内为相对塔基地坪的模拟位置与指令俯仰，不含地图坐标或飞控指令。点击圈次和站号可查看机位。</p><div class="row"><button id="shotsCSV7" class="light">下载模拟曝光清单 ↓</button><button id="goEdit7" class="ghost">按这条航线编辑</button></div><div class="scroll"><table><thead><tr><th>圈 / 站</th><th>曝光</th><th>半径 m</th><th>塔基上方 m</th><th>指令俯仰 °</th></tr></thead><tbody>'+rows+'</tbody></table></div>');
    $("modal").classList.add("wide7");
    $("goEdit7").onclick=edit;
    $("dialogBody").querySelectorAll("[data-spot]").forEach(y=>y.onclick=()=>{const t=shots[+y.dataset.spot];close();setStop(t.ring-1,t.j-1,0)});
    $("shotsCSV7").onclick=()=>{
      const values=shots.flatMap(q=>q.tag.map((tag,j)=>[tag,q.i,q.ring,q.j,fmt(q.r),...q.xyz.map(fmt),fmt(q.a[j]),fmt(q.a[j]+M.pose.pitchErr)].join(",")));
      download(M.y.scene.id+"_"+r.id+"_synthetic.csv","\ufeffframe,center,ring,station,radius_m,local_x,local_y,local_z,command_pitch_deg,modeled_pitch_deg\n"+values.join("\n"),"text/csv;charset=utf-8");
    };
 }
 function edit(){
    if(!M.route)return;
    let data=A.freezeGeometry(M.route);
    function field(k,v,unit=""){
       return '<input data-opt="'+k+'" type="number" step="any" value="'+(v===null||v===undefined?"":A.round(v,5))+'" aria-label="'+unit+'">'
    }
    function render(){
       let inner='<p>从当前方案复制一份规则。前三项控制每圈停点、平均半径和圈末相对圈首的半径变化。除底圈外，高度取相对标心 T 的平均偏移。底圈取相对起飞点的高度。跨度取圈首到圈末的下降量。停点设在等分角单元的中心，不逐点改位。</p><p class="note">编辑会固定当前 T 对应的偏移和角度。改变试验姿态时，手动方案不套用先验自适应公式。</p>';
       inner+=data.rings7.map((r,i)=>{
          const last=i===data.rings7.length-1,mode=r.every?(r.replace?"replace":"add"):"single";
          return '<fieldset class="turnForm7" data-part="'+i+'"><legend>第 '+(i+1)+' 圈'+(last?" · 底圈":"")+'</legend><div class="inputs7">'+
          tag("停点数",field("n",r.n,"停点数"))+tag("半径 m",field("r",r.r,"半径"))+tag("半径变化 m",field("dr",r.dr||0,"半径变化"))+
          tag(last?"起飞点以上 m":"相对 T 偏移 m",field("z",r.z,"高度"))+tag("下降跨度 m",field("span",r.span||0,"下降跨度"))+
          tag("相位 / 站",field("phase",r.phase||0,"相位"))+tag("主俯仰 °",field("p",r.p,"主俯仰"))+
          tag("曝光方式",'<select data-opt="mode">'+[["single","每站一张"],["add","周期加拍"],["replace","周期替换"]].map(q=>'<option value="'+q[0]+'" '+(q[0]===mode?"selected":"")+'>'+q[1]+'</option>').join("")+'</select>')+
          tag("另一俯仰 °",field("second",r.second??-45,"第二角度"))+tag("每几站",field("every",r.every??1,"周期"))+
          tag("从第几站起",field("start",(r.start??0)+1,"起始站号"))+'</div>'+
          (last&&data.rings7.length>3?'<button id="drop7" class="text-btn">移除底圈上方的一圈</button>':"")+'</fieldset>'
       }).join("");
       inner+='<p class="note">每圈 8–40 站，周期必须整除站数。相位 0.5 表示错开半个角间隔。半径范围 8–17.5 m，俯仰范围 −78° 至 0°。均为本地模拟参数。</p><div class="editFoot7"><div id="preview7"></div><div class="buttonrow">'+
              (data.rings7.length<5?'<button id="newTurn7" class="light">在底圈上方插入</button>':"")+
              '<button id="apply7" class="solid">应用并重算</button></div></div>';
       open("编辑规则 · 仅供仿真",inner);$("modal").classList.add("wide7");
       const form=$("dialogBody");
       function read(){
          const q=[];
          for(const row of form.querySelectorAll("fieldset[data-part]")){
             const item={},mode=row.querySelector('select').value;
             for(const f of row.querySelectorAll("input")){
               const k=f.dataset.opt,last=q.length===data.rings7.length-1;
               const skip=(["every","start","second"].includes(k)&&mode==="single")||(last&&k==="span");
               f.disabled=skip;if(skip)continue;
               if(!f.value.trim())throw Error("每个启用的输入框都要填写");
               item[k]=f.valueAsNumber-(k==="start"?1:0)
             }
             if(mode==="replace")item.replace=true;
             if(mode!=="single"&&item.every<1)throw Error("周期应大于 0");
             q.push(item)
          }
          data.rings7=q;
       }
       function preview(){
          try{
            read();const q=normalize(data,M.actual.T),s=A.scheduled(q,A.observation(M.actual.T)),e=A.cost(s);
            $("preview7").className="ok";$("preview7").textContent=e.stops+" 站　"+e.photos+" 张　"+fmt(e.L)+" m　"+fmt(e.min)+"% – "+fmt(e.max)+"%";
            $("apply7").disabled=false;return q
          }catch(e){$("preview7").className="error";$("preview7").textContent=e.message;$("apply7").disabled=true;return null}
       }
       form.oninput=preview;preview();
       if($("drop7"))$("drop7").onclick=()=>{data.rings7.splice(-2,1);render()};
       if($("newTurn7"))$("newTurn7").onclick=()=>{
           const q=preview();if(!q)return;
           const prev=q.rings7.at(-2),z=(prev.z-(prev.span||0)/2+q.rings7.at(-1).z-M.actual.T)/2;
           data.rings7.splice(-1,0,{n:16,r:12,z,p:-18,span:0,dr:0,phase:0});render()
       };
       $("apply7").onclick=()=>{
          const q=preview();if(!q)return;
          M.local7=q;M.choice="fixed";M.fixed="CUSTOM7";M.replica=null;$("replayNote").hidden=true;
          form.oninput=null;close();configureCounts();updateRoute(true);notify("已按分圈规则重算")
       }
    }
    render()
 }
 $("modal").addEventListener("close",()=>{$("dialogBody").oninput=null});
 $("showProgram").onclick=expose;$("editSweep").onclick=edit;
}
function roll(route,bundle,ring,index,go){
 const start=A.ringStart(route,ring),n=A.ringLength(route,ring),cells=bundle.stops.slice(start,start+n);
 $("film7").innerHTML='<div class="roll7" style="--num7:'+n+'">'+cells.map((s,j)=>{
   const q=s.photos.length===2?"twice":s.alternate?"substituted":"single";
   return '<button class="'+q+(j===index?" current":"")+'" title="第 '+(j+1)+' 站 · '+s.photos.map(t=>fmt(bundle.frames[t].pitch)+"°").join(" / ")+'" data-jump7="'+j+'" aria-label="第 '+(j+1)+' 站，'+s.photos.length+' 张"></button>'
 }).join("")+'</div><small>实心为单拍，双线为双拍，橙色为替换俯仰。</small>';
 $("film7").onclick=e=>{const b=e.target.closest("[data-jump7]");if(b)go(ring,+b.dataset.jump7,0)}
}
G.orbitEditor={bind,normalize,roll,desc,table7}
})(globalThis);
