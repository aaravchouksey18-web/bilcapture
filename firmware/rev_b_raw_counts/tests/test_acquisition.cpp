#include "../bilcapture_passive_raw/acquisition.h"
#include "../bilcapture_passive_raw/protocol.h"
#include "mock_bus.h"
#include <iostream>
#include <cstring>
unsigned checks=0;
void check(bool v){++checks;assert(v);}
void failClosed(const Passive::Result& r){check(!r.fresh);check(r.c==0&&r.r==0&&r.g==0&&r.b==0);}
int main(){
 using namespace Passive;
 FakeClock c;MockBus b(c);auto r=acquire(b,c);
 check(r.status==Status::Ok&&r.fresh&&r.shutdown_verified);
 check(r.c==100&&r.r==101&&r.g==102&&r.b==103);
 check(r.elapsed_ms>=93&&r.elapsed_ms<200);check(b.regs[0]==0);check(b.frames==1);
 const unsigned baselineOps=b.operations,baselineWrites=b.writeCalls;
 r=acquire(b,c);check(r.status==Status::Ok&&r.c==200&&b.frames==2);
 // Saturation is an explicit quality status, not a diagnostic estimate.
 {FakeClock x;MockBus m(x);m.saturated=true;auto q=acquire(m,x);check(q.status==Status::Saturated&&q.fresh);}
 {FakeClock x;MockBus m(x);m.regs[0x12]=0x4D;auto q=acquire(m,x);check(q.status==Status::WrongIdentity);check(m.writes==0);failClosed(q);}
 {FakeClock x;MockBus m(x);m.regs[0x13]=1;m.avalidStuck=true;auto q=acquire(m,x);check(q.status==Status::StaleValid&&q.shutdown_verified);check(m.frames==0);failClosed(q);}
 {FakeClock x;MockBus m(x);m.neverValid=true;auto q=acquire(m,x);check(q.status==Status::ValidTimeout&&q.shutdown_verified);check(q.elapsed_ms<=200);failClosed(q);}
 {FakeClock x;MockBus m(x);m.corruptConfig=true;auto q=acquire(m,x);check(q.status==Status::ConfigMismatch);failClosed(q);}
 {FakeClock x;MockBus m(x);m.shutdownFault=true;auto q=acquire(m,x);check(q.status==Status::ShutdownFailed&&!q.shutdown_verified);failClosed(q);}
 {FakeClock x;MockBus m(x);m.resetOnStop=true;auto q=acquire(m,x);check(q.status==Status::ConfigMismatch);failClosed(q);}
 {FakeClock x;MockBus m(x);m.dropBytes=true;auto q=acquire(m,x);check(q.status==Status::BusError&&q.shutdown_verified);failClosed(q);}
 {FakeClock x;MockBus m(x);m.badRead=true;auto q=acquire(m,x);check(q.status==Status::BusError);failClosed(q);}
 // Inject NACK/request failures at EVERY transaction on success path.
 for(unsigned op=1;op<=baselineOps;op++){
  FakeClock x;MockBus m(x);m.failAt=op;auto q=acquire(m,x);failClosed(q);check(x.now()<1000);
 }
 // Inject short local writes at EVERY byte written on success path.
 for(unsigned op=1;op<=baselineWrites;op++){
  FakeClock x;MockBus m(x);m.writeShortAt=op;auto q=acquire(m,x);failClosed(q);
 }
 {FakeClock x;x.t=0xFFFFFFE0;MockBus m(x);auto q=acquire(m,x);check(q.status==Status::Ok&&q.elapsed_ms==93);}
 {FakeClock x;MockBus m(x);auto q=sleep(m);check(q.status==Status::Sleeping&&q.shutdown_verified&&!q.fresh);}
 {FakeClock x;MockBus m(x);m.regs[0x12]=0;auto q=sleep(m);check(q.status==Status::WrongIdentity&&m.writes==0);}
 {char buf[384];Result q;format(buf,sizeof(buf),q,1);check(strstr(buf,"\"c\":null"));check(strstr(buf,"BUS_ERROR"));}
 std::cout<<"PASS "<<checks<<" assertions; "<<baselineOps<<" transaction fault sites; "<<baselineWrites<<" byte-write fault sites\n";
}
