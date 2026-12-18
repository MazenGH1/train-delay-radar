setTimeout(()=>{
const box=document.querySelector('#radar .map');
if(!box)return;
document.querySelectorAll('#radar [data-drawing]').forEach(node=>{
 const xml=node.dataset.drawing;
 const shape=new DOMParser().parseFromString(xml,'image/svg+xml').documentElement;
 if(shape.localName==='svg')node.replaceWith(document.importNode(shape,true));
});
const svg=box.querySelector('svg'),tip=box.querySelector('.tip');
let zoom=1,x=310,y=290,drag;
function draw(){
 const w=620/zoom,h=580/zoom;
 x=Math.max(w/2,Math.min(620-w/2,x));
 y=Math.max(h/2,Math.min(580-h/2,y));
 svg.setAttribute('viewBox',[x-w/2,y-h/2,w,h].join(' '));
 svg.style.touchAction=zoom>1?'none':'pan-y';
 svg.style.cursor=zoom>1?'grab':'pointer';
 svg.querySelectorAll('text').forEach(t=>t.style.fontSize=16/Math.sqrt(zoom)+'px');
 svg.querySelectorAll('circle').forEach(t=>t.setAttribute('r',3.6/Math.sqrt(zoom)));
}
box.querySelectorAll('button').forEach((b,i)=>b.onclick=()=>{
 zoom=i===0?Math.min(8,zoom*2):i===1?Math.max(1,zoom/2):1;
 draw();
});
function show(e){if(e.target.dataset.info)tip.textContent=e.target.dataset.info}
svg.onpointerover=show;
svg.onpointerdown=e=>{
 show(e);
 if(zoom>1){drag=[e.clientX,e.clientY,x,y];svg.setPointerCapture(e.pointerId)}
};
svg.onpointermove=e=>{
 if(!drag)return;
 const scale=svg.getScreenCTM().a;
 x=drag[2]-(e.clientX-drag[0])/scale;
 y=drag[3]-(e.clientY-drag[1])/scale;
 draw();
};
svg.onlostpointercapture=()=>drag=null;
},100);
