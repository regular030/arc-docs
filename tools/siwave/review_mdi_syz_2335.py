"""Review actual23:35 native eight-balanced-port copper S parameters, not a full analog link.

IronPython2 compatible; native_main(app,config) exports only a completed current
derivative to a NEW review directory. No solve, CAD mutation or port normalization
is treated as a100ohm impedance/link pass. Config requires externally observed
native source/readiness/preparation identities. Original raw assets remain remote
unless a separate transfer is actually retrieved and hash-verified.
"""
import cmath
import hashlib
import json
import math
import os
import re

RAW_SHA256='90703f0861414438069a86f55e4001fb39133045c52bc1e280afee838948077d'
CAD_SHA256='04010be6681afb733beba003975fae3b3c3ddd8acba1d09c7656d10e2bd41d3b'
COMPAT_SHA256='76198ba3c4dea31a681e3578b3cd39bad95ca03bcb5fef913aa86b2dfbdd3814'
SIMULATION='ethn2335'
CASES=[('ethernet_phy_tx','ETH_TX',[('U9','21','20'),('U10','1','3')]),('ethernet_phy_rx','ETH_RX',[('U9','23','22'),('U10','6','8')]),('ethernet_cable_tx','KETH_TX',[('U10','16','14'),('RJ1','1','2')]),('ethernet_cable_rx','KETH_RX',[('U10','11','9'),('RJ1','3','6')])]

def require(ok,message):
    if not ok:raise RuntimeError(message)

def canonical(path):return str(path).replace(chr(92),'/').rstrip('/').lower()

def digest(path):
    with open(path,'rb') as stream:return hashlib.sha256(stream.read()).hexdigest()

def finite(value):return not math.isnan(value) and not math.isinf(value)

def require_export_success(code):
    # Official2026R1 API returns a System.Int16 wrapper,0=success.
    # https://ansyshelp.ansys.com/public/Views/Secured/Electronics/v261/en/Subsystems/SIwave/Content/ScrExportNamedSimToTouchstone.htm
    require(type(code).__name__ in ['int','long','Int16','Int32','Int64','UInt16','UInt32','UInt64'] and int(code)==0,'Native S8P export failed: type='+type(code).__name__+' value='+str(code))

def expected_ports():
    ports=[]
    for case,prefix,ends in CASES:
        for end,triplet in enumerate(ends):
            ref,p,n=triplet
            ports.append(dict(name='ARC_P%02d_%s_%d'%(len(ports)+1,case,end+1),case=case,positive=dict(component=ref,pin=p,net=prefix+'_P'),negative=dict(component=ref,pin=n,net=prefix+'_N')))
    return ports

def check_ports(actual):
    expected=expected_ports();require(len(actual)==8,'Exactly eight balanced ports required')
    for wanted,port in zip(expected,actual):
        require(port['name']==wanted['name'] and port['case']==wanted['case'],'Wrong native port order/case')
        for polarity in ['positive','negative']:
            for key in ['component','pin','net']:require(str(port[polarity][key])==wanted[polarity][key],'Wrong physical balanced-port '+polarity+' '+key)
        require(port['terminal_net_readback']==dict(positive=wanted['positive']['net'],negative=wanted['negative']['net']),'Port terminal readback differs')
    return expected

