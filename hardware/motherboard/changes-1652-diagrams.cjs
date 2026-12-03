module.exports=({txt,line,box,svg})=>({
'sense-filters-current':svg('Add the missing bias and filter parts to the two already connected input nets',1100,310,
txt(20,29,'The 3-pin button and both input connections are now present · keep your net names','bold')+
box(20,65,470,155,'STOP_SENSE · U33 pin 1','ADD 10 kΩ → GND · C25804')+txt(38,171,'ADD 100 nF → GND · C14663')+
box(600,65,480,155,'ESTOP_NO_SENSE · U33 pin 5','ADD 10 kΩ → GND · C25804')+txt(618,171,'ADD 1 µF → GND · C15849')+
txt(20,263,'Each resistor and capacitor connects in parallel from its named sense node to GND.')+
txt(20,300,'No extra names are required on the three connector wires; your current input labels already match U33.')),
'watchdog-current':svg('Move R59 to the IC side of R4 while retaining the existing MCU-side net name',1100,340,
txt(20,29,'Keep the existing MCU_SAFETY_WDI_SENSE name on the MCU side','bold')+
txt(20,83,'U1 PG9 / 124')+line(20,112,845,112)+txt(170,90,'MCU_SAFETY_WDI_SENSE')+box(470,83,110,60,'R4 · 1 kΩ')+box(845,65,235,110,'U31 · STWD100','Pin 4 WDI')+
line(720,112,720,185)+box(640,185,175,60,'R59 · 10 kΩ')+line(720,245,720,270)+txt(695,294,'GND')+
txt(20,291,'Move R59’s top wire to U31 pin 4’s side of R4.')+
txt(20,330,'ADD 100 nF C14663 directly from U31 pin 5 (3V3) to pin 2 (GND). No signal rename needed.')),
'oe-pullup-current':svg('Correct the existing center R86 by moving its ground end to 3V3',1100,320,
txt(20,29,'Use the centre R86 below U37, connected to pin 10 · its current GND end is wrong','bold')+
box(20,80,350,80,'U37 pin 10','BRAKE_DISABLE')+line(370,120,1050,120)+box(500,89,240,65,'Existing 10 kΩ')+txt(850,98,'LOGIC_3V3','bold')+
txt(20,224,'Disconnect that resistor’s GND end and connect it to LOGIC_3V3.')+
txt(20,265,'The four FL / FR / BR / BL output pulldowns are now correct and stay connected to GND.')+
txt(20,306,'There are two components labelled R86: the right-hand BL pulldown is not the one to change.')),
'mcu-current':svg('Finish the three remaining MCU connections using the existing source net names',1100,420,
box(20,55,340,65,'U1 PG9 / 124')+line(360,87,1060,87)+txt(430,67,'Existing MCU_SAFETY_WDI_SENSE','bold')+txt(430,112,'Then R4 → U31 pin 4; R59 goes on the U31 side')+
box(20,175,340,65,'U1 PG14 / 129')+line(360,207,1060,207)+box(480,175,135,65,'ADD 1 kΩ')+txt(720,187,'MCU_RUN_OK → U34.10','bold')+txt(720,239,'ADD 10 kΩ from MCU_RUN_OK to GND')+
box(20,295,340,65,'U33 pin 4 · STOP_LOOP_OK')+line(360,327,1060,327)+box(480,295,135,65,'ADD 1 kΩ')+txt(760,307,'U1 PF2 / 12','bold')+
txt(20,405,'Connect the MCU pins with wires and the existing net names. No MCU_RUN_OK_RAW or ESTOP_STATUS label is required.')),
'current-shunt-series':svg('Route the actual board power through the shunt, independently of chosen net names',1100,340,
box(20,65,280,100,'Q3 output','Protected board source')+line(300,115,450,115)+box(450,80,190,70,'R68 · 10 mΩ')+line(640,115,1080,115)+txt(740,92,'Converter input feeds','bold')+
line(800,115,800,185)+box(680,185,390,70,'U38 VBUS pin 8','Same node as R68’s load pad')+
txt(20,291,'The two R68 ends must be different electrical nets. A repeated LV_RUN_RAW flag can bypass the shunt.')+
txt(20,326,'Keep your chosen names, but disconnect the old raw bypass feed and route all converter input current through R68.'))
});
