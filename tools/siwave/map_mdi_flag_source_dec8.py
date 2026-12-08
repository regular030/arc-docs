"""Read-only map of two operator-reported Dec8 local-Z sections to raw copper.

No native export is fabricated. Native Z values/section coordinates are explicitly
root-observed inputs. Copper identity, widths, pad locations and sampled ground
surface coverage are independently read from hash-pinned source ODB++.
"""
from collections import Counter
import hashlib
import json
import math
from pathlib import Path
import tarfile

import audit_ethernet_route_geometry as route
import compare_latest_ethernet_geometry as geometry

ROOT = Path(__file__).resolve().parents[2]
SIM = ROOT / "hardware/motherboard/simulation"
RAW = SIM / "input/odb++_pcb_2026-12-08.tgz"
CAD = ROOT / "hardware/motherboard/easyeda/ARC Motherboard.eprj2"
RAW_SHA = "7acf31608e751cdf3d922a3beb9214bbb7ae3ddc49efc22ffd8304dbe6d0b95d"
CAD_SHA = "078496bae71a983015f252ce203d78ac7e586e66020c46fb93c35c5aa8c5058d"
OUT = SIM / "independent-mdi-flag-source-map-2026-12-08.json"
PLOT = SIM / "plots/independent-mdi-flag-source-map-2026-12-08"
FLAGS = [
    {"name":"low", "net":"ETH_TX_P", "layer":"top_layer", "z_ohm_root_observed":50.2667,
     "start_mm":[12.2970925,-172.27296], "end_mm":[12.64188734,-172.27296], "source_pad":"D4.4"},
    {"name":"high", "net":"ETH_TX_P", "layer":"top_layer", "z_ohm_root_observed":235.192,
     "start_mm":[22.86,-179.086687815758], "end_mm":[22.86,-178.959687815715], "source_pad":"U10.1"},
]
UNIFORM = [
    ("ETH_TX", "inner_layer2", 66.3829,
     [19.17883388,-176.52819406],[21.20719406,-176.52819406],
     [19.17883388,-176.93459406],[21.20719406,-176.93459406]),
    ("ETH_RX", "inner_layer2", 74.3707,
     [11.62134455,-172.99700859],[12.3940721495,-173.7697361895],
     [11.0236,-173.594753414],[11.7963275995,-174.3674803395]),
    ("KETH_RX", "top_layer", 117.327,
     [33.05235198,-185.52553446],[37.465,-185.52553446],
     [33.05235198,-185.11913446],[37.465,-185.11913446]),
    ("KETH_TX", "top_layer", 116.647,
     [33.03330991,-186.99169389],[35.38530611,-189.34369009],
     [33.32067789,-186.70432591],[35.67267409,-189.05632211]),
]


def require(value, message):
    if not value:
        raise ValueError(message)


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def xy(point):
    return tuple(map(float,point))


def pad_inside(point,pad):
    _,_,shape,cx,cy,width,height = pad
    x,y = abs(point[0]-float(cx)),abs(point[1]-float(cy))
    w,h = float(width),float(height)
    if shape == "RECT": return x<=w/2 and y<=h/2
    if shape == "OVAL":
        if h>=w: return math.hypot(x,max(0,y-(h-w)/2))<=w/2
        return math.hypot(max(0,x-(w-h)/2),y)<=h/2
    return x*x+y*y <= (w/2)**2


def ground_dist(point,surfaces):
    return min(route.point_segment(point,a,b) for contours in surfaces for c in contours for a,b in zip(c["points"],c["points"][1:]))


def segment_distance(a,b,c,d):
    u=(b[0]-a[0],b[1]-a[1]);v=(d[0]-c[0],d[1]-c[1]);w=(c[0]-a[0],c[1]-a[1])
    cross=lambda x,y:x[0]*y[1]-x[1]*y[0]
    den=cross(u,v)
    if abs(den)>1e-15 and 0<=cross(w,v)/den<=1 and 0<=cross(w,u)/den<=1:return 0
    return min(route.point_segment(a,c,d),route.point_segment(b,c,d),route.point_segment(c,a,b),route.point_segment(d,a,b))


