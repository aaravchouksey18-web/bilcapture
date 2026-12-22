#pragma once
#include <stdint.h>
#include <stddef.h>

// Passive Rev B only. No light-source, estimator, GPIO or actuator interface.
namespace Passive {
constexpr uint8_t kAddress=0x29, kATime=0xF6, kGain=0; // 24ms nominal, 1x
constexpr uint32_t kWarmupMs=3, kFrameGuardMs=30, kDeadlineMs=150;
constexpr uint32_t kCountLimit=(256u-kATime)*1024u;
constexpr uint16_t kSaturation=kCountLimit>65535u?65535u:uint16_t(kCountLimit);
enum class Status { Ok, Saturated, BusError, WrongIdentity, ConfigMismatch,
                    StaleValid, ValidTimeout, ShutdownFailed, Sleeping };
inline const char* name(Status s) {
 switch(s) {
 case Status::Ok:return "OK"; case Status::Saturated:return "SATURATED";
 case Status::BusError:return "BUS_ERROR"; case Status::WrongIdentity:return "WRONG_IDENTITY";
 case Status::ConfigMismatch:return "CONFIG_MISMATCH"; case Status::StaleValid:return "STALE_VALID";
 case Status::ValidTimeout:return "VALID_TIMEOUT"; case Status::ShutdownFailed:return "SHUTDOWN_FAILED";
 case Status::Sleeping:return "SLEEPING";
 } return "INTERNAL_ERROR";
}
struct Result {
 Status status=Status::BusError;
 bool fresh=false, shutdown_verified=false;
 uint16_t c=0,r=0,g=0,b=0;
 uint32_t elapsed_ms=0;
};
template<class Bus> bool read(Bus& b,uint8_t reg,uint8_t* dst,uint8_t n) {
 b.beginTransmission(kAddress);
 if(b.write(uint8_t(0x80|(n>1?0x20:0)|reg))!=1){b.endTransmission(true);return false;}
 if(b.endTransmission(false)!=0)return false;
 if(b.requestFrom(kAddress,n,true)!=n){for(unsigned i=0;i<32 && b.available();++i)b.read();return false;}
 for(uint8_t i=0;i<n;++i){if(!b.available())return false;int v=b.read();if(v<0)return false;dst[i]=uint8_t(v);}
 return true;
}
template<class Bus> bool write(Bus& b,uint8_t reg,uint8_t value) {
 b.beginTransmission(kAddress);
 if(b.write(uint8_t(0x80|reg))!=1){b.endTransmission(true);return false;}
 bool ok=b.write(value)==1;
 return b.endTransmission(true)==0 && ok;
}
template<class Bus> bool matches(Bus& b,uint8_t reg,uint8_t value) {
 uint8_t v=0;return read(b,reg,&v,1)&&v==value;
}
template<class Bus> bool stop(Bus& b) {
 // No retries: bounded best effort. A failed transaction cannot prove power-down.
 return write(b,0x00,0)&&matches(b,0x00,0);
}
template<class Bus> Result sleep(Bus& b) {
 Result out;uint8_t id=0;
 if(!read(b,0x12,&id,1))return out;
 if(id!=0x44){out.status=Status::WrongIdentity;return out;}
 out.shutdown_verified=stop(b);
 out.status=out.shutdown_verified?Status::Sleeping:Status::ShutdownFailed;
 return out;
}
template<class Bus,class Clock> Result acquire(Bus& b,Clock& clock) {
 Result out; const uint32_t began=clock.now();
 bool identified=false;
 auto finish=[&](Status status) {
   out.status=status;
   if(identified && !out.shutdown_verified)out.shutdown_verified=stop(b);
   if(identified && !out.shutdown_verified)out.status=Status::ShutdownFailed;
   if(out.status!=Status::Ok && out.status!=Status::Saturated){out.fresh=false;out.c=out.r=out.g=out.b=0;}
   out.elapsed_ms=uint32_t(clock.now()-began);return out;
 };
 uint8_t id=0,v=0;
 if(!read(b,0x12,&id,1))return finish(Status::BusError);
 if(id!=0x44)return finish(Status::WrongIdentity);
 identified=true;
 if(!stop(b))return finish(Status::BusError);
 // Drain any previous conversion; never infer freshness from a retained AVALID.
 clock.wait(kFrameGuardMs);
 if(!write(b,0x01,kATime)||!write(b,0x0F,kGain))return finish(Status::BusError);
 if(!matches(b,0x01,kATime)||!matches(b,0x0F,kGain))return finish(Status::ConfigMismatch);
 if(!write(b,0x00,1)||!matches(b,0x00,1))return finish(Status::BusError);
 clock.wait(kWarmupMs); // datasheet minimum 2.4ms after PON
 if(!read(b,0x13,&v,1))return finish(Status::BusError);
 if(v&1)return finish(Status::StaleValid);
 if(!write(b,0x00,3)||!matches(b,0x00,3))return finish(Status::BusError);
 const uint32_t enabled=clock.now();
 bool valid=false;
 for(unsigned poll=0;poll<150;++poll) {
   if(uint32_t(clock.now()-enabled)>=kDeadlineMs)break;
   if(!read(b,0x13,&v,1))return finish(Status::BusError);
   const uint32_t elapsed=uint32_t(clock.now()-enabled);
   if(elapsed>=kDeadlineMs)break;
   if((v&1) && elapsed>=kFrameGuardMs){valid=true;break;}
   clock.wait(1);
 }
 if(!valid)return finish(Status::ValidTimeout);
 // Stop ADC, allow an in-progress cycle to settle, leave oscillator on
 // while reading: no cross-channel rollover during the 8-byte burst.
 if(!write(b,0x00,1)||!matches(b,0x00,1))return finish(Status::BusError);
 clock.wait(kFrameGuardMs);
 if(!matches(b,0x00,1)||!matches(b,0x12,0x44)||!matches(b,0x01,kATime)||!matches(b,0x0F,kGain))
   return finish(Status::ConfigMismatch);
 uint8_t raw[8]={};
 if(!read(b,0x14,raw,8))return finish(Status::BusError);
 if(!stop(b))return finish(Status::BusError);
 out.shutdown_verified=true;
 out.c=uint16_t(raw[0])|(uint16_t(raw[1])<<8);
 out.r=uint16_t(raw[2])|(uint16_t(raw[3])<<8);
 out.g=uint16_t(raw[4])|(uint16_t(raw[5])<<8);
 out.b=uint16_t(raw[6])|(uint16_t(raw[7])<<8);
 out.fresh=true;
 return finish((out.c>=kSaturation||out.r>=kSaturation||out.g>=kSaturation||out.b>=kSaturation)
               ?Status::Saturated:Status::Ok);
}
}
