// Independent adapter for the packet layout in eun022/hand_drawing.
// Reference commit: 2fdfa07c7f61cdc5a6603c33fc8b643a2b4036fb.
export function packCells(dots, y, columns) {
    return Uint8Array.from({length:columns},(_,cell)=>{
        let bits=0;
        for(let row=0;row<4;row++) {
            if(dots[y+row]?.[cell*2]) bits|=1<<row;
            if(dots[y+row]?.[cell*2+1]) bits|=1<<(row+4);
        }
        return bits;
    });
}
// Line 0 is sent in text mode (128 below), where the pad reads each byte in braille dot order:
// dots 1-2-3 / 4-5-6 in bits 0-2 / 3-5, dots 7 / 8 in bits 6 / 7. Pin rows 0-3 of the left
// column are dots 1, 2, 3, 7; of the right column dots 4, 5, 6, 8. (Same as bluetooth-pad.mjs.)
const TEXT_BITS = [[0, 3], [1, 4], [2, 5], [6, 7]];
export function packTextCells(dots, y, columns) {
    return Uint8Array.from({length:columns},(_,cell)=>{
        let bits=0;
        for(let row=0;row<4;row++) {
            if(dots[y+row]?.[cell*2]) bits|=1<<TEXT_BITS[row][0];
            if(dots[y+row]?.[cell*2+1]) bits|=1<<TEXT_BITS[row][1];
        }
        return bits;
    });
}
export function displayPacket(line, cells) {
    const body=Uint8Array.from([line,2,0,line===0?128:0,0,...cells]);
    let check=0xa5;for(const byte of body)check^=byte;
    const length=body.length+1;
    return Uint8Array.from([0xaa,0x55,length>>8,length&255,...body,check]);
}
export function extractPackets(buffer) {
    const packets=[];let data=Array.from(buffer);
    while(data.length>=4) {
        if(data[0]!==0xaa||data[1]!==0x55){data.shift();continue;}
        const size=(data[2]<<8)+data[3]+4;
        if(size<9||size>1024){data.shift();continue;}
        if(data.length<size)break;
        const packet=data.splice(0,size);let check=0xa5;
        for(const byte of packet.slice(4,-1))check^=byte;
        if(check===packet.at(-1))packets.push(packet);
    }
    return {packets,rest:data};
}
// High-nibble function-key bits already used by this adapter's packet format.
const FUNCTION_KEYS = [[8,'F1'],[4,'F2'],[2,'F3'],[1,'F4']];
// Perkins notification 0x0312: keys 13/14, MSB-first, are panning left/right.
// Protocol cross-check: nvaccess/nvda source/brailleDisplayDrivers/dotPad/{defs,driver}.py
const PANNING_KEYS = [[4,'ArrowLeft'],[2,'ArrowRight']];

export function forwardKey(input, key, phase) {
    if (!input) return;
    if (phase === 'down' && input.keyDown) return input.keyDown(key);
    if (phase === 'up' && input.keyUp) return input.keyUp(key);
    return input.command(key, phase);
}

