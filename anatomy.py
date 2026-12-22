"""Render a translucent projection of the articulated BodyParts3D meshes."""
import math
import cv2
import moderngl as gl
import numpy as np

from tracking import ASSETS


def unit(v):
    return v / max(np.linalg.norm(v), 1e-6)


def hinge(angle):
    c, s = math.cos(angle), math.sin(angle)
    return np.array([[1, 0, 0], [0, c, -s], [0, s, c]])


class Anatomy:
    def __init__(self, width, height):
        self.ctx = gl.create_context(standalone=True)
        self.program = self.ctx.program(vertex_shader="""
            #version 330
            in vec3 vertex;
            in vec3 normal;
            uniform mat3 transform;
            uniform mat3 normals;
            uniform vec2 center;
            uniform vec2 viewport;
            out vec3 n;
            out vec3 pos;
            void main() {
                vec3 p = transform * vertex;
                gl_Position = vec4((center + p.xy) * 2.0 / viewport - 1.0, 0., 1.);
                n = normals * normal;
                pos = vertex;
            }""", fragment_shader="""
            #version 330
            in vec3 n;
            in vec3 pos;
            uniform float density;
            uniform float fade;
            out float light;
            void main() {
                float grazing = 1.0 - abs(normalize(n).z);
                float rim = pow(grazing, 3.);
                float attenuation = exp(min(0., (pos.z+4.) * fade));
                if (fade > .05) {
                    float front = 1. - smoothstep(7., 23., abs(pos.x));
                    float crown = 1. - smoothstep(8., 22., abs(pos.y-60.));
                    attenuation *= (.55 + 1.15*front) * (.56 + 1.28*crown);
                } else if (fade > .01) {
                    float center = 1. - smoothstep(5., 26., abs(pos.x));
                    attenuation *= 1. - .52*center*smoothstep(-25., 8., pos.y);
                    attenuation = max(attenuation, .38 * (1.-smoothstep(-38.,0.,pos.y)));
                }
                light = density * (.049 + .07*grazing + .65*rim) * attenuation;
            }""")
        self.program['viewport'].value = (width, height)
        self.meshes = {}
        with np.load(ASSETS / 'anatomy.npz') as data:
            for name in data.files:
                if name.endswith('_idx'):
                    continue
                self.meshes[name] = self.ctx.vertex_array(
                    self.program, [(self.ctx.buffer(data[name].tobytes()), '3f 3f', 'vertex', 'normal')],
                    self.ctx.buffer(data[name+'_idx'].tobytes()))
        size = (width, height)
        self.surface = self.ctx.simple_framebuffer(size, components=1, samples=4)
        self.output = self.ctx.simple_framebuffer(size, components=1)
        self.ctx.enable(gl.BLEND)
        self.ctx.blend_func = gl.ONE, gl.ONE

    def draw(self, name, center, matrix, density=1., fade=0.):
        self.program['center'].value = tuple(center[:2])
        self.program['transform'].write(matrix.T.astype('f').tobytes())
        # All three basis vectors are perpendicular, including on the stretched fingers.
        normal = matrix / np.maximum(np.sum(matrix*matrix, axis=0), 1e-7)
        self.program['normals'].write(normal.T.astype('f').tobytes())
        self.program['density'].value = density
        self.program['fade'].value = fade
        self.meshes[name].render()

    def head(self, face):
        eyes = face.points[[33, 133, 362, 263]].mean(0)
        m = face.rotation @ np.diag([1.07, 1.16, 1.0]) * face.scale
        origin = eyes + m[:2] @ [0, 10, 0]
        self.draw('skull', origin, m, .89, .022)
        self.draw('upper', origin, m, .94, .068)
        pivot = np.array([0, 15, -65])
        jaw = m @ hinge(-.44 * face.jaw)
        chin = origin + (m-jaw)[:2] @ pivot
        self.draw('jaw', chin, jaw, .87, .008)
        self.draw('lower', chin, jaw, 1.05, .068)

    def hand(self, p):
        span = np.linalg.norm(p[9]-p[0])
        if span < 5:
            return
        scale = span / 92
        forward = unit(p[9]-p[0])
        palm = unit(np.cross(forward, p[17]-p[5]))
        across = np.cross(palm, forward)
        wrist = p[0] - 3*scale*forward
        self.draw('wrist', wrist, np.column_stack([across, palm, forward])*scale, .7)
        for i, base in enumerate((1, 5, 9, 13, 17)):
            chain = list(p[base:base+4])
            if i:
                root = wrist + scale * (forward*23 + across*(-14, -3, 8, 18)[i-1])
                chain.insert(0, root)
            else:
                chain[0] = wrist + scale * (forward*16 - across*21)
            # Fingertip landmarks sit on the skin beyond the distal phalanx.
            chain[-1] = .80*chain[-1] + .20*chain[-2]
            for j, (a, b) in enumerate(zip(chain, chain[1:])):
                axis = b-a
                if np.linalg.norm(axis) < 1:
                    continue
                x = unit(np.cross(palm, axis))
                y = np.cross(unit(axis), x)
                matrix = np.column_stack([x*scale, y*scale, axis*1.035])
                self.draw(f'b{i}_{j}', a-.0175*axis, matrix, 1.26)

    def render(self, face, hands):
        self.surface.use()
        self.surface.clear()
        if face is not None:
            self.head(face)
        for hand in hands:
            self.hand(hand)
        self.ctx.copy_framebuffer(self.output, self.surface)
        w, h = self.output.size
        raw = self.output.read(components=1, alignment=1)
        light = np.frombuffer(raw, np.uint8).reshape(h, w)
        glow = cv2.GaussianBlur(cv2.resize(light, (w//2, h//2)), (9, 9), 1.8)
        return cv2.addWeighted(light, 1.05, cv2.resize(glow, (w, h)), .34, 0)

    def close(self):
        self.ctx.release()
