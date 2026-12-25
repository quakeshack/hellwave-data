"""Builds the parts of Hellwave's nail turret, a Super Nailgun on a tripod, from LibreQuake's `g_nail2`.

Run by build-models.sh, everything after `--` belongs to this script:

    blender -b g_nail2.mdl.blend --python-exit-code 1 --python build-turret.py -- --part gun --output work/turret_gun.blend

It writes a `.blend` for the exporters of qs-tools:

* `gun`: what turns. The world model without its hand grip, with the mount it tilts on, the barrels on a bone of their own. Frame 1 is
  `idle`, the others are `fire`, a whole turn of the barrels to be played as a loop. Origin: where the gun turns.
* `base`: the tripod with its ammo box. It does not turn. Origin: the origin of the turret entity, 24 units above the floor.
* `ghost`: both in one piece, for the preview. `--tint` paints the skin in one color, `--skin` says where to write it.

The base is painted with pieces of the skin of the gun, so there is one texture for both and the colors belong together.
"""

from __future__ import annotations

import argparse
import math
import os
import sys

import bpy
import numpy as np
from mathutils import Matrix, Vector

# The gun in `g_nail2`, in its own units: the axis the barrels turn around, and what is cut away.
BARREL_AXIS_Y = 0.03
BARREL_AXIS_Z = 33.0
PIVOT_X = 0.0
BARRELS_START_X = 3.0
"""Pieces that end behind this are the hand grip and the bar that holds it."""
GRIP_END_X = -9.5
"""The rail below the gun. The mount takes its place, the rail would hit the tripod when the gun looks up."""
RAIL_TOP_Z = 30.5

GUN_SCALE = 0.72

# The turret, in game units around the origin of the entity (its box is 32 by 32 by 56, from -24 to 32).
FLOOR_Z = -24.0
"""`GUN_HEIGHT` in entity/Turret.ts."""
PIVOT_Z = 16.0

# A whole turn: the loop blends its last frame into its first, which has to go on in the same direction. build-models.sh names as many frames.
FIRE_FRAMES = 24
SKIN_SIZE = 200

# Pieces of the skin in pixels, from its upper left corner: left, top, right, bottom.
BLUE_STEEL = (139, 13, 200, 29)
GREEN_PLATE = (31, 124, 54, 167)
BROWN_PLATE = (12, 41, 46, 74)
BARE_STEEL = (74, 169, 112, 181)
ROUND_CAP = (57, 131, 76, 150)


class Shapes:
    """Collects faces for a mesh. No two faces share a vertex, so every edge is a hard one."""

    def __init__(self) -> None:
        self.vertices: list[Vector] = []
        self.faces: list[tuple[int, ...]] = []
        self.uvs: list[tuple[float, float]] = []

    def face(self, corners: list[Vector], places: list[tuple[float, float]], piece: tuple[int, int, int, int]) -> None:
        """Adds a face, counterclockwise from outside. `places` are 0 to 1 within the piece of the skin."""
        left, top, right, bottom = piece
        first = len(self.vertices)
        self.vertices.extend(corners)
        self.faces.append(tuple(range(first, first + len(corners))))
        for u, v in places:
            self.uvs.append(((left + u * (right - left)) / SKIN_SIZE, 1.0 - (top + v * (bottom - top)) / SKIN_SIZE))

    def tube(self, ends: list[list[Vector]], piece: tuple[int, int, int, int], along_u: bool = False) -> None:
        """Joins rings of corners with quads. `along_u` lays the length of the tube along the width of the piece."""
        for step, (ring, following) in enumerate(zip(ends, ends[1:])):
            start, stop = step / (len(ends) - 1), (step + 1) / (len(ends) - 1)
            for i in range(len(ring)):
                j = (i + 1) % len(ring)
                places = [(0.0, start), (1.0, start), (1.0, stop), (0.0, stop)]
                if along_u:
                    places = [(v, u) for u, v in places]
                self.face([ring[i], ring[j], following[j], following[i]], places, piece)

    def cap(self, ring: list[Vector], piece: tuple[int, int, int, int], flip: bool = False) -> None:
        """Closes a ring with one face."""
        count = len(ring)
        places = [(0.5 + 0.5 * math.cos(2 * math.pi * (i + 0.5) / count), 0.5 + 0.5 * math.sin(2 * math.pi * (i + 0.5) / count)) for i in range(count)]
        if flip:
            ring, places = ring[::-1], places[::-1]
        self.face(ring, places, piece)

    def solid(self, rings: list[list[Vector]], side: tuple[int, int, int, int], cap: tuple[int, int, int, int], along_u: bool = False) -> None:
        """A closed tube. The rings run counterclockwise around the direction from the first to the last."""
        self.tube(rings, side, along_u)
        self.cap(rings[0], cap, flip=True)
        self.cap(rings[-1], cap)


