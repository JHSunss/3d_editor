/* Fully offline worker. Only scoring and drawing have access to the scene. */
let memory=null;
self.onmessage=e=>{
 try {memory=globalThis.Tower.calculation(e.data,memory,x=>self.postMessage(x))}
 catch(err){self.postMessage({version:e.data.version,error:String(err.message||err)})}
};
