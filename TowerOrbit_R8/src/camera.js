/* A camera bundle contains observations only, with an explicit local coordinate convention. */
(function(G){
"use strict";
const A=G.Tower;
function cameras(s,route,pose){
 const pack=A.stations(route,pose),k=A.sensor;
 return {version:"towerlab/cameras/1",site:s.id,units:"m",world:"local right-handed XYZ, +Z up",camera:"OpenCV, x right, y down, z forward",
  convention:"X_cam = R * (X_world - center) = R * X_world + t. Arrays are row-major. All shots are synthetic, no GPS.",
  intrinsics:{width:k.width,height:k.height,K:[[k.f,0,k.cx],[0,k.f,k.cy],[0,0,1]],brown_k1k2p1p2k3:k.k,scoring_border_fraction:k.border},
  mode:route.mode,plan:route.id,relative_mark_m:pose.T,prior:route.prior||null,poses:pack.frames.map((frame,i)=>{
   const R=[frame.basis.slice(0,3),frame.basis.slice(3,6),frame.basis.slice(6,9)];
   return {id:"P"+A.index(i+1,3),stop:frame.stop+1,ring:frame.ring+1,index:frame.station+1,
      exposure:pack.stops[frame.stop].photos.indexOf(i)+1,pitch_deg:frame.pitch+pose.pitchErr,
      center:frame.center,R,t:R.map(row=>-A.dot(row,frame.center))};
  })};
}
Object.assign(A,{cameras});
})(globalThis);