def ring(center: Vector, right: Vector, up: Vector, radius: float, sides: int) -> list[Vector]:
    """A regular ring of corners, counterclockwise around `right` cross `up`, with a flat side down."""
    angles = [2 * math.pi * (i + 0.5) / sides for i in range(sides)]
    return [center + right * (math.cos(a) * radius) + up * (math.sin(a) * radius) for a in angles]


X, Y, Z = Vector((1, 0, 0)), Vector((0, 1, 0)), Vector((0, 0, 1))


def add_mount(shapes: Shapes) -> None:
    """What the gun tilts on, around the origin of the gun: half a disc below it, and the ends of its axle."""
    # z cross x is y, so the corners run counterclockwise around y; the flat side is inside of the gun
    angles = [math.radians(90.0 + 180.0 * i / 8) for i in range(9)]
    disc = [Z * (math.cos(a) * 5.6) + X * (math.sin(a) * 5.6) for a in angles]
    shapes.solid([[point + Y * y for point in disc] for y in (-1.8, 1.8)], BARE_STEEL, GREEN_PLATE)
    for y in (-2.4, 2.6):
        shapes.solid([ring(Y * (y + offset), Z, X, 1.9, 8) for offset in (-1.0, 1.0)], BARE_STEEL, ROUND_CAP)


def add_base(shapes: Shapes) -> None:
    """The tripod, around the origin of the turret."""
    # turntable, post and hub
    shapes.solid([ring(Z * z, X, Y, radius, 8) for z, radius in ((7.0, 2.4), (8.4, 4.2), (10.6, 4.2))], BARE_STEEL, ROUND_CAP)
    shapes.tube([ring(Z * z, X, Y, 2.3, 8) for z in (-1.0, 7.0)], BLUE_STEEL)
    shapes.solid([ring(Z * z, X, Y, radius, 6) for z, radius in ((-7.0, 3.6), (-5.5, 5.0), (-1.5, 5.0), (0.0, 3.2))], BROWN_PLATE, BROWN_PLATE)

    # two legs ahead, one behind that takes the recoil
    for yaw, reach in ((48.0, 17.0), (-48.0, 17.0), (180.0, 14.5)):
        outward = Vector((math.cos(math.radians(yaw)), math.sin(math.radians(yaw)), 0.0))
        sideways = Z.cross(outward)
        knee, foot = outward * (reach * 0.62) + Z * -8.0, outward * reach + Z * (FLOOR_Z + 1.2)
        points = [(outward * 2.5 + Z * -3.2, 1.9), (knee, 1.6), (foot, 1.1)]
        rings = []
        for index, (point, half) in enumerate(points):
            ahead = (points[min(index + 1, 2)][0] - points[max(index - 1, 0)][0]).normalized()
            upward = ahead.cross(sideways).normalized()
            # sideways cross -upward is the way ahead
            rings.append([point + sideways * (a * half) - upward * (b * half) for a, b in ((-1, -1), (1, -1), (1, 1), (-1, 1))])
        shapes.solid(rings, BLUE_STEEL, BLUE_STEEL, along_u=True)
        pad = outward * (reach - 0.8)
        shapes.solid([ring(pad + Z * z, outward, sideways, radius, 6) for z, radius in ((FLOOR_Z, 3.0), (FLOOR_Z + 1.4, 2.2))], BARE_STEEL, BARE_STEEL)

    # the ammo box, on the leg behind
    low, high = Vector((-10.8, -4.4, -5.5)), Vector((-4.0, 4.4, 1.2))
    corners = [(low.x, low.y), (high.x, low.y), (high.x, high.y), (low.x, high.y)]
    shapes.solid([[Vector((x, y, z)) for x, y in corners] for z in (low.z, high.z)], GREEN_PLATE, GREEN_PLATE)


