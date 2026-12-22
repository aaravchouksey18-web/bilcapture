#include <Arduino.h>
#include <Wire.h>
#include "acquisition.h"
#include "protocol.h"
#include <string.h>
constexpr int SDA_PIN=6,SCL_PIN=7;
struct RealClock { uint32_t now(){return millis();} void wait(uint32_t ms){delay(ms);} } clockSource;
bool busReady=false;
uint32_t sequence=0;
char command[24]={};size_t used=0;bool overflow=false;
void setup(){
 Serial.begin(115200);
 busReady=Wire.begin(SDA_PIN,SCL_PIN,100000);
 Wire.setTimeOut(25);
 // No acquisition at boot, no GPIO8/RGB or any emitter writes.
 Serial.println("# PASSIVE RAW ONLY: sample or sleep; no human/biological use; no estimator");
}
void loop(){
 while(Serial.available()){
  char c=char(Serial.read());
  if(c=='\r')continue;
  if(c!='\n'){if(used+1<sizeof(command))command[used++]=c;else overflow=true;continue;}
  command[used]=0;
  if(!overflow && (!strcmp(command,"sample")||!strcmp(command,"sleep"))){
   Passive::Result r;
   if(busReady)r=!strcmp(command,"sample")?Passive::acquire(Wire,clockSource):Passive::sleep(Wire);
   char line[384];Passive::format(line,sizeof(line),r,++sequence);Serial.println(line);
  }else Serial.println("# COMMAND_ERROR: expected sample or sleep");
  used=0;overflow=false;
 }
 delay(1);
}