def boundary_distance(a,b,surfaces):
    return min(segment_distance(a,b,c,d) for contours in surfaces for contour in contours for c,d in zip(contour["points"],contour["points"][1:]))


def plot(geo,gnd):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    from matplotlib.patches import Rectangle,FancyBboxPatch,Circle
    fig,axs=plt.subplots(1,2,figsize=(13,6),layout="constrained")
    windows=[(10.2,14.5,-174.1,-169.5),(19.7,23.7,-180.9,-177.4)]
    for ax,flag,window in zip(axs,FLAGS,windows):
        for contours in gnd["inner_layer1"]:
            for contour in contours:
                points=contour["points"]
                ax.plot([p[0] for p in points],[p[1] for p in points],color="#707070",ls="--",lw=.7,zorder=0)
        for net,g in geo.items():
            color={"ETH_TX_P":"#2265b3","ETH_TX_N":"#188b61"}.get(net,"#b5bdc6")
            for layer,a,b,width in g["lines"]:
                if layer=="top_layer":ax.plot([float(a[0]),float(b[0])],[float(a[1]),float(b[1])],color=color,lw=2,zorder=2)
            for pad in g["pads"]:
                label,layer,shape,cx,cy,w,h=pad
                if layer!="top_layer":continue
                cx,cy,w,h=map(float,(cx,cy,w,h))
                if shape=="RECT":p=Rectangle((cx-w/2,cy-h/2),w,h)
                elif shape=="OVAL":p=FancyBboxPatch((cx-w/2,cy-h/2),w,h,boxstyle="round,pad=0,rounding_size="+str(min(w,h)/2))
                else:p=Circle((cx,cy),w/2)
                p.set_facecolor(color);p.set_edgecolor(color);p.set_alpha(.24);ax.add_patch(p)
                if window[0]<cx<window[1] and window[2]<cy<window[3]:ax.annotate(label,(cx,cy),xytext=(3,4),textcoords="offset points",fontsize=8)
        a,b=flag["start_mm"],flag["end_mm"]
        ax.plot([a[0],b[0]],[a[1],b[1]],color="#d11e59",lw=5,zorder=5,label="Flagged native section")
        ax.set(xlim=window[:2],ylim=window[2:],xlabel="ODB X (mm)",ylabel="ODB Y (mm)",title=flag["name"].upper()+" local section: "+str(flag["z_ohm_root_observed"])+" ohm\n"+flag["source_pad"]+" pad / fanout")
        ax.set_aspect("equal");ax.grid(alpha=.2)
    fig.suptitle("Source copper mapping: blue TX+, green TX-, grey other MDI; dashed = L2 main-GND boundary\nMagenta sections are inside component pads. This is not a full-link impedance or timing result.",fontsize=11)
    PLOT.parent.mkdir(exist_ok=True)
    fig.savefig(PLOT.with_suffix(".png"),dpi=160)
    fig.savefig(PLOT.with_suffix(".svg"))
    plt.close(fig)