def read_s8p(text,port_names):
    require(port_names==[x['name'] for x in expected_ports()],'Actual export order is not current fixed order')
    options=[];values=[];comments={}
    for line in text.splitlines():
        raw=line.strip()
        m=re.match(r'^!\s*Port\[(\d+)\]\s*=\s*(\S+)\s*$',raw,re.I)
        if m:
            index=int(m.group(1));require(index not in comments,'Duplicate port comment');comments[index]=m.group(2)
        data=raw.split('!',1)[0].strip()
        if not data:continue
        if data.startswith('#'):
            options.append(data[1:].upper().split());continue
        require(not data.startswith('['),'Only reviewed Touchstone1 MA schema supported')
        for token in data.split():
            number=float(token.replace('D','E').replace('d','e'));require(finite(number),'Nonfinite S parameter');values.append(number)
    require(len(options)==1 and options[0]==['HZ','S','MA','R','100'],'Expected native HZ S MA R100 export')
    if comments:require(comments==dict((i+1,n) for i,n in enumerate(port_names)),'Named Touchstone order differs')
    stride=129;require(len(values)==200*stride,'Expected200 actual8port frequency records')
    matrices=[];frequencies=[]
    for index in range(200):
        row=values[index*stride:(index+1)*stride];frequency=row[0]
        require(abs(frequency-(index+1)*1e6)<1e-3,'Unexpected frequency grid')
        matrix=[]
        # Touchstone1 matrices for >=5ports are ROW-major (unlike the2port exception).
        for destination in range(8):
            line=[]
            for source in range(8):
                pos=1+2*(8*destination+source);mag,angle=row[pos],row[pos+1]
                require(mag>=0,'Negative MA magnitude');line.append(cmath.rect(mag,math.radians(angle)))
            matrix.append(line)
        matrices.append(matrix);frequencies.append(frequency)
    return dict(frequencies_hz=frequencies,matrices=matrices,port_names=port_names,reference_ohm=100)

def cvalue(value):return dict(real=value.real,imaginary=value.imag,magnitude=abs(value),phase_degrees=math.degrees(cmath.phase(value)))

def db(value):return 20*math.log10(abs(value)) if abs(value)>0 else None

def unwrap(values):
    result=[]
    for value in values:
        phase=cmath.phase(value)
        if result:
            while phase-result[-1]>math.pi:phase-=2*math.pi
            while phase-result[-1]<-math.pi:phase+=2*math.pi
        result.append(phase)
    return result

def summarize(network):
    frequencies=network['frequencies_hz'];matrices=network['matrices'];channels=[]
    for case_index,case in enumerate(CASES):
        a,b=2*case_index,2*case_index+1;entry=dict(case=case[0],port1=a+1,port2=b+1,selected_frequencies=[])
        traces={}
        for label,dest,src in [('S11',a,a),('S22',b,b),('S21',b,a),('S12',a,b)]:
            values=[m[dest][src] for m in matrices];highest=max(range(200),key=lambda i:abs(values[i]));lowest=min(range(200),key=lambda i:abs(values[i]));traces[label]=values
            entry[label]=dict(max_magnitude=dict(frequency_hz=frequencies[highest],complex=cvalue(values[highest]),dB=db(values[highest])),min_magnitude=dict(frequency_hz=frequencies[lowest],complex=cvalue(values[lowest]),dB=db(values[lowest])))
            if label in ['S11','S22']:
                entry[label]['minimum_return_loss_dB']=-db(values[highest]) if abs(values[highest])>0 else None
            if label in ['S21','S12']:
                entry[label]['maximum_insertion_loss_dB']=-db(values[lowest]) if abs(values[lowest])>0 else None
            if label=='S21':
                if all(abs(value)>1e-12 for value in values):
                    phase=unwrap(values);delay=[-(phase[i+1]-phase[i])/(2*math.pi*(frequencies[i+1]-frequencies[i])) for i in range(199)]
                    entry['S21_phase_slope_delay_seconds']=dict(minimum=min(delay),maximum=max(delay),scope='Finite-difference group delay of this passive segment; not MAC/PHY setup/hold')
                else:entry['S21_phase_slope_delay_seconds']=dict(status='NOT_INTERPRETABLE_NEAR_ZERO_THROUGH_RESPONSE')
        for frequency in [25e6,50e6,100e6,125e6,200e6]:
            i=frequencies.index(frequency);entry['selected_frequencies'].append(dict(frequency_hz=frequency,parameters=dict((key,cvalue(value[i])) for key,value in traces.items())))
        channels.append(entry)
    cross=[]
    for dest in range(8):
        for src in range(8):
            if dest//2==src//2:continue
            i=max(range(200),key=lambda k:abs(matrices[k][dest][src]));cross.append(dict(destination_port=dest+1,source_port=src+1,maximum_magnitude=abs(matrices[i][dest][src]),frequency_hz=frequencies[i],dB=db(matrices[i][dest][src])))
    return dict(channels=channels,maximum_cross_channel=max(cross,key=lambda x:x['maximum_magnitude']),scope='Four passive routed copper segments with all other balanced ports matched; no transformer/ESD/PHY/cable full link',impedance_or_link_pass=False,TDR_run=False,full_channel_timing_pass=False)

