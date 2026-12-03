module.exports=({txt,line,box,svg})=>({
'one-stop-remove':svg('Remove both two-pin headers and replace them with one three-pin connector for the same E-stop',1100,340,
txt(20,29,'Remove the two connector symbols · reuse the existing resistors','bold')+
box(20,65,370,75,'Upper CN? · STOP 2-pin','Replace with J_ESTOP 3-pin')+
box(20,180,370,75,'Lower CN? · ARM 2-pin','Delete this header and its GND lead')+
line(390,102,650,102,'removed')+line(390,217,650,217,'removed')+
box(650,65,430,190,'J_ESTOP · C144394','Pin 1 STOP_SEND → button COM')+txt(668,170,'Pin 2 STOP_RETURN → button NC')+txt(668,210,'Pin 3 ESTOP_NO_RETURN → button NO')+
txt(20,299,'Reuse all three 1 kΩ resistors. Move the former ARM 10 kΩ resistor’s supply end from 3V3 to GND.')+
txt(20,331,'Delete ARM_RETURN / ARM_RAW labels; use ESTOP_NO_RETURN before the series resistor and ESTOP_NO_SENSE after it.')),
'one-stop-connect':svg('Three wires from one physical E-stop through the new connector to power and the two Schmitt inputs',1100,480,
txt(20,29,'One physical latching E-stop · three wires · use the switch’s COM / NC / NO markings','bold')+
box(20,65,260,335,'Same physical button')+box(440,65,180,335,'J_ESTOP','C144394 · 2.50 mm')+
[['C / COM','1','STOP_SEND',150],['NC','2','STOP_RETURN',250],['NO','3','ESTOP_NO_RETURN',350]].map(([a,p,n,y])=>txt(38,y-10,a,'bold')+line(280,y,440,y)+txt(292,y-13,n)+txt(458,y-10,'Pin '+p,'bold')+line(620,y,1070,y)+box(705,y-29,105,60,'1 kΩ')).join('')+
txt(850,130,'LOGIC_3V3','bold')+
txt(850,230,'STOP_SENSE','bold')+txt(850,280,'U33 pin 1')+
txt(850,330,'ESTOP_NO_SENSE','bold')+txt(850,380,'U33 pin 5')+
txt(20,435,'The third 1 kΩ is the existing former ARM resistor. No extra logic IC is added.')+
txt(20,469,'There is no GND wire to the button contacts. Local resistor / capacitor returns below go to board GND.'))+
svg('Local filter networks for NC stop sense and NO release sense',1100,320,
txt(20,29,'Add / reuse the two local filter networks','bold')+
box(20,65,470,165,'STOP_SENSE → U33 pin 1','10 kΩ to GND · C25804')+txt(38,170,'100 nF to GND · C14663')+
box(600,65,480,165,'ESTOP_NO_SENSE → U33 pin 5','Reused 10 kΩ to GND · former ARM pull-up')+txt(618,170,'1 µF to GND · C15849')+
txt(20,272,'Both components in each box connect in parallel from that named sense node to GND.')+
txt(20,307,'10 kΩ × 1 µF is a 10 ms nominal discharge time constant; verify real contact transfer and latch timing on the bench.')),
'one-stop-latch':svg('Retain the Schmitt inverter and latch; replace only the former button input source',1100,320,
box(20,55,390,190,'U33 · HC14','Pin 5 ← ESTOP_NO_SENSE')+txt(38,174,'Pin 6 → ARM_CLOCK')+
line(410,174,690,174)+txt(450,153,'ARM_CLOCK','bold')+
box(690,55,390,190,'U32 · HC74','Pin 3 CLK ← ARM_CLOCK')+txt(708,163,'Pin 1 CLR_N ← HEALTH_OK')+txt(708,202,'Pin 2 D + pin 4 PRE_N → 3V3')+
txt(20,286,'Keep U32 pin 5 ARM_Q and the existing U34 / U37 run and output-enable paths.')+
txt(20,314,'Do not tie ARM_Q high. Health recovery alone must not generate an ARM clock edge.'))
});
