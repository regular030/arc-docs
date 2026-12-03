'use strict';
// Independent event-level specification of the owner-requested prototype.
// NC is the already-conditioned STOP_LOOP_OK level. NO filtering is represented
// by parameterized edge delays, not an analog model or a guaranteed RC bound.
// These tests do not qualify contact transfer, HC74 recovery/removal, PCB wiring,
// controller behavior, firmware, shorts, or safety integrity.
const assert=require('node:assert/strict');
const {test}=require('node:test');
const wiring=require('./page-04-one-button-connections.json');

class Chain {
  constructor({releaseDelay=10,pressDelay=2,clockSource='no',nc=true,no=false}={}) {
    Object.assign(this,{now:0,releaseDelay,pressDelay,clockSource,nc,no,
      powered:true,powerGood:false,wdQualified:false,ready:false,q:false,
      clock:true,prevClock:true,due:no?pressDelay:null,target:no?false:true});
    this.evaluate();
  }
  get health(){return this.powered&&this.powerGood&&this.wdQualified&&this.ready&&this.nc;}
  get oeN(){return !this.health;}
  get outputs(){return Array(4).fill(this.powered&&!this.oeN&&this.q);}
  evaluate(){
    if(!this.health)this.q=false;
    else if(this.clock&&!this.prevClock)this.q=true;
    this.prevClock=this.clock;
  }
  advance(t){
    assert.ok(t>=this.now);
    if(this.due!==null&&this.due<=t){
      this.now=this.due;this.due=null;this.clock=this.target;this.evaluate();
    }
    this.now=t;this.evaluate();return this;
  }
  set(t,changes){
    this.advance(t);
    const oldSource=this.clockSource==='no'?this.no:!this.nc;
    Object.assign(this,changes);
    const source=this.clockSource==='no'?this.no:!this.nc;
    this.evaluate();
    if(source!==oldSource){
      this.target=!source;
      this.due=t+(source?this.pressDelay:this.releaseDelay);
    }
    return this;
  }
}
function healthy(options={}){
  const c=new Chain(options);c.set(500,{powerGood:true,wdQualified:true,ready:true});
  assert.equal(c.q,false);return c;
}
function cycle(c,{gap=1}={}){
  c.set(c.now+1,{nc:false});c.set(c.now+1,{no:true});
  c.advance(c.now+Math.max(20,c.pressDelay+1));
  assert.equal(c.clock,false);
  const release=c.now+1;c.set(release,{no:false});c.set(release+gap,{nc:true});
  c.advance(Math.max(c.now,release+c.releaseDelay+1));return c;
}

test('one three-pin connector uses COM, NC and NO; no separate ARM button',()=>{
  assert.equal(wiring.connector.code,'C144394');
  assert.deepEqual(wiring.connector.pins.map(p=>[p.pin,p.net]),[
    [1,'STOP_SEND'],[2,'STOP_RETURN'],[3,'ESTOP_NO_RETURN']]);
  assert.equal(wiring.partsDelta.removeTwoPinHeaders,2);
  assert.equal(wiring.partsDelta.newLogicICs,0);
  assert.ok(wiring.rewire.some(p=>p.ref==='Former ARM 10 kΩ pull-up'&&p.a==='ESTOP_NO_SENSE'&&p.b==='GND'));
});

test('NO filter drives the Schmitt clock; health still clears the latch independently',()=>{
  const pin=(ref,p)=>wiring.retainedPins.find(x=>x.ref===ref&&x.pin===p)?.net;
  assert.equal(pin('U33',5),'ESTOP_NO_SENSE');assert.equal(pin('U33',6),'ARM_CLOCK');
  assert.equal(pin('U32',3),'ARM_CLOCK');assert.equal(pin('U32',1),'HEALTH_OK');
  assert.equal(pin('U32',2),'LOGIC_3V3');assert.equal(pin('U32',4),'LOGIC_3V3');
});

test('cold startup with the button already released remains stopped',()=>{
  const c=healthy();c.advance(10000);assert.deepEqual(c.outputs,[false,false,false,false]);
});

test('normal physical press and healthy twist-release produce permission',()=>{
  const c=healthy();cycle(c);assert.deepEqual(c.outputs,[true,true,true,true]);
});

test('STOP opening clears permission before the delayed NO clock changes',()=>{
  const c=cycle(healthy());c.set(c.now+1,{nc:false});
  assert.equal(c.clock,true);assert.equal(c.q,false);assert.equal(c.oeN,true);
  assert.deepEqual(c.outputs,[false,false,false,false]);
});

