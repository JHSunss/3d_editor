/* Public catalogue lookup, including the two additional geometry variants. */
(function(A){
 const original=A.preset;
 A.preset=id=>{
  const item=A.detailed.find(c=>c.id===id);
  if(item)return JSON.parse(JSON.stringify(item));
  if(!A.catalog.some(c=>c.id===id))throw Error("未知样板编号 "+id);
  return original(id);
 };
})(globalThis.Tower);
