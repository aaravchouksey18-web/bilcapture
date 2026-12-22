#include "../bilcapture_passive_raw/acquisition.h"
#include "../bilcapture_passive_raw/protocol.h"
#include "mock_bus.h"
#include <iostream>
int main(){
 FakeClock clock;MockBus bus(clock);
 std::cout<<"# SYNTHETIC MOCK ONLY; no device or optical measurement\n";
 for(unsigned seq=1;seq<=5;++seq){
  bus.neverValid=(seq==3);bus.saturated=(seq==5);
  auto r=Passive::acquire(bus,clock);char line[384];
  Passive::format(line,sizeof(line),r,seq,true);std::cout<<line<<'\n';
 }
}
