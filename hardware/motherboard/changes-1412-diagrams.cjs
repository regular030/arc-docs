module.exports=({txt,line,box,svg})=>({
'stop-header-filters':svg('Add only the remaining STOP filter and ARM node correction',1100,390,
txt(20,29,'STOP header supply / sense wiring is now correct · finish these local nodes','bold')+
box(20,65,330,140,'STOP_SENSE · U33 pin 1','ADD 10 kΩ → GND')+txt(38,168,'ADD 100 nF → GND')+
box(440,65,640,140,'ARM resistor / pull-up junction','Rename the current ARM_RETURN label here to ARM_RAW')+txt(458,168,'This joins U33 pin 5; ADD 1 µF → GND')+
txt(20,255,'STOP: the new 10 kΩ and 100 nF both connect from STOP_SENSE to GND, after the 1 kΩ resistor.')+
txt(20,299,'ARM: keep ARM_RETURN at header pin 2, before its 1 kΩ. Use ARM_RAW after the resistor.')+
txt(20,343,'The existing ARM 10 kΩ pull-up stays between ARM_RAW and LOGIC_3V3.')+
txt(20,379,'No additional headers or button-series resistors are needed.')),
'four-stop-output-pulldowns':svg('Move a duplicate BR pulldown to BL and add only the missing output-enable pullup',1100,400,
txt(20,29,'Four output pulldowns are placed · both right-hand ones currently land on BR','bold')+
box(20,65,360,60,'A50S_BR_ESTOP_N')+line(380,95,1015,95)+box(515,65,220,60,'Keep one 10 kΩ')+txt(955,77,'GND')+
box(20,175,360,60,'A50S_BL_ESTOP_N')+line(380,205,1015,205)+box(515,175,220,60,'MOVE other 10 kΩ')+txt(955,187,'GND')+
box(20,285,360,60,'BRAKE_DISABLE')+line(380,315,1015,315)+box(515,285,220,60,'ADD 10 kΩ')+txt(900,293,'LOGIC_3V3')+
txt(20,385,'Move only the resistor’s top wire from BR to BL; its GND end stays. FL / FR pulldowns are already correct.'))
});