def curve_csv(network):
    lines=['case,frequency_hz,parameter,real,imaginary,magnitude,phase_degrees,dB']
    for case_index,case in enumerate(CASES):
        a,b=2*case_index,2*case_index+1
        for frequency,matrix in zip(network['frequencies_hz'],network['matrices']):
            for label,dest,src in [('S11',a,a),('S22',b,b),('S21',b,a),('S12',a,b)]:
                v=matrix[dest][src];level=db(v)
                lines.append(','.join([case[0],repr(frequency),label,repr(v.real),repr(v.imag),repr(abs(v)),repr(math.degrees(cmath.phase(v))),repr(level) if level is not None else '']))
    return '\r\n'.join(lines)+'\r\n'

def validate_inputs(config,record,imported):
    source=canonical(config['source_file']);derivative=canonical(config['derivative_file'])
    require(re.search(r'/runs/n8[0-9a-f]{12}/p\.siw$',source),'Actual new n8 source required')
    require(re.search(r'/runs/eth[0-9a-f]{12}/p\.siw$',derivative),'Actual new eth derivative required')
    require(source.rsplit('/',2)[0]==derivative.rsplit('/',2)[0],'Source/derivative not siblings')
    require(config['native_solve_completion_observed'] is True,'Fresh native solve completion must be observed')
    require(imported['status']=='PRISTINE_2335_IMPORT_VERIFIED_NO_SOLVE' and imported['input_odb_sha256']==RAW_SHA256 and imported['cad_sha256']==CAD_SHA256 and imported['actual_import_archive_sha256']==COMPAT_SHA256,'Wrong fresh source import provenance')
    require(canonical(imported['project'])==source and imported['source_sha256']==config['source_sha256'],'Wrong actual native source identity')
    require(record['status']=='PREPARED_GUI_REVIEW_REQUIRED_NOT_SOLVED' and record['simulation_name']==SIMULATION,'Wrong prepared job')
    require(record['source_sha256']==config['source_sha256'] and record['input_raw_sha256']==RAW_SHA256 and record['import_compat_sha256']==COMPAT_SHA256 and record['fresh_import_record_sha256']==config['readiness_sha256'],'Prepared source binding differs')
    require(canonical(record['derivative_project'])==derivative and record['full_original_RLC_count']==199,'Wrong isolated current derivative')
    disabled=record['disabled_passives'];require(len(disabled)==199,'Not all199 placeholders disabled in derivative')
    identities=[];references=[]
    for item in disabled:
        require(isinstance(item,dict) and set(item)==set(['display_entry','native_reference','element_type','return_codes']),'Wrong structured native deactivation record')
        name=str(item['native_reference']);display=str(item['display_entry']);kind=item['element_type'];codes=item['return_codes']
        require(kind in ['cap','ind','res'] and set(codes)==set(['cap','ind','res']),'Wrong native deactivation type')
        require(codes[kind]==0 and all(codes[k]==3 for k in codes if k!=kind),'Native deactivation did not succeed unambiguously')
        fields=display.rsplit(None,1);require(len(fields)==2 and fields[1]==name,'Native passive identity/reference mismatch')
        identities.append(display);references.append(name)
    expected=imported['source_snapshot']['active_circuit_elements']['RLC']
    require(len(expected)==199 and len(set(expected))==199 and sorted(identities)==sorted(expected) and len(set(references))==199,'Disabled identities differ from original199-model source inventory')
    require(record['reference_impedance_ohm']==100 and record['normalization_is_measured_trace_impedance'] is False,'Port reference is not measured impedance')
    require(len(record['selected_copper_nets'])==213 and 'DUMMY' not in record['selected_copper_nets'],'Wrong physical copper context')
    require(record['sweep_hz']==dict(start=1e6,stop=200e6,step=1e6,points=200),'Unexpected actual prepared sweep')
    require(len(record['source_snapshot']['disjoint_flags'])==8 and not any(record['source_snapshot']['disjoint_flags'].values()),'All8 source topology guards required')
    return check_ports(record['ports'])