def main():
    require(sha(RAW)==RAW_SHA and sha(CAD)==CAD_SHA,"Pinned sources differ")
    geometry.NETS=route.MDI;geometry.EXPECTED_ODB=RAW_SHA
    geo=geometry.odb_geometry(RAW)
    with tarfile.open(RAW) as archive:gnd=route.source_surfaces(archive)
    nets=[]
    for name,g in geo.items():
        lengths=Counter()
        for line in g["lines"]:lengths[line[0]]+=route.length(line)
        coverage=[]
        for layer in lengths:
            points=route.samples([ln for ln in g["lines"] if ln[0]==layer])
            coverage.append({"signal_layer":layer,"sampled_points":len(points),"inner1_counts":dict(Counter(route.ground_status(p,gnd["inner_layer1"]) for p in points)),"inner3_counts":dict(Counter(route.ground_status(p,gnd["inner_layer3"]) for p in points)),"outside_both_main_gnd_surfaces":sum(all(route.ground_status(p,gnd[r])=="not_on_main_gnd_surface" for r in gnd) for p in points)})
        nets.append({"net":name,"trace_widths_mm":sorted({float(ln[3]) for ln in g["lines"]}),"trace_lengths_by_layer_mm":dict(lengths),"via_count":len(g["vias"]),"centerline_reference_samples":coverage})
    pairs=[]
    for pair in route.PAIR_NAMES:
        windows=[v for a in geo[pair+"_P"]["lines"] for b in geo[pair+"_N"]["lines"] if (v:=route.parallel_window(a,b)) is not None]
        nearby=[v for v in windows if 0<=v["edge_gap_mm"]<=1]
        pairs.append({"pair":pair,"parallel_candidate_windows":len(windows),"minimum_parallel_edge_gap_mm":min(v["edge_gap_mm"] for v in windows),"nearby_positive_gap_search_bound_mm":1,"nearby_window_gap_range_mm":[min(v["edge_gap_mm"] for v in nearby),max(v["edge_gap_mm"] for v in nearby)],"scope":"Geometric parallel projected-overlap windows only, not a continuous coupled-pair or impedance calculation."})
    uniform=[]
    for pair,layer,z,pa,pb,na,nb in UNIFORM:
        legs=[];source_lines=[]
        for suffix,a,b in (("_P",pa,pb),("_N",na,nb)):
            lines=[line for line in geo[pair+suffix]["lines"] if line[0]==layer]
            line=min(lines,key=lambda l:max(route.point_segment(p,xy(l[1]),xy(l[2])) for p in (a,b)))
            error=max(route.point_segment(p,xy(line[1]),xy(line[2])) for p in (a,b))
            require(error<=1e-6,"Uniform interval is not on the claimed source trace")
            source_lines.append(line)
            pts=[tuple(u+(v-u)*i/40 for u,v in zip(a,b)) for i in range(41)]
            leg={"net":pair+suffix,"native_start_mm":a,"native_end_mm":b,"native_interval_length_mm":math.dist(a,b),"source_trace_endpoints_mm":[xy(line[1]),xy(line[2])],"source_trace_width_mm":float(line[3]),"maximum_native_interval_to_source_centerline_error_mm":error,"reference_surface_counts_41_samples":{r:dict(Counter(route.ground_status(p,s) for p in pts)) for r,s in gnd.items()}}
            margins={r:boundary_distance(a,b,s) for r,s in gnd.items()}
            leg["minimum_interval_centerline_to_main_ground_boundary_mm"]=margins
            leg["entire_interval_and_nominal_halfwidth_inside_main_ground_projection"]={r:all(route.ground_status(p,gnd[r])=="on_main_gnd_surface" for p in (a,b)) and margin>float(line[3])/2+route.SAGITTA_MM for r,margin in margins.items()}
            leg["boundary_method"]="Minimum segment-to-every-contour-edge distance, using source arcs flattened with <=1um chord error. Endpoint-inside plus no boundary crossing proves the supplied straight interval's projection remains within the same net-owned polygon; this is not a3Dreturn-current model."
            legs.append(leg)
        spacing=route.parallel_window(*source_lines)
        require(spacing is not None,"Expected uniform paired parallel source traces")
        uniform.append({"pair":pair,"layer":layer,"native_Z_ohm_root_observed":z,"source_parallel_edge_gap_mm":spacing["edge_gap_mm"],"source_parallel_center_spacing_mm":spacing["edge_gap_mm"]+sum(float(l[3]) for l in source_lines)/2,"legs":legs,"scope":"Maps only the supplied flagged interval. Does not infer every other section or a whole-link result."})
    mapped=[]
    for flag in FLAGS:
        pad=next(p for p in geo[flag["net"]]["pads"] if p[0]==flag["source_pad"] and p[1]==flag["layer"])
        a,b=flag["start_mm"],flag["end_mm"];mid=tuple((u+v)/2 for u,v in zip(a,b))
        pts=[tuple(u+(v-u)*i/20 for u,v in zip(a,b)) for i in range(21)]
        require(all(pad_inside(p,pad) for p in pts),"Flagged section is not contained in claimed pad")
        nearest=sorted(({"centerline_distance_mm":route.point_segment(mid,xy(l[1]),xy(l[2])),"endpoints_mm":[xy(l[1]),xy(l[2])],"width_mm":float(l[3])} for l in geo[flag["net"]]["lines"] if l[0]==flag["layer"]),key=lambda r:r["centerline_distance_mm"])[0]
        mapped.append(dict(flag,midpoint_mm=mid,source_pad_geometry=[str(x) for x in pad],all21_section_points_inside_source_pad=True,nearest_same_net_trace=nearest,main_ground_status_at_midpoint={r:route.ground_status(mid,s) for r,s in gnd.items()},distance_to_nearest_main_ground_contour_mm={r:ground_dist(mid,s) for r,s in gnd.items()}))
    result={"date":"2026-12-08","status":"SOURCE_GEOMETRY_MAP_NOT_A_FULL_LINK_QUALIFICATION","source_raw_sha256":RAW_SHA,"source_cad_sha256":CAD_SHA,"native_Z_and_flag_coordinates_provenance":"Root-observed actual Dec8 flagged CSV; raw CSV not downloaded or audited by this script.","coordinate_basis":"Raw ODB++ features explicitly UNITS=MM. Saved-CAD to ODB comparison already independently matched endpoint/pad coordinates using mil x0.0254, with no XY offset. These native flagged coordinates directly locate the named source pads.","nets":nets,"pairs":pairs,"mapped_sections":mapped,"source_feature_ids":{"D4.4_pad_top":184,"U10.1_pad_top":689,"U10.1_vertical_trace_top":2680},"bounded_interpretation":["Low50.2667 section is D4.4 pad metal, not a plain10mil track section. Wider pad with underlying reference offers a plausible local capacitive discontinuity; no numerical causality is claimed.","High235.192 section lies in the tapered U10.1 oval pad exit with no main-GND surface beneath on either examined reference plane. Its partner U10.3 is2.54mm away at this fanout, giving2.286mm gap between nominal0.254mm traces. This plausibly weakens local coupling/reference; no full-link failure or global trace-width change follows.","All eight source traces are0.254mm nominal; all four PHY-side legs transition top/inner2 through two six-layer vias each. Cable-side legs are top-only with zero vias.","Do not treat intentionally isolated cable-side plane clearance as a reason for blanket board-GND fill. Preserve transformer/RJ45 isolation boundaries; this audit makes no CAD change."],"limits":["Main-GND polygon coverage uses1um chord/boundary tolerance and0.1mm centerline samples. It is not a complete copper union, return-current simulation or DRC.","Gap windows are geometric candidates and include fanout; no global impedance is inferred.","Native values are local2D flagged sections, not a complete normal/flagged route profile. Short0.127mm section and pad transition need that context.","Source materials/mask and complete channel/IC model limitations remain; no new part or value decision is made."],"cad_modified":False,"board_pass":False}
    result["uniform_native_flagged_intervals"]=uniform
    result["bounded_interpretation"].append("The supplied 2.02836 mm internal TX interval is uniform 0.254 mm copper / 0.1524 mm edge gap with main GND present at all 41 samples on each of both examined references. The reported 66.3829 ohm section is a genuine uniform-section mismatch in the current local stack/model, not a pad-launch or reference-split anomaly at that interval. Re-solve internal-layer width/gap against the confirmed stack before changing copper; no new dimensions are selected here.")
    try:
        import matplotlib  # Optional plotting dependency; source audit does not require it.
    except ModuleNotFoundError:
        result["plots"]=[]
        result["plot_not_generated_reason"]="Matplotlib is absent from the available Python runtime; exact source audit data is retained."
    else:
        plot(geo,gnd)
        result["plots"]=[str(PLOT.with_suffix(s).relative_to(ROOT)).replace("\\","/") for s in (".svg",".png")]
    require(sha(RAW)==RAW_SHA and sha(CAD)==CAD_SHA,"Sources changed")
    result["source_hashes_preserved"]=True
    with OUT.open("w",encoding="utf-8") as handle:json.dump(result,handle,indent=2);handle.write("\n")
    print(json.dumps({"report":str(OUT),"uniform_native_flagged_intervals":uniform},indent=2))


if __name__=="__main__":main()