def pieces_of(mesh: bpy.types.Mesh) -> list[list[int]]:
    """The vertices of each connected piece."""
    parents = list(range(len(mesh.vertices)))

    def find(index: int) -> int:
        while parents[index] != index:
            index = parents[index]
        return index

    for edge in mesh.edges:
        parents[find(edge.vertices[0])] = find(edge.vertices[1])
    pieces: dict[int, list[int]] = {}
    for vertex in mesh.vertices:
        pieces.setdefault(find(vertex.index), []).append(vertex.index)
    return list(pieces.values())


def read_gun(source: bpy.types.Object) -> tuple[Shapes, set[int]]:
    """The gun around its pivot, without grip and rail, and which of its vertices are the barrels.

    The vertices stay shared here, the gun is shaded smooth like every LibreQuake weapon.
    """
    mesh = source.data
    world = [source.matrix_world @ v.co for v in mesh.vertices]
    cut, barrels = set(), set()
    counts = {"grip": 0, "rail": 0, "barrels": 0}
    for piece in pieces_of(mesh):
        lows = [min(world[i][axis] for i in piece) for axis in range(3)]
        highs = [max(world[i][axis] for i in piece) for axis in range(3)]
        if highs[0] < GRIP_END_X and lows[2] < 24.0:
            cut.update(piece)
            counts["grip"] += 1
        elif lows[0] < 0.0 and highs[2] < RAIL_TOP_Z:
            cut.update(piece)
            counts["rail"] += 1
        elif lows[0] > BARRELS_START_X:
            barrels.update(piece)
            counts["barrels"] += 1
    if counts != {"grip": 2, "rail": 1, "barrels": 1}:
        raise SystemExit(f"build-turret: g_nail2 is not the model this was written for, found {counts}")

    shapes, kept, uv_data = Shapes(), {}, mesh.uv_layers.active.uv
    pivot = Vector((PIVOT_X, BARREL_AXIS_Y, BARREL_AXIS_Z))
    for index, position in enumerate(world):
        if index not in cut:
            kept[index] = len(shapes.vertices)
            shapes.vertices.append((position - pivot) * GUN_SCALE)
    for polygon in mesh.polygons:
        if polygon.vertices[0] in kept:
            shapes.faces.append(tuple(kept[i] for i in polygon.vertices))
            shapes.uvs.extend(tuple(uv_data[loop].vector) for loop in polygon.loop_indices)
    return shapes, {kept[i] for i in barrels}


def make_object(name: str, shapes: Shapes, image: bpy.types.Image) -> bpy.types.Object:
    mesh = bpy.data.meshes.new(name)
    mesh.from_pydata(shapes.vertices, [], shapes.faces)
    mesh.uv_layers.new(name="skin").uv.foreach_set("vector", [value for uv in shapes.uvs for value in uv])
    mesh.polygons.foreach_set("use_smooth", [True] * len(mesh.polygons))
    material = bpy.data.materials.new(name)
    material.use_nodes = True
    texture = material.node_tree.nodes.new("ShaderNodeTexImage")
    texture.image = image
    shader = next(node for node in material.node_tree.nodes if node.type == "BSDF_PRINCIPLED")
    material.node_tree.links.new(texture.outputs["Color"], shader.inputs["Base Color"])
    mesh.materials.append(material)
    mesh.update()
    created = bpy.data.objects.new(name, mesh)
    bpy.context.scene.collection.objects.link(created)
    return created


def rig_gun(gun: bpy.types.Object, barrels: set[int]) -> None:
    """Puts the barrels on a bone that turns them, and the rest on one that does not move."""
    scene = bpy.context.scene
    armature = bpy.data.objects.new("turret", bpy.data.armatures.new("turret"))
    scene.collection.objects.link(armature)
    bpy.context.view_layer.objects.active = armature
    bpy.ops.object.mode_set(mode="EDIT")
    for name in ("gun", "barrels"):
        bone = armature.data.edit_bones.new(name)
        bone.head, bone.tail = (0, 0, 0), (4, 0, 0)  # a bone points along its own y, so that is the axis to turn
    armature.data.edit_bones["barrels"].parent = armature.data.edit_bones["gun"]
    bpy.ops.object.mode_set(mode="OBJECT")

    everything = range(len(gun.data.vertices))
    gun.vertex_groups.new(name="gun").add([i for i in everything if i not in barrels], 1.0, "REPLACE")
    gun.vertex_groups.new(name="barrels").add(sorted(barrels), 1.0, "REPLACE")
    gun.modifiers.new("turret", "ARMATURE").object = armature

    pose = armature.pose.bones["barrels"]
    pose.rotation_mode = "QUATERNION"
    scene.frame_start, scene.frame_end = 1, 1 + FIRE_FRAMES
    for frame in range(1, FIRE_FRAMES + 2):
        # frame 1 is idle, the first of `fire` is the same pose
        turn = math.radians(360.0 * max(0, frame - 2) / FIRE_FRAMES)
        pose.rotation_quaternion = Matrix.Rotation(turn, 3, "Y").to_quaternion()
        pose.keyframe_insert("rotation_quaternion", frame=frame)


