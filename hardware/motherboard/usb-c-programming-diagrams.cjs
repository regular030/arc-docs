module.exports=({txt,line,box,svg})=>({
'mcu-support':svg('Expose five named SWD recovery pads and finish remaining MCU signal mappings',1100,300,
box(20,45,360,210,'U1 · SWD recovery / debug','PA13 / 105 → MCU_SWDIO')+txt(38,133,'PA14 / 109 → MCU_SWCLK')+txt(38,170,'NRST / 25 → MCU_NRST')+txt(38,207,'LOGIC_3V3 reference + GND')+
line(380,102,730,102)+line(380,133,730,133)+line(380,170,730,170)+line(380,207,730,207)+box(730,45,350,210,'Five accessible pads','Use these exact net names')+txt(748,171,'Connect the programmer to')+txt(748,208,'the matching named pads')+
txt(20,287,'BOOT / RESET buttons are specified above. Signal table below lists the remaining monitor / STOP / LED connections.')),
'usb-port':svg('USB-C data contacts through ESD to the exact STM32H723 pins',1100,340,
txt(20,29,'USB-C data wiring · U1 STM32H723ZGT6','bold')+
box(20,65,280,240,'J_USB · C165948','TYPE-C-31-M-12')+
box(430,65,250,240,'USBLC6-2SC6','C7519 · ESD protection')+
box(820,65,260,240,'U1 · STM32H723','LQFP144 physical pins')+
line(300,165,430,165)+line(680,165,820,165)+
txt(38,158,'A7 + B7 · D−','bold')+txt(448,158,'1 ─ same channel ─ 6')+txt(838,158,'PA11 / 103 · USB_DM','bold')+
txt(316,143,'D−')+txt(713,143,'D−')+
line(300,245,430,245)+line(680,245,820,245)+
txt(38,238,'A6 + B6 · D+','bold')+txt(448,238,'3 ─ same channel ─ 4')+txt(838,238,'PA12 / 104 · USB_DP','bold')+
txt(316,223,'D+')+txt(713,223,'D+')+
txt(20,331,'Join each duplicate pair at the connector. Keep D+ and D− separate. No external D+ pull-up or 22 Ω resistors.')),
'usb-cc-power':svg('USB-C CC pulldowns and separate connector VBUS wiring',1100,500,
txt(20,29,'USB-C power and CC contacts · USB does not power this board','bold')+
txt(20,90,'A5 · CC1')+line(165,85,450,85)+box(450,57,240,58,'5.1 kΩ · C23186')+line(690,85,1020,85)+txt(955,67,'GND')+
txt(20,170,'B5 · CC2')+line(165,165,450,165)+box(450,137,240,58,'5.1 kΩ · C23186')+line(690,165,1020,165)+txt(955,147,'GND')+
txt(20,226,'Use two separate resistors. Do not join CC1 and CC2.')+
txt(20,279,'A4B9 + B4A9')+line(205,275,1045,275)+txt(340,254,'USB_VBUS_5V','bold')+txt(780,254,'USBLC6 pin 5')+
line(560,275,560,320)+box(480,320,165,62,'100 nF','C14663')+line(560,382,560,405)+txt(535,428,'GND')+
txt(20,378,'A1B12 + B1A12 → GND')+txt(20,410,'Shell pads 1 / 2 / 3 / 4 → GND')+txt(20,442,'A8 + B8 → NC; USBLC6 pin 2 → GND')+
txt(20,488,'USB_VBUS_5V connects only to this ESD / capacitor domain. Keep it separate from all motherboard power rails.')),
'usb-boot-reset':svg('BOOT0 and reset buttons with defaults for ROM DFU entry',1100,540,
txt(20,29,'Two small normally open buttons · C720477, pads 1 and 2','bold')+
txt(20,90,'LOGIC_3V3')+line(20,115,1040,115)+box(215,86,230,60,'SW_BOOT · NO')+txt(230,164,'Pad 1')+txt(380,164,'Pad 2')+txt(785,93,'U1 BOOT0 / 138','bold')+
line(610,115,610,172)+box(530,172,165,60,'10 kΩ','C25804')+line(610,232,610,252)+txt(585,276,'GND')+
txt(20,326,'LOGIC_3V3')+line(20,350,1040,350)+box(215,320,230,60,'10 kΩ · C25804')+txt(785,330,'U1 NRST / 25','bold')+
line(610,350,610,410)+box(530,410,165,62,'100 nF','C14663')+line(610,472,610,492)+txt(585,518,'GND')+
line(885,350,885,410)+box(775,410,240,62,'SW_RESET · NO','Pad 1 NRST · pad 2 GND')+line(885,472,885,492)+txt(860,518,'GND')+
txt(20,218,'Released BOOT → normal flash.')+txt(20,246,'Held BOOT + reset → ROM DFU.')+
txt(20,441,'Name reset net MCU_NRST.')+txt(20,475,'Also expose it on a recovery pad.')),
'usb-local-supply':svg('Local USB PHY decoupling at existing STM32 VDD33USB supply',1100,310,
txt(20,29,'Add local bypass at pin 95 · its LOGIC_3V3 wire is already present','bold')+
line(20,95,1025,95)+txt(20,76,'LOGIC_3V3')+txt(770,76,'U1 VDD33USB / 95','bold')+
line(340,95,340,145)+box(260,145,165,65,'1 µF','C15849')+line(340,210,340,250)+
line(620,95,620,145)+box(540,145,165,65,'100 nF','C14663')+line(620,210,620,250)+
line(220,250,990,250)+txt(775,275,'GND')+
txt(20,304,'Place this parallel pair beside pin 95. USB VBUS 5 V must never feed this pin.'))
});
