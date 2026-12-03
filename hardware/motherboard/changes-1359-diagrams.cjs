module.exports=({txt,line,box,svg})=>({
'stop-header-finish':svg('Finish the two pins of the existing STOP header without adding a duplicate connector',1100,340,
txt(20,29,'Existing STOP header · use one external normally closed button between its two pins','bold')+
box(20,65,340,65,'Pin 1 · STOP_SEND')+line(360,97,815,97)+box(450,65,220,65,'Existing 1 kΩ')+box(815,65,265,65,'LOGIC_3V3')+
box(20,175,340,65,'Pin 2 · STOP_RETURN')+line(360,207,815,207)+box(450,175,220,65,'Existing 1 kΩ')+box(815,175,265,65,'STOP_SENSE','To U33 pin 1')+
txt(20,282,'ADD 10 kΩ and 100 nF from STOP_SENSE to GND, on the U33 side of its 1 kΩ resistor.')+
txt(20,326,'Move STOP_SEND / STOP_RETURN labels to the connector sides. They must not replace the supply or sense labels.'))+
svg('Finish the existing ARM header and connect its filtered node to U33 pin 5',1100,340,
txt(20,29,'Existing ARM header · use one external normally open momentary button between its two pins','bold')+
box(20,65,340,65,'Pin 1')+line(360,97,815,97)+box(815,65,265,65,'GND')+
box(20,175,340,65,'Pin 2 · ARM_RETURN')+line(360,207,815,207)+box(450,175,220,65,'Existing 1 kΩ')+box(815,175,265,65,'ARM_RAW','To U33 pin 5')+
txt(20,282,'The existing 10 kΩ pull-up belongs on ARM_RAW → LOGIC_3V3. ADD 1 µF from ARM_RAW to GND.')+
txt(20,326,'Rename the resistor / pull-up junction ARM_RAW. Keep ARM_RETURN on the connector side of the 1 kΩ.'))
});
