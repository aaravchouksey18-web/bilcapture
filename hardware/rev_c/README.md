# Bilcapture Rev C: full instrument board (22 Dec 2026)

70 x 45 mm, 4 layers (signal, ground, 3.3 V, signal). **Design only: not built, not powered, no firmware yet. Not for use on people.**

Open `bilcapture_rev_c.kicad_pro` in KiCad 10. Pictures: `../../docs/`. Schematic: `bilcapture_rev_c_schematic.pdf`. 3D: `bilcapture_rev_c.step`.
For a board house: `bilcapture_rev_c_gerbers.zip`. For assembly: `fab/bom.csv`, `fab/positions.csv`.

## Blocks
| Block | Parts |
|---|---|
| USB-C input | J1, 0.75 A resettable fuse F1, ESD chip U1 |
| Charger | U2 MCP73831, 213 mA (1000 V / 4.7 k); D4 lights while charging |
| USB or battery switch-over | D1, Q1 |
| Cell protection | U3 DW01A with Q2, Q3 |
| Supplies | U4 3.3 V digital, U5 3.3 V low-noise for the sensor, U11 5 V for the LEDs |
| Controller | U6 ESP32-C3-WROOM-02, USB programming, BOOT and RESET buttons |
| Optics (bottom side) | U7 TCS34725, D2 blue 465 nm, D3 green 515 nm, TH1 temperature |
| LED drivers | U8 with Q4, Q5, 10 ohm sense; one shared reference U9 |
| LED time limit | U10, nominal 47 ms after the last trigger |

## Pins (different from Rev B and from the old firmware)
| GPIO | Use |
|---|---|
| 0 / 1 | battery voltage (half) / LED temperature |
| 3 / 20 | SCAN / TAG button, low when pressed |
| 4 / 5 | blue / green LED **off when high**, on when low |
| 6 / 7 | SDA / SCL (sensor 0x29 and display) |
| 10 | LED_ARM: a rising edge allows light for about 47 ms |
| 18 / 19 | USB D- / D+ |

## Checks on these files
ERC: 0. DRC: 0 errors, 0 open connections, 12 cosmetic warnings (print at the board edge, label overlaps, library copies). 111 parity notices are description text and parts-list flags. All 269 pad nets match the schematic. No copper under the antenna on any layer. LED current in ngspice: 19.8 mA with one channel on; zero after the time limit.

## Before ordering
1. Have someone else read the schematic. Rule checks do not find wrong ideas.
2. Compare the footprints of J1, J2, SW1, U7 and L1 with the parts you actually buy. Capacitor and resistor part numbers are not chosen yet.
3. The TCS34725 is discontinued by ams OSRAM, so check stock first.
4. Check battery polarity against the + and - marks at J2. A reversed cell is not protected against. Use a cell of 250 mAh or more.
5. First power-up: current-limited supply, no battery, LEDs facing away.

The 47 ms limit covers a firmware stop only. Firmware that keeps pulsing LED_ARM can hold an LED on. It is not an eye-safety limit; that needs an IEC 62471 assessment.
The bodies of J1, J2, L1 and U7 in the 3D model are simplified shapes. The Rev B fixture was not checked with this board.
