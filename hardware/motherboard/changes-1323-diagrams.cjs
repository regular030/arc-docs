module.exports=({txt,line,box,svg})=>({
'usb-esd-rails':svg('Connect the two open supply pins on the already placed D5 USB ESD array',1100,280,
txt(20,29,'D5 · USBLC6-2SC6 · add these two missing wires','bold')+
box(390,65,330,150,'D5 · existing ESD array','2 GND → board GND')+txt(408,174,'5 VBUS → VBUS_USBC')+
line(20,132,390,132)+txt(20,109,'GND','bold')+line(720,174,1060,174)+txt(790,149,'VBUS_USBC','bold')+
txt(20,251,'VBUS_USBC is the existing USB connector’s 5 V net. Do not connect D5 pin 5 to LOGIC_3V3.')+txt(20,276,'The data channels are already connected: DN / DNP through 1 / 6, DP / DPP through 3 / 4.')),
'reset-correction':svg('Correct SW2 and R58 and add the missing NRST filter capacitor',1100,430,
txt(20,29,'Correct RESET · R58 must pull up; SW2 must pull down when pressed','bold')+
txt(20,95,'LOGIC_3V3')+line(20,120,1050,120)+box(260,89,250,64,'R58 · existing 10 kΩ')+txt(790,98,'NRST → U1 pin 25','bold')+
line(620,120,620,195)+box(535,195,175,65,'ADD 100 nF','C14663')+line(620,260,620,305)+txt(595,332,'GND')+
line(900,120,900,195)+box(790,195,255,65,'SW2 · existing RESET','Pin 1 NRST · pin 2 GND')+line(900,260,900,305)+txt(875,332,'GND')+
txt(20,378,'Disconnect SW2 pin 2 from LOGIC_3V3 and connect it to GND.')+txt(20,408,'Disconnect R58’s other end from GND and connect it to LOGIC_3V3. Keep the actual NRST net name.')),
'mcu-monitor-signals':svg('Connect the two remaining current-monitor I2C nets at the STM32',1100,240,
box(20,45,335,150,'U38 INA226 · PDF 05','Pin 4 · PWR_I2C_SDA')+txt(38,161,'Pin 5 · PWR_I2C_SCL')+
box(765,45,315,150,'U1 STM32 · PDF 06','PF0 / 10 · SDA')+txt(783,161,'PF1 / 11 · SCL')+
line(355,98,765,98)+line(355,161,765,161)+txt(405,80,'PWR_I2C_SDA','bold')+txt(405,143,'PWR_I2C_SCL','bold')+
txt(20,231,'Place these exact labels on the two MCU pins. The INA226-side pull-ups and filter parts are already present.')),
'status-mcu-labels':svg('Add only missing MCU endpoints for three status LED nets',1100,320,
txt(20,29,'The LED paths and R76 / R77 / R78 pulldowns are now placed','bold')+
[['LED_ESTOP','PG4 / pad 89'],['LED_WATCHDOG','PG5 / pad 90'],['LED_PWR_FAULT','PG7 / pad 92']].map(([n,p],i)=>{let y=90+i*85;return box(20,y-28,350,58,n)+line(370,y,730,y)+box(730,y-28,350,58,'U1 '+p)}).join('')+
txt(20,313,'Add each existing LED net label to its corresponding STM32 pin; no duplicate LED or pulldown parts.')),
'usb-local-supply':svg('Provide separate local bypass pairs for analog supply and USB PHY',1100,355,
txt(20,29,'One pair is placed; two separate local pairs are required','bold')+
box(20,70,480,180,'Existing C56 · 1 µF + C57 · 100 nF','Allocate this pair to VDDA 33 / VREF+ 32')+txt(38,164,'LOGIC_3V3 → each cap → GND')+txt(38,205,'Place beside the analog supply pins')+
box(600,70,480,180,'ADD 1 µF + 100 nF','C15849 + C14663')+txt(618,164,'LOGIC_3V3 / VDD33USB 95 → GND')+txt(618,205,'Place beside U1 pin 95')+
txt(20,304,'Do not count the same C56 / C57 pair for both supply locations. No extra regulator is needed.')+txt(20,338,'The separate NRST filter capacitor is also missing and is listed in the RESET correction above.'))
});