def paint_skin(image: bpy.types.Image, tint: tuple[float, float, float], path: str) -> bpy.types.Image:
    """The skin in shades of one color, much brighter than it is: a ghost has to be seen in the dark."""
    width, height = image.size
    pixels = np.empty(width * height * 4, dtype=np.float32)
    image.pixels.foreach_get(pixels)
    pixels = pixels.reshape(-1, 4)
    shade = np.sqrt(pixels[:, :3].max(axis=1))
    shade = 0.3 + 0.7 * shade / shade.max()
    pixels[:, :3] = shade[:, None] * np.array(tint, dtype=np.float32)
    pixels[:, 3] = 1.0
    painted = bpy.data.images.new(os.path.splitext(os.path.basename(path))[0], width, height, alpha=False)
    painted.pixels.foreach_set(pixels.ravel())
    painted.filepath_raw, painted.file_format = path, "PNG"
    painted.save()
    return bpy.data.images.load(path)


def join(shapes: Shapes, others: Shapes, offset: Vector) -> None:
    first = len(shapes.vertices)
    shapes.vertices.extend(vertex + offset for vertex in others.vertices)
    shapes.faces.extend(tuple(first + index for index in face) for face in others.faces)
    shapes.uvs.extend(others.uvs)


def main(argv: list[str]) -> None:
    parser = argparse.ArgumentParser(prog="build-turret.py")
    parser.add_argument("--part", required=True, choices=("gun", "base", "ghost"))
    parser.add_argument("--output", required=True, help="the .blend to write")
    parser.add_argument("--tint", help="ghost: its color as r,g,b, 0 to 1")
    parser.add_argument("--skin", help="ghost: the .png to write, the material is named after it")
    arguments = parser.parse_args(argv)

    source = next(o for o in bpy.context.scene.objects if o.type == "MESH")
    image = next(n.image for m in source.data.materials for n in m.node_tree.nodes if n.type == "TEX_IMAGE" and n.image)
    image.filepath = bpy.path.abspath(image.filepath)  # the output is somewhere else

    shapes = Shapes()
    barrels: set[int] = set()
    if arguments.part != "base":
        shapes, barrels = read_gun(source)
        add_mount(shapes)
    if arguments.part == "base":
        add_base(shapes)
    if arguments.part == "ghost":
        tripod = Shapes()
        add_base(tripod)
        join(tripod, shapes, Z * PIVOT_Z)
        shapes = tripod
        if not arguments.tint or not arguments.skin:
            raise SystemExit("build-turret: a ghost needs --tint and --skin")
        red, green, blue = (float(value) for value in arguments.tint.split(","))
        image = paint_skin(image, (red, green, blue), os.path.abspath(arguments.skin))

    for other in list(bpy.context.scene.objects):
        for collection in list(other.users_collection):
            collection.objects.unlink(other)

    created = make_object(f"turret_{arguments.part}", shapes, image)
    if arguments.part == "gun":
        rig_gun(created, barrels)

    positions = [vertex.co for vertex in created.data.vertices]
    triangles = sum(len(polygon.vertices) - 2 for polygon in created.data.polygons)
    box = [f"{min(p[axis] for p in positions):.1f} to {max(p[axis] for p in positions):.1f}" for axis in range(3)]
    bpy.ops.wm.save_as_mainfile(filepath=os.path.abspath(arguments.output), copy=True)
    print(f"build-turret: {arguments.part}: {triangles} triangles, x {box[0]}, y {box[1]}, z {box[2]}")


if __name__ == "__main__":
    main(sys.argv[sys.argv.index("--") + 1:])
