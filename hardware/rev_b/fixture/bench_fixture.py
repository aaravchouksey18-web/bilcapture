"""Rev B passive sensor bench fixture; digital candidate, not a medical device.
Run with Python/build123d 0.10.0. Exports into this file's exports directory.
No eye interface, battery, emitter, optical alignment or exposure design.
"""
from pathlib import Path
import hashlib, json, itertools, math
from build123d import *
ROOT=Path(__file__).resolve().parent
OUT=ROOT/'exports'
P={'board_L':70.,'board_W':45.,'board_T':1.6,'board_chamfer':2.,
   'holes':[[4.,4.],[66.,4.],[4.,41.],[66.,41.]],'board_hole_D':2.7,
   'tray_L':110.,'tray_W':80.,'tray_T':3.,'tray_bottom':6.,
   'boss_H':8.,'boss_D':7.,'boss_hole_D':3.2,
   'hood_L':120.,'hood_W':90.,'hood_H':45.,'wall':3.,
   'nut_access_pocket_D':10.,'plinth_H':6.,'PCB_Z':17.,'assembly_lift':2.,
   'cable_notch_W':24.,'cable_notch_H':36.,
   'print_surface_error_assumption':0.5,'board_position_error_assumption':0.5}
def xy(x,y): return (x-P['board_L']/2,P['board_W']/2-y)
def box_at(x,y,z,dx,dy,dz):
    return Pos(x,y,z)*Box(dx,dy,dz,align=(Align.CENTER,Align.CENTER,Align.MIN))
with BuildPart() as tray_bp:
    with Locations((0,0,4)):
        Box(110,80,3,align=(Align.CENTER,Align.CENTER,Align.MIN))
    # Flat, continuous print base; underside nut access pockets only.
    Box(110,80,4,align=(Align.CENTER,Align.CENTER,Align.MIN))
    for a,b in P['holes']:
        x,y=xy(a,b)
        with Locations((x,y,-1)):
            Cylinder(5,5,align=(Align.CENTER,Align.CENTER,Align.MIN),mode=Mode.SUBTRACT)
        with Locations((x,y,7)):
            Cylinder(3.5,8,align=(Align.CENTER,Align.CENTER,Align.MIN))
        with Locations((x,y,3.5)):
            Cylinder(1.6,12,align=(Align.CENTER,Align.CENTER,Align.MIN),mode=Mode.SUBTRACT)
tray=tray_bp.part; tray.label='PRINT_CANDIDATE_tray'
with BuildPart() as hood_bp:
    Box(120,90,45,align=(Align.CENTER,Align.CENTER,Align.MIN))
    with Locations((0,0,-1)):
        Box(114,84,43,align=(Align.CENTER,Align.CENTER,Align.MIN),mode=Mode.SUBTRACT)
    # Intentional cable opening, therefore no optical isolation claim.
    with Locations((-59,1.11,-1)):
        Box(8,24,37,align=(Align.CENTER,Align.CENTER,Align.MIN),mode=Mode.SUBTRACT)
hood=hood_bp.part; hood.label='PRINT_CANDIDATE_hood_NOT_LIGHT_TIGHT'
verts=[(-33,-22.5),(33,-22.5),(35,-20.5),(35,20.5),(33,22.5),(-33,22.5),(-35,20.5),(-35,-20.5)]
with BuildPart() as board_bp:
    with BuildSketch(Plane.XY.offset(15)):
        Polygon(*verts)
    extrude(amount=1.6)
    for a,b in P['holes']:
        x,y=xy(a,b)
        with Locations((x,y,14.5)):
            Cylinder(1.35,3,align=(Align.CENTER,Align.CENTER,Align.MIN),mode=Mode.SUBTRACT)
board=board_bp.part; board.label='REFERENCE_board_70x45'
# Only maximum reserved occupied envelopes, not supplier STEP component models.
sensor=box_at(*xy(45,22.5),16.6,2.075,2.475,1.0); sensor.label='REFERENCE_sensor_envelope'
header=box_at(*xy(8,21.39),16.6,8,28,15); header.label='RESERVED_header_and_mate_envelope'
# Reserve 2 mm above rest of PCB; not displayed in assembly as a fitted part.
lowparts=box_at(0,0,16.6,70,45,2)
for a,b in P['holes']:
    x,y=xy(a,b)
    lowparts=lowparts-(Pos(x,y,16)*Cylinder(4,4,align=(Align.CENTER,Align.CENTER,Align.MIN)))
parts={'tray':tray,'hood':hood,'board':board,'sensor':sensor,'header_reservation':header}
for ref,a,b in [('C1',41.5,20),('C2',14,17.5),('R7',33,25.5),('R8',33,29.5)]:
    dims=(2.4,1.6,1.0) if ref.startswith('R') else (2.2,1.45,1.45)
    part=box_at(*xy(a,b),16.6,*dims);part.label=f'RESERVATION_{ref}_0805_max'
    parts[ref]=part