for(const signal of ['powerGood','wdQualified','ready'])test(`${signal} recovery alone does not re-arm`,()=>{
  const c=cycle(healthy());c.set(c.now+1,{[signal]:false});
  assert.equal(c.q,false);c.set(c.now+1,{[signal]:true});c.advance(c.now+1000);
  assert.equal(c.q,false);cycle(c);assert.equal(c.q,true);
});

test('a released switch cable unplug/replug never makes a NO arming edge',()=>{
  const c=cycle(healthy());c.set(c.now+1,{nc:false,no:false});c.advance(c.now+100);
  c.set(c.now+1,{nc:true,no:false});c.advance(c.now+1000);assert.equal(c.q,false);
});

test('an open NC lead always blocks permission',()=>{
  const c=healthy();c.set(c.now+1,{nc:false,no:true});c.advance(c.now+20);
  c.set(c.now+1,{no:false});c.advance(c.now+100);assert.equal(c.health,false);assert.equal(c.q,false);
});

test('an open NO lead prevents a press/release from arming',()=>{
  const c=healthy();c.set(c.now+1,{nc:false});c.advance(c.now+100);
  c.set(c.now+1,{nc:true});c.advance(c.now+100);assert.equal(c.q,false);
});

test('NO lead opening while STOP is pressed cannot arm on later NC restoration',()=>{
  const c=healthy();c.set(c.now+1,{nc:false,no:true});c.advance(c.now+20);
  c.set(c.now+1,{no:false});c.advance(c.now+100);
  c.set(c.now+1,{nc:true});c.advance(c.now+100);assert.equal(c.q,false);
});

test('NO stuck high supplies no release edge',()=>{
  const c=healthy({nc:false,no:true});c.set(c.now+1,{nc:true});c.advance(c.now+1000);assert.equal(c.q,false);
});

test('pressing through startup and releasing after readiness can arm',()=>{
  const c=healthy({nc:false,no:true});c.set(c.now+1,{no:false});c.set(c.now+1,{nc:true});
  c.advance(c.now+100);assert.equal(c.q,true);
});

test('a release edge consumed while unhealthy is not queued for recovery',()=>{
  const c=new Chain();cycle(c);assert.equal(c.q,false);
  c.set(c.now+100,{powerGood:true,wdQualified:true,ready:true});assert.equal(c.q,false);
  cycle(c);assert.equal(c.q,true);
});

test('contact-transfer timing sweep either arms after valid health or remains stopped',()=>{
  for(const releaseDelay of [4,10,30])for(const gap of [0,1,5,20,50]){
    const c=healthy({releaseDelay});cycle(c,{gap});
    assert.equal(c.q,gap<releaseDelay,`delay ${releaseDelay}, NC gap ${gap}`);
    if(gap>=releaseDelay){cycle(c,{gap:0});assert.equal(c.q,true);}
  }
});

test('bounce before a stable NO release cancels the pending clock edge',()=>{
  const c=healthy();c.set(c.now+1,{nc:false,no:true});c.advance(c.now+20);
  c.set(c.now+1,{no:false});c.set(c.now+2,{no:true});c.advance(c.now+20);
  assert.equal(c.q,false);assert.equal(c.clock,false);
  c.set(c.now+1,{no:false});c.set(c.now+1,{nc:true});c.advance(c.now+20);assert.equal(c.q,true);
});

test('independent output enables block a deliberately stale HIGH latch under faults',()=>{
  for(const signal of ['nc','powerGood','wdQualified','ready','powered']){
    const c=cycle(healthy());c.set(c.now+1,{[signal]:false});c.q=true;
    assert.equal(c.oeN,true);assert.deepEqual(c.outputs,[false,false,false,false]);
  }
});

test('negative control: arming from NC recovery would arm after reconnecting a released cable',()=>{
  const good=healthy(),bad=healthy({clockSource:'nc'});
  for(const c of [good,bad]){
    c.set(c.now+1,{nc:false});c.advance(c.now+20);c.set(c.now+1,{nc:true});c.advance(c.now+100);
  }
  assert.equal(good.q,false);assert.equal(bad.q,true);
});

test('diagnostic boundary: a short that holds NC healthy is not detected by this simple circuit',()=>{
  const c=cycle(healthy());c.set(c.now+1,{no:true});c.advance(c.now+20);
  assert.equal(c.nc,true);assert.equal(c.health,true);assert.equal(c.q,true);
  // This intentionally records a limitation; it is not a certified dual-channel circuit.
});
