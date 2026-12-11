import {test} from 'node:test';
import assert from 'node:assert/strict';
import {readFileSync} from 'node:fs';
import vm from 'node:vm';
// Tests the current hand-tracking client in hardware.mjs: coordinates move the pointer, selection is the
// manual press button (or F4), and lost or stale coordinates release it. The old TrackingGestureInput
// (thumb-press clicks) was removed in 0d90cbf; confirming that removal is the owner's call (follow-up F4).

const source=readFileSync(new URL('../../../web/core/pad/hardware.mjs',import.meta.url),'utf8').replace(/^export /gm,'');

function fixture(){
 const elements=new Map(),events=[],timers=[],sockets=[];let now=0;
 function element(id){
  if(!elements.has(id))elements.set(id,{handlers:{},disabled:false,value:'ws://127.0.0.1:8765',
   addEventListener(type,handler){this.handlers[type]=handler},setAttribute(){}});
  return elements.get(id);
 }
 // Every connection is its own socket: camera commands, the connection probe and tracking.
 function WebSocket(url){
  const socket={url,sent:[],closed:false,send(message){this.sent.push(JSON.parse(message))},
   close(){if(this.closed)return;this.closed=true;this.onclose?.()}};
  sockets.push(socket);return socket;
 }
 const input={move:(x,y)=>events.push(['move',x,y]),press:()=>events.push('press'),
  release:()=>events.push('release'),command:key=>events.push(key),state:()=>({})};
 const context={document:{getElementById:element},window:{DotdewInput:input,addEventListener(){}},
  navigator:{},URL,console,Date:{now:()=>now},setTimeout:()=>0,clearTimeout(){},clearInterval(){},
  setInterval:handler=>timers.push(handler),WebSocket};
 vm.runInNewContext(source,context,{importModuleDynamically:()=>Promise.reject(new Error('SDK not needed for tracking'))});
 const camera=sockets[0];
 element('tracking-button').handlers.click();const socket=sockets.at(-1);socket.onopen();
 return {events,elements,sockets,camera,send:data=>socket.onmessage({data:JSON.stringify(data)}),
  press:()=>element('tracking-hold').handlers.click(),advance:ms=>{now+=ms;timers.forEach(callback=>callback())}};
}

const position={type:'tracking',hand_detected:true,pad_detected:true,pad:{x:10,y:12},gesture:'pressed'};

test('tracking coordinates move the pointer without gesture clicks',()=>{
 const f=fixture();f.send(position);f.send({...position,pad:{x:11,y:13},gesture:'hover'});
 assert.deepEqual(f.events,[['move',10,12],['move',11,13]]);
 assert.equal(f.elements.get('tracking-hold').disabled,false);
});

test('manual selection remains available and lost coordinates release it',()=>{
 const f=fixture();f.send(position);f.press();assert.equal(f.events.at(-1),'press');
 f.send({...position,hand_detected:false,pad:null});assert.equal(f.events.at(-1),'release');
 assert.equal(f.elements.get('tracking-hold').disabled,true);
});

test('legacy frames work and a timeout ends manual selection',()=>{
 const f=fixture();f.send({type:'frame',hand_detected:true,scaled_tip:[8,9]});
 assert.deepEqual(f.events,[['move',8,9]]);f.press();f.advance(1600);
 assert.equal(f.events.at(-1),'release');assert.equal(f.elements.get('tracking-hold').disabled,true);
});

const tick=()=>new Promise(resolve=>setImmediate(resolve));
const reply=(socket,data)=>socket.onmessage({data:JSON.stringify({type:'camera',ok:true,error:null,...data})});
const devices=[{id:'dshow:0',name:'USB <Web> Cam',device_name:'USB <Web> Cam',backend:'dshow'},
 {id:'dshow:1',name:'OBS Virtual Camera',device_name:'OBS Virtual Camera',backend:'dshow'}];

