#pragma once
#include <stdint.h>
#include <vector>
#include <array>
#include <cassert>
struct FakeClock {
 uint32_t t=0;
 uint32_t now(){return t;}
 void wait(uint32_t ms){t+=ms;}
};
struct MockBus {
 FakeClock& clock;
 std::array<uint8_t,32> regs{};
 std::vector<uint8_t> tx,rx;
 size_t pos=0;
 unsigned operations=0,failAt=0,shortAt=0,writeShortAt=0,writeCalls=0;
 unsigned frames=0,writes=0,rawReads=0;
 uint8_t pointer=0;
 uint32_t started=0;
 bool avalidStuck=false,neverValid=false,shutdownFault=false,corruptConfig=false;
 bool dropBytes=false,badRead=false,resetOnStop=false,saturated=false;
 bool active=false;
 MockBus(FakeClock& c):clock(c){regs[0x12]=0x44;regs[1]=255;setData(999);}
 void setData(uint16_t x){for(unsigned i=0;i<4;i++){uint16_t v=x+i;regs[0x14+2*i]=v&255;regs[0x15+2*i]=v>>8;}}
 void update(){
  if(active && !neverValid && uint32_t(clock.now()-started)>=28){
   active=false;regs[0x13]=1;++frames;setData(saturated?10240:uint16_t(100*frames));
  }
 }
 void beginTransmission(uint8_t addr){assert(addr==0x29);tx.clear();}
 size_t write(uint8_t v){++writeCalls;if(writeCalls==writeShortAt)return 0;tx.push_back(v);return 1;}
 uint8_t endTransmission(bool stop=true){
  ++operations;if(operations==failAt)return 2;
  if(tx.empty())return 2;
  assert(tx[0]&0x80);pointer=tx[0]&0x1F;
  if(tx.size()==2){
   assert(stop);++writes;update();uint8_t v=tx[1];
   if(shutdownFault && pointer==0 && v==0)return 2;
   if(pointer==0){
    if(v==3 && regs[0]!=3){started=clock.now();active=true;}
    if(v!=3){active=false;if(!avalidStuck)regs[0x13]=0;}
    if(v==1 && resetOnStop && frames){regs[1]=255;regs[0xF]=0;}
   }
   regs[pointer]=corruptConfig && pointer==1?255:v;
  } else assert(tx.size()==1);
  return 0;
 }
 uint8_t requestFrom(uint8_t addr,uint8_t n,bool stop){
  assert(addr==0x29&&stop);++operations;update();rx.clear();pos=0;
  if(operations==failAt)return 0;
  if(pointer==0x14){assert(regs[0]==1);assert(tx[0]&0x20);++rawReads;}
  for(unsigned i=0;i<n;i++)rx.push_back(regs[(pointer+i)&31]);
  if(operations==shortAt){rx.pop_back();return n-1;}
  if(dropBytes && n==8)rx.pop_back();
  return n;
 }
 int available(){return int(rx.size()-pos);}
 int read(){if(badRead && pointer==0x14)return -1;return pos<rx.size()?rx[pos++]:-1;}
};
