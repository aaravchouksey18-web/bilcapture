#include "arduino_stubs/Arduino.h"
#include "arduino_stubs/Wire.h"
#include <iostream>
FakeClock fakeClock;SerialMock Serial;WireMock Wire(fakeClock);
#include "../bilcapture_passive_raw/bilcapture_passive_raw.ino"
int main(){
 setup();assert(Wire.timeout==25);assert(Wire.writes==0);assert(sequence==0);
 Serial.send("sample\n");loop();assert(sequence==1);assert(Serial.output.find("\"status\":\"OK\"")!=std::string::npos);assert(Wire.frames==1&&Wire.regs[0]==0);
 Serial.send("sample\n");loop();assert(sequence==2&&Wire.frames==2);
 Serial.send("sleep\r\n");loop();assert(sequence==3);assert(Serial.output.find("SLEEPING")!=std::string::npos);
 Serial.send(std::string(30,'a')+"\nBAD\n\n");loop();assert(sequence==3);assert(Serial.output.find("COMMAND_ERROR")!=std::string::npos);
 Wire.neverValid=true;Serial.send("sample\n");loop();assert(sequence==4);assert(Serial.output.find("VALID_TIMEOUT")!=std::string::npos);assert(Wire.regs[0]==0);
 Wire.neverValid=false;Serial.send("sample\n");loop();assert(sequence==5&&Wire.frames==3);
 Wire.beginOK=false;setup();Serial.send("sample\n");loop();assert(sequence==6);assert(Serial.output.find("BUS_ERROR")!=std::string::npos);
 std::cout<<"PASS actual sketch setup/loop: no boot sampling, fixed pins/bus timeout, two fresh frames, sleep, CRLF, overflow, unknown/empty commands, timeout/recovery, begin failure\n";
}
