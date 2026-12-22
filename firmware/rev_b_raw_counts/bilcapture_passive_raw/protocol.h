#pragma once
#include "acquisition.h"
#include <stdio.h>
namespace Passive {
// One JSON line per request; failures have null channels, never last-good values.
inline void format(char* dst,size_t size,const Result& r,uint32_t seq,bool synthetic=false) {
 char channels[96];
 if(r.fresh)snprintf(channels,sizeof(channels),"\"c\":%u,\"r\":%u,\"g\":%u,\"b\":%u",r.c,r.r,r.g,r.b);
 else snprintf(channels,sizeof(channels),"\"c\":null,\"r\":null,\"g\":null,\"b\":null");
 snprintf(dst,size,"{\"schema\":\"bilcapture.passive.v1\",\"synthetic\":%s,\"seq\":%lu,\"status\":\"%s\",\"fresh\":%s,\"shutdown_verified\":%s,\"atime\":246,\"gain\":1,\"elapsed_ms\":%lu,%s}",
 synthetic?"true":"false",(unsigned long)seq,name(r.status),r.fresh?"true":"false",
 r.shutdown_verified?"true":"false",(unsigned long)r.elapsed_ms,channels);
}
}
