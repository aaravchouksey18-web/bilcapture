#pragma once
#include "Arduino.h"
struct WireMock:MockBus {
 bool beginOK=true;unsigned timeout=0;
 explicit WireMock(FakeClock& c):MockBus(c){}
 bool begin(int sda,int scl,unsigned hz){assert(sda==6&&scl==7&&hz==100000);return beginOK;}
 void setTimeOut(unsigned ms){timeout=ms;}
};
extern WireMock Wire;
