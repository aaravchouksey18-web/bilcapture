#include "../bilcapture_passive_raw/acquisition.h"
#include "../bilcapture_passive_raw/protocol.h"
#include "mock_bus.h"
#include <iostream>
int main(){
 FakeClock c;MockBus b(c);Passive::acquire(b,c);unsigned n=b.operations;unsigned seq=0;
 for(unsigned i=0;i<=n;++i){FakeClock x;MockBus m(x);m.failAt=i;auto r=Passive::acquire(m,x);char out[384];Passive::format(out,sizeof(out),r,++seq,true);std::cout<<out<<'\n';}
}
