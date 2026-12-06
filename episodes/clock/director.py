"""Stage the clock rule. All cue frames come from the local narrator's take."""
import math

import bpy
from rbx.core import box, cyl, hexc, mat


def clock_text(label, material):
    curves = bpy.data.curves.new("Time " + label, "FONT")
    curves.body = label
    curves.align_x = "CENTER"
    curves.align_y = "CENTER"
    curves.size = .78
    curves.extrude = .018
    curves.materials.append(material)
    obj = bpy.data.objects.new(label, curves)
    bpy.context.scene.collection.objects.link(obj)
    obj.location = (1.12, 1.02, 6.0)
    obj.rotation_euler.x = math.pi / 2
    return obj


def dial_hand(name, length, radius, angle, color, depth):
    hinge = bpy.data.objects.new(name + " pivot", None)
    bpy.context.scene.collection.objects.link(hinge)
    hinge.location = (0, depth, 7.03)
    box(name, (radius, .06, length), (0, 0, length / 2), color, .025, parent=hinge)
    hinge.rotation_euler.y = math.radians(angle)
    return hinge


def direct(scene, shot, actors, job):
    frame_count = job["frames"]
    ink = mat("Clock midnight", hexc("#1e3449"))
    ivory = mat("Clock enamel", hexc("#fff6dc"))
    brass = mat("Clock case", hexc("#a6763f"), metal=.25)
    red = mat("Clock signal", hexc("#d33d2f"))

    box("Post", (.40,.5,6), (0,2.0,3.0), brass)
    for name, radius, depth, color in [("Bezel",1.80,1.70,brass), ("Dial",1.63,1.45,ivory)]:
        cyl(name, radius, .19, (0,depth,7.03), color, 64, bev=.045, rot=(90,0,0))
    for i in range(12):
        angle = i * math.tau / 12
        box("Hour", (.08,.04,.20), (1.44*math.sin(angle),1.32,7.03+1.44*math.cos(angle)),
            ink, .012, rot=(0,math.degrees(angle),0))
    box("Digital window", (2.05,.15,.91), (1.12,1.18,6.0), ink, .08)
    jump = shot["id"] == "jump"
    if not jump:
        clock_text("6:00", ivory)
    minute = dial_hand("Minute",1.23,.095,-6 if jump else 0,red,1.14)
    dial_hand("Hour hand",.82,.15,180,ink,1.18)
    cyl("Axle",.12,.11,(0,1.08,7.03),brass,32,rot=(90,0,0))
    if jump:
        cue = job["words"][2]["first"]
        minute.keyframe_insert(data_path="rotation_euler",frame=max(1,cue-1))
        minute.rotation_euler.y = 0
        minute.keyframe_insert(data_path="rotation_euler",frame=min(frame_count,cue+1))
        # A flip readout makes a one-minute jump legible even at phone size.
        for label,before,after in [("5:59",False,True),("6:00",True,False)]:
            readout = clock_text(label, ivory)
            for f,hidden in [(1,before),(cue,after)]:
                readout.hide_render = hidden
                readout.keyframe_insert(data_path="hide_render",frame=f)
    else:
        arm = actors["june"]["shL"]
        # Clear the kit's idle keys on this one joint and author the held signal.
        arm.animation_data_clear()
        cue = job["words"][1]["first"]
        for frame,pose in [(1,(0,-.06,0)),(cue,(0,-.06,0)),
                           (min(frame_count,cue+9),(-.5,-2.55,.08)),(frame_count,(-.5,-2.55,.08))]:
            arm.rotation_euler = pose
            arm.keyframe_insert(data_path="rotation_euler",frame=frame)
