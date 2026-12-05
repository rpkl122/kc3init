"""Episode-specific performances and fairground props, keyed to Kokoro's take."""
import math
import bpy
from mathutils import Vector
from rbx.core import box, cyl, hexc, mat, sphere


def direct(scene, shot, actors, job):
    sid=int(shot["id"][1:])
    total=job["frames"]
    words=job["words"]
    gold=mat("Fair brass",hexc("#f4c36a"),metal=.3)
    red=mat("Wheel enamel",hexc("#c24643"))
    blue=mat("Booth navy",hexc("#25465c"))
    silk=mat("Knotted silk",hexc("#ff374b"),emit=hexc("#ff374b"),estr=.55)
    if shot["set"]=="fair":
        # A small working observation wheel, anchored in the same part of the square.
        pivot=bpy.data.objects.new("Wheel axle",None)
        scene.collection.objects.link(pivot)
        pivot.location=(-4.5,3.7,6.4)
        for i in range(12):
            angle=i*math.tau/12
            end=Vector((3.1*math.cos(angle),0,3.1*math.sin(angle)))
            spoke=box("Spoke",(.095,.1,3.1),end/2,gold,parent=pivot)
            spoke.rotation_euler.y=math.pi/2-angle
            nxt=Vector((3.1*math.cos(angle+math.tau/12),0,3.1*math.sin(angle+math.tau/12)))
            rim=box("Wheel rim",(.15,.18,(end-nxt).length),(end+nxt)/2,red,parent=pivot)
            rim.rotation_euler=(nxt-end).to_track_quat("Z","Y").to_euler()
            sphere("Gondola",.34,end+Vector((0,-.08,-.14)),blue,(1.18,1,.8),parent=pivot)
        for x,tilt in [(-5.6,10),(-3.4,-10)]:
            box("Trestle",(.29,.35,6.5),(x,3.7,3.16),blue,rot=(0,tilt,0))
        pivot.rotation_euler.y=.13
        pivot.keyframe_insert(data_path="rotation_euler",frame=1)
        if sid not in (6,7,8):
            pivot.rotation_euler.y=.53
            pivot.keyframe_insert(data_path="rotation_euler",frame=total)
    if sid in (4,5,6,7,8):
        cuff=box("Milo rolls back his sleeve",(1.04,1.04,.75),(0,0,-1.05),
                 actors["milo"]["torso"].data.materials[0],.08,parent=actors["milo"]["shL"])
        cue=min(len(words)-1,2)
        states={4:[(1,-.18),(words[-4]["first"],-.20),(words[-1]["first"],-1.08)],
                8:[(1,-1.08),(words[cue]["last"],-1.08),(words[4]["last"],-.18)]}
        for f,z in states.get(sid,[(1,-1.08)]):
            cuff.location.z=z
            cuff.keyframe_insert(data_path="location",frame=f)
    if sid in (6,7,8):
        for i in range(3):
            # Passing shoulders break the sightline, while Milo's foreground wrist stays lit.
            x=2.6+i
            coat=box("Passing coat",(1.45,.65,1.98),(x,-.74,2.65),blue,.22)
            head=sphere("Profile",.49,(0,0,1.4),gold,parent=coat)
            for f,delta in [(1,2),(total//2,0),(total,-2.5)]:
                coat.location.x=x+delta
                coat.keyframe_insert(data_path="location",frame=f)
    if sid==12:
        # Rest the ribbon on the threshold and bring June's hand into contact after speech.
        data=bpy.data.curves.new("Loose silk","CURVE")
        data.dimensions="3D"
        data.bevel_depth=.08
        curve=bpy.data.objects.new("Ribbon on threshold",data)
        scene.collection.objects.link(curve)
        data.materials.append(silk)
        sp=data.splines.new("BEZIER")
        sp.bezier_points.add(3)
        for p,xyz in zip(sp.bezier_points,[(-1.15,-.4,.08),(-.3,-.2,.08),(.38,-.65,.08),(1,-.3,.08)]):
            p.co=xyz
            p.handle_left_type=p.handle_right_type="AUTO"
        root=actors["june"]["root"]
        onset=min(total-6,words[-1]["last"])
        scene.frame_set(onset)
        initial=root.location.copy()
        def hand(role,side):
            return actors[role]["sh"+side].matrix_world @ Vector((0,-.35,-1.22))
        for f in sorted({1,onset,min(total,onset+18),total}):
            scene.frame_set(f)
            root.location=initial
            bpy.context.view_layer.update()
            gap=hand("milo","L")-hand("june","R")
            if f>onset:
                root.location.x+=gap.x-.26
                root.location.y+=gap.y
            root.keyframe_insert(data_path="location",frame=f)
    if sid in (3,5,7,8):
        arm=actors["june"]["shR"]
        # Pair of deliberate tugs around one spoken cue.
        cue=words[min({3:3,5:3,7:12,8:7}[sid],len(words)-1)]["first"]
        for shift in [0,9]:
            for dt,angle in [(0,.35),(3,.78),(7,.35)]:
                f=min(total,cue+shift+dt)
                arm.rotation_euler.y=angle
                arm.keyframe_insert(data_path="rotation_euler",frame=f)
        # Wrist spline was staged before custom acting. Re-bake updated hand positions.
        sp=bpy.data.objects["Promise ribbon"].data.splines[0]
        for f in sorted({1,total,*range(1,total,3)}):
            scene.frame_set(f)
            a,b=[actors[r]["sh"+h].matrix_world @ Vector((0,-.43,-1.3)) for r,h in shot["ribbon"]["wrists"]]
            for p,xyz in zip(sp.bezier_points,[a,(a+b)/2+Vector((0,-.13,-.38)),b]):
                p.co=xyz
                p.keyframe_insert(data_path="co",frame=f)
