'use strict';
let area,N;
// Binary min-heap of [cost, cell] entries. Discard stale entries after popping.
function pushCost(heap, entry){
 let child=heap.length;
 heap.push(entry);
 while(child>0){
  const parent=Math.floor((child-1)/2);
  if(heap[parent][0]<=entry[0])break;
  heap[child]=heap[parent];child=parent;
 }
 heap[child]=entry;
}
function popCost(heap){
 const first=heap[0], last=heap.pop();
 if(heap.length){
  let parent=0;
  while(2*parent+1<heap.length){
   let child=2*parent+1;
   if(child+1<heap.length && heap[child+1][0]<heap[child][0])child++;
   if(heap[child][0]>=last[0])break;
   heap[parent]=heap[child];parent=child;
  }
  heap[parent]=last;
 }
 return first;
}
function route(a,b,w,landWeight,waterCost){
 const blocked=i=>area.mask[i]===2 || (area.mask[i]===1 && waterCost===Infinity);
 const factor=i=>area.mask[i]===1?waterCost:1+landWeight*(area.landCost[i]-1);
 const {heights,mask,meters}=area;
 const diagonal=meters*Math.SQRT2;
 const cost=new Float64Array(N*N).fill(Infinity), prev=new Int32Array(N*N).fill(-1);
 cost[a]=0;
 const heap=[[0,a]];
 while(heap.length){
  const [min,i]=popCost(heap);
  if(min!==cost[i])continue;
  if(i===b)break;

  const x=i%N,y=Math.floor(i/N);
  for(let dy=-1;dy<=1;dy++)for(let dx=-1;dx<=1;dx++){
   if((!dx&&!dy)||x+dx<0||x+dx>=N||y+dy<0||y+dy>=N)continue;
   const j=i+dx+dy*N,dist=dx&&dy?diagonal:meters,grade=(heights[j]-heights[i])/dist;
   if(blocked(j))continue;
   if(dx && dy){
    const sideX=i+dx,sideY=i+dy*N;
    if(blocked(sideX)||blocked(sideY))continue;
    // A dry diagonal must not slip across a water corner without paying for it.
    if(!mask[i] && !mask[j] && (mask[sideX] || mask[sideY]))continue;
   }
   const next=min+dist*(1+w*grade*grade)*(factor(i)+factor(j))/2;
   if(next<cost[j]){cost[j]=next;prev[j]=i;pushCost(heap,[next,j])}
  }
 }
 if(!Number.isFinite(cost[b]))throw Error('No connected route.');
 const path=[];let distance=0,ascent=0,peak=0,waterMeters=0;
 for(let j=b;j!==-1;j=prev[j]){
  path.push(j);const k=prev[j];if(k<0)break;
  const d=j%N!==k%N&&Math.floor(j/N)!==Math.floor(k/N)?diagonal:meters;
  waterMeters+=d*((mask[j]===1)+(mask[k]===1))/2;
  const rise=heights[j]-heights[k];distance+=d;ascent+=Math.max(0,rise);peak=Math.max(peak,Math.abs(rise)/d);
 }
 return {path,distance,ascent,peak,waterMeters};
}

onmessage=({data})=>{
 if(data.area){area=data.area; N=area.grid;return}
 const {start,finish,w,landWeight,waterCost,id}=data;
 try{
  const shortest=route(start,finish,0,0,waterCost);
  const weighted=(w||landWeight)?route(start,finish,w,landWeight,waterCost):shortest;
  postMessage({id,weighted,shortest});
 }catch(error){postMessage({id,error:error.message})}
};