for i,(a,b) in enumerate(P['holes'],1):
    x,y=xy(a,b)
    # External envelopes only: no modeled threads, sockets or clamping force.
    shank=Pos(x,y,.6)*Cylinder(1.25,16,align=(Align.CENTER,Align.CENTER,Align.MIN))
    head=Pos(x,y,16.6)*Cylinder(2.25,2.5,align=(Align.CENTER,Align.CENTER,Align.MIN))
    screw=shank+head; screw.label=f'REFERENCE_M2p5x16_screw_{i}'
    with BuildPart() as nb:
        with BuildSketch(Plane.XY.offset(2)):
            with Locations((x,y)):
                RegularPolygon(5/math.sqrt(3),6)
        extrude(amount=2)
        with Locations((x,y,1.5)):
            Cylinder(1.3,3,align=(Align.CENTER,Align.CENTER,Align.MIN),mode=Mode.SUBTRACT)
    nut=nb.part; nut.label=f'REFERENCE_M2p5_nut_{i}'
    parts[f'screw_{i}']=screw;parts[f'nut_{i}']=nut
# Lift all mounted items 2 mm to improve screw-tip-to-table margin.
# Add solid bottom plinth while retaining open underside nut-access pockets.
for name in list(parts):
    if name!='hood':
        label=parts[name].label;parts[name]=Pos(0,0,2)*parts[name];parts[name].label=label
tray=parts['tray']+Box(110,80,2,align=(Align.CENTER,Align.CENTER,Align.MIN))
for a,b in P['holes']:
    x,y=xy(a,b);tray=tray-(Pos(x,y,-1)*Cylinder(5,7,align=(Align.CENTER,Align.CENTER,Align.MIN)))
tray.label='PRINT_CANDIDATE_tray';parts['tray']=tray
board=parts['board'];sensor=parts['sensor'];header=parts['header_reservation']
lowparts=Pos(0,0,2)*lowparts
def bbox(s):
    b=s.bounding_box(); return {'min':list(b.min),'max':list(b.max),'size':list(b.size)}
def digest(p): return hashlib.sha256(p.read_bytes()).hexdigest()
def main():
    OUT.mkdir(exist_ok=True)
    for n,s in [('tray',tray),('hood',hood)]:
        export_step(s,OUT/f'CANDIDATE_{n}.step')
        export_stl(s,OUT/f'CANDIDATE_{n}.stl',tolerance=0.05,angular_tolerance=0.1)
    assembly=Compound(label='PASSIVE_SENSOR_BENCH_REFERENCE',children=list(parts.values()))
    export_step(assembly,OUT/'CANDIDATE_bench_assembly.step')
    pair=[]
    for (na,a),(nb,b) in itertools.combinations(parts.items(),2):
        inter=a.intersect(b)
        vol=0 if inter is None else inter.volume
        pair.append({'a':na,'b':nb,'intersection_mm3':vol,'distance_mm':a.distance_to(b),
                     'expected_contact':(set([na,nb]) in [set(['tray','board']),set(['board','sensor']),set(['board','header_reservation'])]) or (na=='board' and (nb.startswith('screw_') or nb in ['C1','C2','R7','R8'])) or (na=='tray' and nb.startswith('nut_'))})
    checks={'valid_all':all(s.is_valid for s in parts.values()),
            'single_solid_tray_hood':len(tray.solids())==len(hood.solids())==1,
            'no_positive_part_intersections':all(p['intersection_mm3']<1e-6 for p in pair),
            'hood_tray_side_clearance_mm':(114-110)/2,
            'hood_header_roof_clearance_mm':42-(18.6+15),
            'hood_board_side_clearance_mm':min((114-70)/2,(84-45)/2),
            'PCB_underside_clearance_mm':17-9,
            'tray_hood_min_clearance_mm':tray.distance_to(hood),
            'low_component_reservation_clear_of_fixture':lowparts.distance_to(hood)>0 and lowparts.distance_to(tray)>0,
            'minimum_hood_tray_clearance_with_0p5mm_error_each_mm':2-2*.5,
            'floor_clearance_for_M2p5_nut_2mm_max_mm':6-2,
            'screw_length_16mm_tip_above_support_plane_mm':18.6-16,
            'screw_tip_clearance_under_assumed_0p5_plus_0p5_print_0p2_board_0p3_screw_errors_mm':2.6-.5-.5-.2-.3}
    report={'status':'DIGITAL NOMINAL CANDIDATE ONLY; no fabrication, hardware or medical validation',
            'source_sha256':digest(Path(__file__)),'parameters_mm':P,
            'part_geometry':{n:{'valid':s.is_valid,'solids':len(s.solids()),'volume_mm3':s.volume,'bbox':bbox(s)} for n,s in parts.items()},
            'pairs':pair,'checks':checks,
            'excluded':['actual cable bend/strain relief and insertion','fastener threads, preload, torque and retention','component tolerance limits','optical opacity/light leakage','thermal/fire/electrical qualification','human contact','physical print/assembly'],
            'export_sha256':{f.name:digest(f) for f in OUT.iterdir() if f.is_file()}}
    (ROOT/'verification.json').write_text(json.dumps(report,indent=2)+'\n')
    print(json.dumps(checks,indent=2))
    assert checks['valid_all'] and checks['single_solid_tray_hood'] and checks['no_positive_part_intersections']
if __name__=='__main__': main()
