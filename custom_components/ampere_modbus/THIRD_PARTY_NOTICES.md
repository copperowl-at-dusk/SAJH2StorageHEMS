# Third-party notices

MAG SAJ H2 Storage Connect is published under the [MIT License](LICENSE). It contains or is derived from the works below. Their notices must stay with every copy.

## home-assistant-ampere-storage-pro-modbus (dboeni)

The integration started from this project. Since version 2.5.0 the main sensors, the status and fault tables and the read functions are written anew from the SAJ protocol (`core_values.py`); what remains in common are generic Home Assistant patterns and the sensor keys, which stay unchanged so that existing installations keep their entity IDs and history. The notice below stays for the earlier versions that contain its code, and as credit for the start.
Source: https://github.com/dboeni/home-assistant-ampere-storage-pro-modbus

```
MIT License

Copyright (c) 2023 dboeni

Permission is hereby granted, free of charge, to any person obtaining a copy
of this software and associated documentation files (the "Software"), to deal
in the Software without restriction, including without limitation the rights
to use, copy, modify, merge, publish, distribute, sublicense, and/or sell
copies of the Software, and to permit persons to whom the Software is
furnished to do so, subject to the following conditions:

The above copyright notice and this permission notice shall be included in all
copies or substantial portions of the Software.

THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR
IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY,
FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE
AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER
LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM,
OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN THE
SOFTWARE.
```

## home-assistant-saj-h2-modbus (stanus74)

The fault texts in `const.py` match this project, and the SOC protective rules follow its documentation.
Source: https://github.com/stanus74/home-assistant-saj-h2-modbus

```
MIT License

Copyright (c) 2024 Holger Freier

Permission is hereby granted, free of charge, to any person obtaining a copy
of this software and associated documentation files (the "Software"), to deal
in the Software without restriction, including without limitation the rights
to use, copy, modify, merge, publish, distribute, sublicense, and/or sell
copies of the Software, and to permit persons to whom the Software is
furnished to do so, subject to the following conditions:

The above copyright notice and this permission notice shall be included in all
copies or substantial portions of the Software.

THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR
IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY,
FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE
AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER
LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM,
OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN THE
SOFTWARE.
```

## SunCalc (Volodymyr Agafonkin)

The sun and moon position and the moon phase in `www/ampere-house-card.js` are adapted from SunCalc.
Source: https://github.com/mourner/suncalc

```
Copyright (c) 2026, Volodymyr Agafonkin
All rights reserved.

Redistribution and use in source and binary forms, with or without modification, are
permitted provided that the following conditions are met:

   1. Redistributions of source code must retain the above copyright notice, this list of
      conditions and the following disclaimer.

   2. Redistributions in binary form must reproduce the above copyright notice, this list
      of conditions and the following disclaimer in the documentation and/or other materials
      provided with the distribution.

THIS SOFTWARE IS PROVIDED BY THE COPYRIGHT HOLDERS AND CONTRIBUTORS "AS IS" AND ANY
EXPRESS OR IMPLIED WARRANTIES, INCLUDING, BUT NOT LIMITED TO, THE IMPLIED WARRANTIES OF
MERCHANTABILITY AND FITNESS FOR A PARTICULAR PURPOSE ARE DISCLAIMED. IN NO EVENT SHALL THE
COPYRIGHT HOLDER OR CONTRIBUTORS BE LIABLE FOR ANY DIRECT, INDIRECT, INCIDENTAL, SPECIAL,
EXEMPLARY, OR CONSEQUENTIAL DAMAGES (INCLUDING, BUT NOT LIMITED TO, PROCUREMENT OF
SUBSTITUTE GOODS OR SERVICES; LOSS OF USE, DATA, OR PROFITS; OR BUSINESS INTERRUPTION)
HOWEVER CAUSED AND ON ANY THEORY OF LIABILITY, WHETHER IN CONTRACT, STRICT LIABILITY, OR
TORT (INCLUDING NEGLIGENCE OR OTHERWISE) ARISING IN ANY WAY OUT OF THE USE OF THIS
SOFTWARE, EVEN IF ADVISED OF THE POSSIBILITY OF SUCH DAMAGE.
```

## Data shown by the integration

These services are requested at run time; no data of theirs is part of this repository.

- **Open-Meteo**: weather data by [Open-Meteo.com](https://open-meteo.com/), licensed under [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). The integration processes the data (conversion to PV power, correction, weighting). The free API is for non-commercial use.
- **Deutscher Wetterdienst (DWD)**: origin of the ICON model data provided by Open-Meteo, modified.
- **EUMETSAT** (satellite radiation via Open-Meteo, SAF products under CC BY 4.0): contains modified EUMETSAT data.
- **Forecast.Solar**: PV forecast by [Forecast.Solar](https://forecast.solar/). Its terms ask apps to show this link; the solar card shows it while the source is in use.
- **Solcast** (optional, own account): PV forecast by [Solcast](https://solcast.com/). The home user terms allow non-commercial home use only and no sharing of the data with third parties.

## Icon

The integration icon in `custom_components/ampere_modbus/brand/` (house with PV roof and battery) is an own drawing for this project, under the MIT License of this repository; the SVG sources are in `tools/brand/`. It uses no logo of another company.

## Names and hardware

- **SAJ** – Guangzhou Sanjing Electric Co., Ltd., Guangzhou, China – makes the H2 hybrid inverters, the B2 high-voltage batteries and the HS2 all-in-one system this integration talks to.
- **Ampere.StoragePro** (also written Ampere Storage Pro) is a storage system sold by **Energiekonzepte Deutschland GmbH (EKD)**, Leipzig; its datasheets name **AMPERE German Electric Innovation GmbH**, Taucha. Insolvency proceedings over EKD were opened on 1 December 2026 (Amtsgericht Leipzig), and EKD has ceased business. According to community reports and matching datasheet values, the version with an SAJ H2 inverter and B2 battery works with this integration; no EKD datasheet names SAJ. The older **Ampere.Storage** (made by SolarMax) is different hardware and is not supported. The datasheet values of the newer Ampere.StoragePro E3 do not match H2 and B2; check its type plate.

SAJ, Ampere, Ampere.StoragePro, EKD, KiwiGrid, Tibber, Home Assistant and other names belong to their owners. They are used only to describe compatibility. This project is not affiliated with, endorsed by or supported by any of them.
