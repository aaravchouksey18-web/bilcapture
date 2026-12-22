#pragma once
#include <stdint.h>
#include <stddef.h>
#include <string>
#include "../mock_bus.h"
extern FakeClock fakeClock;
inline uint32_t millis(){return fakeClock.now();}
inline void delay(uint32_t ms){fakeClock.wait(ms);}
struct SerialMock {
 std::string input, output;size_t at=0;
 void begin(unsigned n){assert(n==115200);}
 int available(){return int(input.size()-at);}
 int read(){return available()?input[at++]:-1;}
 void println(const char* s){output+=s;output+='\n';}
 void send(const std::string& s){input=s;at=0;}
};
extern SerialMock Serial;
// Deliberately no pinMode/digitalWrite/analogWrite/LED API: adding them breaks mock compilation.