export class SerialPad {
    constructor(onStatus,onCommand){this.onStatus=onStatus;this.onCommand=onCommand;this.previous=[];this.buffer=[];this.mask=0;this.panMask=0;this.pending=null;this.busy=false;}
    async connect(){
        if(!navigator.serial)throw new Error('Use Chrome or Edge on localhost for USB access.');
        this.port=await navigator.serial.requestPort({filters:[{usbVendorId:1027,usbProductId:24592},{usbVendorId:1027,usbProductId:24597}]});
        await this.port.open({baudRate:115200,dataBits:8});
        this.writer=this.port.writable.getWriter();this.reader=this.port.readable.getReader();this.connected=true;
        this.previous=[];this.buffer=[];this.mask=0;this.panMask=0;this.readTask=this.read();this.onStatus('USB connected · Checking output');
    }
    async read(){
        try{
            while(this.connected){
                const {value,done}=await this.reader.read();if(done)break;
                const parsed=extractPackets([...this.buffer,...value]);this.buffer=parsed.rest;
                for(const p of parsed.packets){
                    if(p[5]===2&&p[6]===1&&this.ack&&this.ack.line===p[4]){
                        const ack=this.ack;this.ack=null;
                        p[8]===0?ack.resolve():ack.reject(new Error('The pad rejected the output.'));
                    }
                    this.handleKeyPacket(p);
                }
            }
        }catch(error){if(this.connected)this.onStatus('USB input stopped: '+error.message);}
        finally{this.connected=false;this.cancelKeys();this.reader.releaseLock();this.onStatus('USB disconnected');}
    }
    handleKeyPacket(packet) {
        if(packet.length < 10 || packet[5]!==3)return;
        let keys, property, next;
        if(packet[6]===0x32){
            keys=FUNCTION_KEYS;property='mask';next=(packet[8]>>4)&15;
        }else if(packet[6]===0x12 && packet.length>=11){
            keys=PANNING_KEYS;property='panMask';next=packet[9]&6;
        }else return;
        const previous=this[property];this[property]=next;
        for(const [bit,key] of keys){
            if((next&bit)&&!(previous&bit))this.onCommand(key,'down');
            else if(!(next&bit)&&(previous&bit))this.onCommand(key,'up');
        }
    }
    cancelKeys() {
        const groups=[[FUNCTION_KEYS,this.mask],[PANNING_KEYS,this.panMask]];
        this.mask=0;this.panMask=0;
        for(const [keys,previous] of groups){
            for(const [bit,key] of keys)if(previous&bit)this.onCommand(key,'cancel');
        }
    }
    update(state){
        if(!this.connected||!state)return;
        if(state.width!==60||state.height!==40||state.time_width!==40||state.time_height!==4){this.onStatus('Only 60×40 / 40×4 pads are supported.');return;}
        this.pending=state;if(!this.busy)this.flush();
    }
    async send(line,bytes){
        let timer;
        const response=new Promise((resolve,reject)=>{
            this.ack={line,resolve,reject};
            timer=setTimeout(()=>{this.ack=null;reject(new Error('No pad response. Check the USB connection.'));},900);
        });
        // Observe the ACK immediately, including a write failure or disconnect.
        const result=response.then(()=>null,error=>error);
        try{await this.writer.write(displayPacket(line,bytes));const error=await result;if(error)throw error;}
        finally{clearTimeout(timer);this.ack=null;}
    }
    async flush(){
        this.busy=true;
        try{
            while(this.pending&&this.connected){
                const state=this.pending;this.pending=null;
                const lines=[packTextCells(state.time_dots,0,20),...Array.from({length:10},(_,i)=>packCells(state.dots,i*4,30))];
                for(let line=0;line<lines.length;line++){
                    const key=Array.from(lines[line]).join(',');
                    if(this.previous[line]===key)continue;
                    await this.send(line,lines[line]);this.previous[line]=key;
                }
                this.onStatus('USB connected · Output confirmed');
            }
        }catch(error){this.pending=null;await this.disconnect(false);this.onStatus(error.message);}
        finally{this.busy=false;}
    }
    async disconnect(report=true){
        this.connected=false;this.pending=null;this.cancelKeys();
        if(this.ack){this.ack.reject(new Error('USB disconnected'));this.ack=null;}
        try{await this.reader?.cancel();await this.readTask;}catch{}
        try{this.writer?.releaseLock();await this.port?.close();}catch{}
        this.writer=null;this.port=null;
        if(report)this.onStatus('USB disconnected');
    }
}
if(typeof document!=='undefined'){
    const status=document.getElementById('hardware-status');
    const pad=new SerialPad(text=>status.textContent=text,(key,phase)=>forwardKey(window.DotdewInput,key,phase));
    const usb=document.getElementById('usb-button');
    usb.addEventListener('click',async()=>{
        usb.disabled=true;
        try{
            if(pad.connected)await pad.disconnect();
            else {if(bluetoothPad?.connected)await bluetoothPad.disconnect();await pad.connect();pad.update(window.DotdewInput.state());}
        }catch(error){status.textContent=error.name==='NotFoundError'?'Device selection cancelled':error.message;await pad.disconnect(false);}
        finally{usb.disabled=false;usb.textContent=pad.connected?'Disconnect USB pad':'Connect USB pad';}
    });
    window.addEventListener('dotdew-state',event=>pad.update(event.detail));
    // A missing BLE SDK must not prevent USB or tracking initialization.
    let bluetoothPad=null;
    const ble=document.getElementById('ble-button');
    const bluetoothModule=import('./bluetooth-pad.mjs').then(module=>({module}),error=>({error}));
    ble.addEventListener('click',async()=>{
        ble.disabled=true;
        try{
            const loaded=await bluetoothModule;
            if(loaded.error)throw new Error('Bluetooth SDK unavailable. Restore engine/web/core/pad/vendor/DotPadSDK-3.0.3.js and its dependencies, then reload.');
            if(!bluetoothPad)bluetoothPad=new loaded.module.BluetoothPad(text=>{
                status.textContent=text;
                ble.textContent=bluetoothPad?.connected?'Disconnect Bluetooth pad':'Connect Bluetooth pad';
            },(key,phase)=>forwardKey(window.DotdewInput,key,phase));
            if(bluetoothPad.connected)await bluetoothPad.disconnect();
            else {
                if(pad.connected)await pad.disconnect();
                await bluetoothPad.connect();bluetoothPad.update(window.DotdewInput.state());
            }
        }catch(error){status.textContent=error.message;}
        finally{ble.disabled=false;ble.textContent=bluetoothPad?.connected?'Disconnect Bluetooth pad':'Connect Bluetooth pad';}
    });
    window.addEventListener('dotdew-state',event=>bluetoothPad?.update(event.detail));
    let socket=null,held=false,valid=false,lastFrame=0,detail=false,pointingSince=0,releaseSince=0;
    const button=document.getElementById('tracking-button'),hold=document.getElementById('tracking-hold'),trackingStatus=document.getElementById('tracking-status');
    // Camera on/off and which camera tracking uses. Commands go to the tracking address (the bridge
    // forwards them to the camera server); pages without these controls (user tests) skip them.
    const cameraSelect=document.getElementById('camera-select'),cameraRefresh=document.getElementById('camera-refresh'),
        cameraPower=document.getElementById('camera-power'),cameraStatus=document.getElementById('camera-status');
    const cameraControls=!!(cameraSelect&&cameraRefresh&&cameraPower&&cameraStatus);
    const CAMERA_STATES={running:'Camera on',starting:'Camera starting…',stopping:'Camera stopping…',stopped:'Camera off',not_started:'Camera off'};
    let cameraOn=false,cameraBusy=false;
    const escapeHtml=text=>String(text).replace(/[&<>"']/g,c=>`&#${c.charCodeAt(0)};`);
    function showCamera(state,error){
        if(!cameraControls||!state)return;
        cameraOn=state==='running'||state==='starting';
        cameraPower.textContent=cameraOn?'Turn camera off':'Turn camera on';
        cameraPower.setAttribute('aria-pressed',String(cameraOn));
        if(!cameraBusy)cameraStatus.textContent=state==='error'?`Camera error${error?': '+error:''}`:CAMERA_STATES[state]||`Camera: ${state}`;
    }
    function showCameraList(list){
        const devices=Array.isArray(list.devices)?list.devices:[],listed=devices.some(d=>d.id===list.selected),c=list.configured||{};
        // A camera set by the config or launcher that is not in the list (auto backend, or unplugged).
        const first=!devices.length?'<option value="" disabled>No cameras found</option>'
            :listed?'':`<option value="" disabled>${escapeHtml(c.device||`Configured camera ${c.index} (${c.backend})`)}</option>`;
        // The choice is saved by name for the next start; this option forgets it (automatic: OBS / iVCam / webcam).
        const automatic=list.saved?'<option value="auto">Reset to automatic</option>'
            :'<option value="auto" disabled>Automatic at start (no saved camera)</option>';
        const saved=d=>list.saved&&d.backend===list.saved.backend&&d.device_name===list.saved.name;
        cameraSelect.innerHTML=first+devices.map(d=>`<option value="${escapeHtml(d.id)}">${escapeHtml(d.name)}${saved(d)?' · used at next start':''}</option>`).join('')+automatic;
        cameraSelect.value=listed?list.selected:'';
    }
    // One short-lived socket per command, so the controls work while hand tracking is disconnected.
    function cameraRequest(action,extra={}){
        return new Promise(resolve=>{
            let socket=null,timer=null,done=false;
            const finish=reply=>{if(done)return;done=true;clearTimeout(timer);try{socket?.close();}catch{}resolve(reply);};
            try{socket=new WebSocket(new URL(document.getElementById('tracking-url').value).href);}
            catch{finish({ok:false,error:'Enter a ws:// or wss:// hand-tracking address.'});return;}
            timer=setTimeout(()=>finish({ok:false,error:'The hand-tracking server did not answer.'}),15000);
            socket.onopen=()=>socket.send(JSON.stringify({type:'camera',action,...extra}));
            socket.onmessage=event=>{try{const data=JSON.parse(event.data);if(data.type==='camera')finish(data);}catch{}};
            socket.onerror=socket.onclose=()=>finish({ok:false,error:'Hand-tracking server not reachable. Start it, then press Refresh.'});
        });
    }
    async function runCamera(action,extra,pending){
        if(!cameraControls||cameraBusy)return;
        cameraBusy=true;for(const control of [cameraSelect,cameraRefresh,cameraPower])control.disabled=true;
        if(pending)cameraStatus.textContent=pending;
        let reply;
        try{reply=await cameraRequest(action,extra);}
        finally{cameraBusy=false;for(const control of [cameraSelect,cameraRefresh,cameraPower])control.disabled=false;}
        if(reply.devices)showCameraList(reply);
        if(reply.camera)showCamera(reply.camera,reply.error);
        if(!reply.ok){cameraStatus.textContent=reply.error||'The camera command failed.';return;}
        if(action==='select')cameraStatus.textContent+=reply.saved?' · Saved for the next start':' · Not saved (this camera has no name)';
        if(action==='reset')cameraStatus.textContent+=' · Automatic choice from the next start';
    }
    if(cameraControls){
        cameraPower.addEventListener('click',()=>runCamera(cameraOn?'stop':'start',{},cameraOn?'Turning the camera off…':'Turning the camera on…'));
        cameraRefresh.addEventListener('click',()=>runCamera('list',{},'Looking for cameras…'));
        cameraSelect.addEventListener('change',()=>{
            if(cameraSelect.value==='auto')runCamera('reset',{},'Resetting to automatic…');
            else if(cameraSelect.value)runCamera('select',{id:cameraSelect.value},'Switching camera…');
        });
        runCamera('list',{},'Looking for cameras…');
    }

    function stopHold(){if(held)window.DotdewInput.command('release');held=false;hold.textContent='Press';hold.setAttribute('aria-pressed','false');}
    function setDetail(on){pointingSince=releaseSince=0;if(detail===on)return;detail=on;window.DotdewInput.setDetailMode(on);}
    // The pointing pose acts like holding Shift: on after 150 ms, off after 300 ms without it.
    function trackPointing(pointing){
        const now=Date.now();
        if(pointing){releaseSince=0;pointingSince||=now;if(!detail&&now-pointingSince>=150)setDetail(true);}
        else{pointingSince=0;releaseSince||=now;if(detail&&now-releaseSince>=300)setDetail(false);}
    }
    hold.addEventListener('click',()=>{
        if(!valid){trackingStatus.textContent='Waiting for valid hand coordinates.';return;}
        held=!held;window.DotdewInput[held?'press':'release']();hold.textContent=held?'Release':'Press';hold.setAttribute('aria-pressed',String(held));
    });
    // Cleared by any click (manual or the automatic one below): connect automatically only once.
    let autoConnect=true;
    button.addEventListener('click',()=>{
        autoConnect=false;
        if(socket){socket.close();return;}
        try{
            const address=new URL(document.getElementById('tracking-url').value);
            if(!['ws:','wss:'].includes(address.protocol))throw new Error('Enter a ws:// or wss:// address.');
            socket=new WebSocket(address.href);button.disabled=true;
            socket.onopen=()=>{button.disabled=false;button.textContent='Disconnect hand tracking';trackingStatus.textContent='Connected · Waiting for hand coordinates';};
            socket.onmessage=event=>{
                try{
                    const data=JSON.parse(event.data);
                    if(!['tracking','frame'].includes(data.type))return;
                    if(data.type==='tracking')showCamera(data.camera,data.camera_error);
                    const pt=data.type==='tracking' ? (data.pad ? [data.pad.x,data.pad.y] : null) : data.scaled_tip;
                    valid=!!data.hand_detected && data.pad_detected!==false && data.tracking_quality!=='lost'
                        && Array.isArray(pt)&&pt.length===2&&pt.every(Number.isFinite)&&pt[0]>=0&&pt[0]<60&&pt[1]>=0&&pt[1]<40;
                    hold.disabled=!valid;lastFrame=Date.now();
                    if(!valid){stopHold();setDetail(false);trackingStatus.textContent=data.camera&&data.camera!=='running'?'Camera off · No hand coordinates':'No valid hand coordinates';return;}
                    trackPointing(data.hand_input?.hand_pose==='pointing');
                    // This evaluation uses coordinates only. Thumb/pinch gestures
                    // never generate clicks; physical F4/manual press remain active.
                    window.DotdewInput.move(pt[0],pt[1]);
                    trackingStatus.textContent=`Hand coordinates ${pt[0].toFixed(1)}, ${pt[1].toFixed(1)} · ${held?'Pressed':detail?'Pointing (detail)':'Exploring'}`;
                }catch{stopHold();setDetail(false);valid=false;hold.disabled=true;trackingStatus.textContent='Invalid hand-coordinate message';}
            };
            socket.onerror=()=>{trackingStatus.textContent='Could not connect to the hand-tracking server';};
            socket.onclose=()=>{stopHold();setDetail(false);valid=false;hold.disabled=true;socket=null;button.disabled=false;button.textContent='Connect hand tracking';trackingStatus.textContent='Disconnected';};
        }catch(error){socket=null;button.disabled=false;trackingStatus.textContent=error.message;}
    });
    // Connect once on load, as soon as the server reports a camera delivering frames.
    function probeTracking(){
        if(!autoConnect||socket)return;
        let probe,ready=false;
        try{probe=new WebSocket(new URL(document.getElementById('tracking-url').value).href);}
        catch{setTimeout(probeTracking,2000);return;}
        probe.onmessage=event=>{
            try{
                const data=JSON.parse(event.data);ready=data.type==='tracking'&&data.camera==='running'&&data.reason!=='frame_timeout';
                if(data.type==='tracking')showCamera(data.camera,data.camera_error);
            }catch{}
            if(ready||!autoConnect)probe.close();
        };
        probe.onclose=()=>{
            if(!autoConnect||socket)return;
            if(ready)button.click();else setTimeout(probeTracking,2000);
        };
    }
    probeTracking();
    setInterval(()=>{if(valid&&Date.now()-lastFrame>1500){valid=false;hold.disabled=true;stopHold();setDetail(false);trackingStatus.textContent='Hand tracking timed out';}},500);
}