def native_main(app,config):
    from System import Guid
    from System.IO import Directory,File
    source=config['source_file'];derivative=config['derivative_file'];folder=derivative.rsplit('/',1)[0]
    prep_file=folder+'/fresh-mdi-preparation.json';ready_file=source.rsplit('/',1)[0]+'/dec8-import-readiness.json'
    for path,key in [(source,'source_sha256'),(prep_file,'preparation_sha256'),(ready_file,'readiness_sha256')]:require(digest(path)==config[key],'Actual source/custody bytes differ: '+key)
    prep=json.loads(str(File.ReadAllText(prep_file)));imported=json.loads(str(File.ReadAllText(ready_file)));ports=validate_inputs(config,prep,imported)
    doc=app.GetActiveProject();require(doc is not None and str(doc.GetName()) in ['p','p.siw'] and canonical(doc.GetFileDir())==canonical(folder),'Active native project is not current derivative')
    names=[str(x) for x in doc.GetNetworkDataSolutionDefinition(SIMULATION)];expected=[x['name'] for x in ports];require(len(names)==8 and set(names)==set(expected),'Completed native network port inventory differs')
    recovered=config.get('recover_existing_export',False)
    require(type(recovered).__name__=='bool','Explicit boolean recovery mode required')
    export_observation=None
    if recovered:
        candidates=[str(x).replace(chr(92),'/') for x in Directory.GetDirectories(folder,'review2335_*') if File.Exists(str(x)+'/current_copper.s8p') and not File.Exists(str(x)+'/current-syz-review.json')]
        require(len(candidates)==1,'Recovery needs exactly one current unaccepted S8P; do not guess a file')
        out=candidates[0];require(canonical(out).startswith(canonical(folder)+'/review2335_'),'Recovery path outside current derivative')
    else:
        out=folder+'/review2335_'+str(Guid.NewGuid()).replace('-','')[:12];require(not Directory.Exists(out),'Refuse existing review output');Directory.CreateDirectory(out)
        code=doc.ScrExportNamedSimToTouchstone('syz',SIMULATION,(out+'/current_copper').replace('/',chr(92)));require_export_success(code);export_observation=dict(native_type=type(code).__name__,integer_code=int(code))
    path=out+'/current_copper.s8p';require(File.Exists(path),'Fresh native S8P missing');network=read_s8p(str(File.ReadAllText(path)),expected);result=summarize(network)
    result.update(status='ACTUAL_CURRENT2335_S8P_EXPORTED_AND_STRUCTURALLY_VERIFIED',source_raw_sha256=RAW_SHA256,saved_CAD_sha256=CAD_SHA256,compatible_sha256=COMPAT_SHA256,source_file=source,source_sha256=config['source_sha256'],readiness_sha256=config['readiness_sha256'],derivative_file=derivative,preparation_sha256=config['preparation_sha256'],native_simulation=SIMULATION,native_port_definition=names,explicit_export_order=expected,frequency_points=200,frequency_start_hz=1e6,frequency_stop_hz=200e6,reference_impedance_ohm=100,touchstone_file=path,touchstone_bytes=int(File.ReadAllBytes(path).Length),touchstone_sha256=digest(path),original_native_raw_files_retrieved_locally=False)
    result.update(recovered_existing_current_native_export=recovered,export_return_observation=export_observation,previous_export_return_not_reconstructed=True if recovered else False)
    for candidate,key in [(source,'source_sha256'),(prep_file,'preparation_sha256'),(ready_file,'readiness_sha256')]:require(digest(candidate)==config[key],'Actual input changed during review')
    curve_file=out+'/current-copper-curves.csv';File.WriteAllText(curve_file,curve_csv(network));result['curve_csv_file']=curve_file;result['curve_csv_sha256']=digest(curve_file)
    result['inputs_preserved']=True;File.WriteAllText(out+'/current-syz-review.json',json.dumps(result,indent=2,sort_keys=True));return result