test('the camera list is read on load and shows the camera in use',async()=>{
 const f=fixture();f.camera.onopen();
 assert.deepEqual(f.camera.sent,[{type:'camera',action:'list'}]);
 reply(f.camera,{action:'list',devices,selected:'dshow:1',camera:'stopped'});await tick();
 const select=f.elements.get('camera-select');
 assert.match(select.innerHTML,/USB &#60;Web&#62; Cam/);assert.doesNotMatch(select.innerHTML,/<Web>/);
 assert.equal(select.value,'dshow:1');assert.equal(f.camera.closed,true);
 assert.equal(f.elements.get('camera-power').textContent,'Turn camera on');
 assert.equal(f.elements.get('camera-status').textContent,'Camera off');
});

test('the power button turns the camera on and then off',async()=>{
 const f=fixture();f.camera.onopen();reply(f.camera,{action:'list',devices,selected:'dshow:0',camera:'stopped'});await tick();
 f.elements.get('camera-power').handlers.click();const on=f.sockets.at(-1);on.onopen();
 assert.deepEqual(on.sent,[{type:'camera',action:'start'}]);
 assert.equal(f.elements.get('camera-power').disabled,true);
 reply(on,{action:'start',devices,selected:'dshow:0',camera:'running'});await tick();
 assert.equal(f.elements.get('camera-power').disabled,false);
 assert.equal(f.elements.get('camera-power').textContent,'Turn camera off');
 f.elements.get('camera-power').handlers.click();const off=f.sockets.at(-1);off.onopen();
 assert.deepEqual(off.sent,[{type:'camera',action:'stop'}]);
});

test('choosing a camera and refreshing send their commands',async()=>{
 const f=fixture();f.camera.onopen();reply(f.camera,{action:'list',devices,selected:'dshow:0',camera:'running'});await tick();
 const select=f.elements.get('camera-select');select.value='dshow:1';select.handlers.change();
 const chosen=f.sockets.at(-1);chosen.onopen();assert.deepEqual(chosen.sent,[{type:'camera',action:'select',id:'dshow:1'}]);
 reply(chosen,{action:'select',devices,selected:'dshow:1',camera:'running'});await tick();
 f.elements.get('camera-refresh').handlers.click();const refresh=f.sockets.at(-1);refresh.onopen();
 assert.deepEqual(refresh.sent,[{type:'camera',action:'list'}]);
 reply(refresh,{action:'list',devices:[devices[0]],selected:'dshow:1',configured:{index:1,backend:'dshow',device:''},camera:'running'});await tick();
 assert.match(select.innerHTML,/^<option value="" disabled>Configured camera 1 \(dshow\)/);
 assert.equal(select.value,'');
});

test('a chosen camera is saved for the next start and shown in the list',async()=>{
 const f=fixture();f.camera.onopen();reply(f.camera,{action:'list',devices,selected:'dshow:0',saved:null,camera:'running'});await tick();
 const select=f.elements.get('camera-select');
 // Nothing saved: the automatic entry is there but cannot be chosen.
 assert.match(select.innerHTML,/<option value="auto" disabled>Automatic at start \(no saved camera\)<\/option>$/);
 select.value='dshow:1';select.handlers.change();const chosen=f.sockets.at(-1);chosen.onopen();
 reply(chosen,{action:'select',devices,selected:'dshow:1',saved:{name:'OBS Virtual Camera',backend:'dshow'},camera:'running'});await tick();
 assert.equal(f.elements.get('camera-status').textContent,'Camera on · Saved for the next start');
 assert.match(select.innerHTML,/OBS Virtual Camera · used at next start<\/option>/);
 assert.doesNotMatch(select.innerHTML,/Cam · used at next start/);
 assert.match(select.innerHTML,/<option value="auto">Reset to automatic<\/option>$/);
});

test('reset to automatic forgets the saved camera and keeps the camera in use',async()=>{
 const f=fixture();f.camera.onopen();
 reply(f.camera,{action:'list',devices,selected:'dshow:1',saved:{name:'OBS Virtual Camera',backend:'dshow'},camera:'running'});await tick();
 const select=f.elements.get('camera-select');select.value='auto';select.handlers.change();
 const reset=f.sockets.at(-1);reset.onopen();assert.deepEqual(reset.sent,[{type:'camera',action:'reset'}]);
 assert.equal(f.elements.get('camera-status').textContent,'Resetting to automatic…');
 reply(reset,{action:'reset',devices,selected:'dshow:1',saved:null,camera:'running'});await tick();
 assert.equal(select.value,'dshow:1');
 assert.doesNotMatch(select.innerHTML,/used at next start/);
 assert.match(select.innerHTML,/<option value="auto" disabled>/);
 assert.equal(f.elements.get('camera-status').textContent,'Camera on · Automatic choice from the next start');
});

test('an unreachable server or a failed command is reported and the controls come back',async()=>{
 const f=fixture();f.camera.onerror();await tick();
 assert.match(f.elements.get('camera-status').textContent,/not reachable/);
 assert.equal(f.elements.get('camera-refresh').disabled,false);
 f.elements.get('camera-select').value='dshow:9';f.elements.get('camera-select').handlers.change();
 const chosen=f.sockets.at(-1);chosen.onopen();
 reply(chosen,{action:'select',ok:false,error:'That camera is no longer connected. Refresh the list.',devices,selected:'dshow:0',camera:'stopped'});await tick();
 assert.equal(f.elements.get('camera-status').textContent,'That camera is no longer connected. Refresh the list.');
});

test('tracking frames keep the camera state current',async()=>{
 const f=fixture();f.camera.onopen();reply(f.camera,{action:'list',devices,selected:'dshow:0',camera:'running'});await tick();
 f.send({type:'tracking',camera:'stopped',hand_detected:false,pad:null});
 assert.equal(f.elements.get('camera-power').textContent,'Turn camera on');
 assert.equal(f.elements.get('tracking-status').textContent,'Camera off · No hand coordinates');
 f.send({type:'tracking',camera:'error',camera_error:'Cannot open camera 1',hand_detected:false,pad:null});
 assert.equal(f.elements.get('camera-status').textContent,'Camera error: Cannot open camera 1');
});
