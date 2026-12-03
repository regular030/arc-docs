module.exports=({txt,line,box,svg})=>({
'common-current-feed':svg('Route all motherboard and Jetson converter input power through R68',1100,300,
box(20,55,270,160,'Input protection · PDF 02','LV_RUN_RAW output')+line(290,135,415,135)+box(415,100,185,70,'R68 · 10 mΩ')+line(600,135,765,135)+box(765,55,315,160,'Converters · PDF 03','BOARD_PWR_RAW input')+
txt(20,260,'Add BOARD_PWR_RAW at R68’s load pad on PDF page 05; use that net for all converter raw-input feeds.')+txt(20,288,'All Jetson / board / sensor load current crosses R68. External motor / servo power stays outside this path.')),
'hc14-rewire':svg('Correct the HC14 logic connections and remove output-to-rail wiring',1100,435,
txt(20,28,'HC14 · remove rail ties on outputs 2, 4, 10 and 12 before powering','bold')+box(385,70,300,285,'U401 · SN74HC14','14 VCC → LOGIC_3V3')+txt(405,330,'7 GND → GND')+
[['STOP_SENSE','1 A',130],['STOP_PRESSED','3 A',185],['ARM_RAW','5 A',240],['HEALTH_OK','11 A',295]].map(([n,p,y])=>txt(20,y-13,n)+line(20,y,385,y)+txt(403,y+4,p)).join('')+
[['2 Y','STOP_PRESSED',130],['4 Y','STOP_LOOP_OK',185],['6 Y','ARM_CLOCK',240],['10 Y','BRAKE_DISABLE',295]].map(([p,n,y])=>txt(600,y+4,p)+line(685,y,1065,y)+txt(735,y-13,n,'bold')).join('')+
txt(20,393,'Unused inputs 9 and 13 → GND. Unused outputs 8 and 12 → NC.')+txt(20,421,'Outputs 2 / 4 / 10 are signal nets, not power pins. Output 12 must not be grounded.')),
'hc74-rewire':svg('Replace the remaining old HC74 sequencer labels with the manual arm latch connections',1100,395,
box(360,45,390,260,'U403 · HC74 manual ARM latch')+
[['HEALTH_OK','1 CLR_N',112],['LOGIC_3V3','2 D + 4 PRE_N',170],['ARM_CLOCK','3 CLK',228]].map(([n,p,y])=>txt(20,y-13,n)+line(20,y,360,y)+txt(378,y+4,p)).join('')+
line(750,142,1055,142)+txt(785,124,'5 Q → ARM_Q','bold')+txt(785,205,'6 Qbar → NC')+txt(378,279,'14 VCC → 3V3 · 7 GND → GND')+
txt(20,343,'Unused half: 13 CLR_N, 12 D and 11 CLK → GND; 10 PRE_N → LOGIC_3V3; outputs 8 / 9 → NC.')+txt(20,377,'Remove the old STEER_CUT_DONE / ARM_CLEAR_N / MAIN / READY labels from this package.')),
'watchdog-series-side':svg('Move the watchdog sense name and pulldown to the IC side of its series resistor',1100,345,
txt(20,28,'Correct the net name and pull-down side; add the watchdog’s local bypass','bold')+
txt(20,88,'PG9 / 124 · MCU_SAFETY_WDI')+line(20,117,845,117)+box(360,88,105,58,'1 kΩ')+txt(555,93,'MCU_SAFETY_WDI_SENSE','bold')+box(845,75,230,100,'U404 · STWD100','4 WDI on this sense net')+
line(700,117,700,186)+box(650,186,110,59,'10 kΩ')+line(700,245,700,260)+txt(675,279,'GND')+
txt(20,315,'Add 100 nF directly from U404 pin 5 (LOGIC_3V3) to pin 2 (GND). Keep the already wired pins 2 / 3 grounded.')),
'four-stop-output-pulldowns':svg('Add only the missing output default resistors to the already wired buffer paths',1100,500,
txt(20,28,'Add four connector-side 10 kΩ pulldowns; the four 100 Ω resistors are already placed','bold')+
[['3','FL'],['6','FR'],['8','BL'],['11','BR']].map(([p,c],i)=>{let y=85+i*88;return txt(20,y-16,'U407 Y'+p)+line(20,y,1040,y)+box(200,y-26,155,54,'100 Ω placed')+txt(700,y-15,'A50S_'+c+'_ESTOP_N','bold')+line(560,y,560,y+40)+txt(578,y+34,'ADD 10 kΩ → GND')}).join('')+
txt(20,455,'Also add 10 kΩ: BRAKE_DISABLE → LOGIC_3V3 (shared /OE pins 1, 4, 10, 13).')+
txt(20,485,'Keep the matching BR / BL names on PDF pages 04 and 08. BR is rear right; BL is rear left.')),
'stop-mcu-interfaces':svg('Add the remaining STM32 ready and stop-status paths',1100,360,
txt(20,28,'Add the missing ready/status networks; the watchdog series correction is listed separately','bold')+
txt(20,86,'PG14 / 129 · MCU_RUN_OK_RAW')+line(20,115,1040,115)+box(370,87,105,56,'1 kΩ')+txt(585,93,'MCU_RUN_OK → U402.10','bold')+
line(650,115,650,190)+box(601,163,105,55,'10 kΩ')+txt(625,245,'GND')+
txt(20,283,'STOP_LOOP_OK / U401.4')+line(20,312,1040,312)+box(370,285,105,55,'1 kΩ')+txt(600,293,'ESTOP_STATUS → PF2 / 12','bold')),
'monitor-load-label':svg('Add the missing label at the load side of the current shunt',1100,290,
txt(20,28,'Add BOARD_PWR_RAW to the load pad of the existing 10 mΩ shunt','bold')+
line(20,100,1035,100)+txt(20,79,'LV_RUN_RAW')+box(350,69,160,64,'R68 · 10 mΩ')+txt(635,80,'ADD BOARD_PWR_RAW','bold')+
line(675,100,675,160)+box(625,160,410,68,'Same named load net','INA226 VBUS8 + PDF page 03 converter feeds')+
txt(20,272,'The bottom/load pad in your drawing currently feeds only the lower 10 Ω sense resistor. Add this flag there.')),
'mcu-analog':svg('Connect VDDA and VREF plus with their shared 1uF and 100nF local pair',1100,325,
line(20,95,700,95)+txt(20,75,'LOGIC_3V3')+box(700,45,365,165,'U1 · remaining analog pins','VDDA 33 + VREF+ 32')+txt(718,155,'VSSA 31 → GND')+
line(230,95,230,165)+box(175,165,130,65,'1 µF','C15849')+line(230,230,230,265)+
line(495,95,495,165)+box(440,165,130,65,'100 nF','C14663')+line(495,230,495,265)+
line(160,265,1035,265)+line(880,210,880,265)+txt(670,290,'GND')+
txt(20,318,'One shared parallel capacitor pair, close to the joined VDDA / VREF+ pins (ST figure 39).')),
'status-pulldowns':svg('Add only the three missing GPIO pulldowns for the status LEDs',1100,330,
[['PG4 / 89','LED_ESTOP'],['PG5 / 90','LED_WATCHDOG'],['PG7 / 92','LED_PWR_FAULT']].map(([g,n],i)=>{let y=65+i*85;return txt(20,y-15,g+' · '+n)+line(20,y,1040,y)+box(595,y-27,410,57,'Existing 1 kΩ → LED → GND')+line(365,y,365,y+35)+txt(180,y+50,'ADD 100 kΩ from GPIO side to GND')}).join('')+
txt(20,315,'The six LED series paths and rail indicators are already wired. Add only these pulldowns and MCU net labels.')),
'phy-feed':svg('Add two bulk capacitors beside the already wired Ethernet bead to the Ethernet analog feed',1100,335,
txt(20,28,'Existing bead · add only the two bulk capacitors','bold')+line(25,110,1070,110)+txt(25,83,'LOGIC_3V3')+box(365,76,310,70,'Existing bead · C85840','BLM21PG221SN1D · 0805')+txt(790,83,'ETH_3V3A','bold')+
line(220,110,220,175)+box(160,175,130,65,'10 µF / 25 V','C15850')+line(220,240,220,258)+txt(193,275,'GND')+
line(845,110,845,175)+box(785,175,130,65,'10 µF / 25 V','C15850')+line(845,240,845,258)+txt(818,275,'GND')+
txt(20,318,'No polarity on the bead. Both capacitor returns use the same board GND. Leave PHY VDDIO pin 9 on LOGIC_3V3.')),
'jetson-terminal':svg('Add the Jetson screw terminal on PDF page 03 after the 12V converter',1100,275,
box(20,55,355,150,'PDF page 03 · 12 V converter','Regulated +12V output')+txt(38,174,'Board GND')+
line(375,111,710,111)+txt(420,92,'+12V')+line(375,174,710,174)+txt(420,157,'GND')+
box(710,55,365,150,'J_JETSON_PWR · C8465','Pin 2 → +12V · positive')+txt(728,174,'Pin 1 → GND · negative')+
txt(20,253,'Use the existing regulated +12V net, not LV_RUN_RAW or raw battery. The dedicated Jetson page is already deleted; add this output on converter PDF page 03.'))
});
