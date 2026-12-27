"""Offscreen regression scenes, reads local texture archives without starting MC.
Python 3.11 + numpy + Pillow, compatibility OpenGL; no game or mod state modified.
"""
import os
os.environ['OPENBLAS_NUM_THREADS']='1'
os.environ['OMP_NUM_THREADS']='1'
import numpy as np
from PIL import Image
from sky_test import encode_png
from check import *
import json, math, time
from functools import lru_cache

F=C.c_float
GL_TEXTURE=3553
def arr(x): return np.ascontiguousarray(x,dtype=np.float32)
def unit(x): return arr(x)/np.linalg.norm(x)
def view(eye,target):
    z=unit(arr(eye)-arr(target))
    x=unit(np.cross((0,1,0),z))
    return arr([(*x,0),(*np.cross(z,x),0),(*z,0),(0,0,0,1)])
def proj(w,h):
    k=1./math.tan(math.radians(63)/2)
    n,f=.05,164.
    return arr([[k*h/w,0,0,0],[0,k,0,0],[0,0,-(f+n)/(f-n),-2*f*n/(f-n)],[0,0,-1,0]])

class Test:
    def __init__(self,game,shader,w,h):
        self.main=zipfile.ZipFile(next(game.glob('*.jar')))
        self.ores=zipfile.ZipFile(game/'resourcepacks'/'SPBR-23.1-Ores-Only-16x.zip')
        self.faith=zipfile.ZipFile(next((game/'resourcepacks').glob('Faithful 32x*zip')))
        with zipfile.ZipFile(shader) as z:
            self.props=z.read('shaders/shaders.properties').decode()
            self.files={s:z.read(s).decode() for s in z.namelist() if s.endswith(('.glsl','.vsh','.fsh'))}
        self.w,self.h=w,h
        fn=context()
        self.fn=fn
        self.compile=gl_api(fn)
        for signature,name in (
          ('UU','BindTexture'),('U','ActiveTexture'),('IP','GenTextures'),
          ('UIIIIIIUP','TexImage2D'),('UUI','TexParameteri'),('IP','GenFramebuffers'),('UU','BindFramebuffer'),
          ('UUUUI','FramebufferTexture2D'),('IP','DrawBuffers'),('IIII','Viewport'),('U','Clear'),
          ('FFFF','ClearColor'),('U','UseProgram'),('II','Uniform1i'),('III','Uniform2i'),('IF','Uniform1f'),
          ('IFFF','Uniform3f'),('IIBP','UniformMatrix4fv'),('U','MatrixMode'),('P','LoadMatrixf'),
          ('U','Enable'),('U','Disable'),('U','Begin'),('','End'),('FFF','Vertex3f'),('FF','TexCoord2f'),
          ('UFF','MultiTexCoord2f'),('FFF','Normal3f'),('FFFF','Color4f'),('UFFFF','VertexAttrib4f'),
          ('UU','BlendFunc'),('IIIIUUP','ReadPixels'),('UUUU','BlendFuncSeparate'),('B','DepthMask'),
          ('UIIIIIII','CopyTexSubImage2D'),('UUS','BindAttribLocation'),('U','LinkProgram'),('UUP','GetProgramiv')):
            args=[{'F':F,'I':I,'U':U,'P':P,'B':C.c_ubyte,'S':S}[s] for s in signature]
            setattr(self,name,fn('gl'+name,None,*args))
        self.error=fn('glGetError',U)
        self.status=fn('glCheckFramebufferStatus',U,U)
        self.where=fn('glGetUniformLocation',I,U,S)
        self.attrib=fn('glGetAttribLocation',I,U,S)
        self.fb=U()
        self.GenFramebuffers(1,C.byref(self.fb))
        self.BindFramebuffer(36160,self.fb)
        self.tex={}
        for name,scale in [('depthtex0',1),('depthtex1',1),('colortex0',1),('colortex1',1),
                           ('colortex7',4),('colortex2',4),('colortex3',2),('colortex4',4),('colortex5',2),('resolved',1),('history',2),('output',1)]:
            depth=name.startswith('depth')
            self.tex[name]=self.newtex(w//scale,h//scale,depth=depth,fp=name in ('colortex0','colortex3','colortex5','resolved','history','output'))
        self.tex['colortex6']=self.newtex(w,h)
        for name in ('colortex8','grid_alt'):
            self.tex[name]=self.newtex(128,128,fp=True)
        self.bindfb('history',2)
        self.clear()
        self.validate('start')
    def validate(self,part):
        e=self.error()
        if e: raise ValueError(part,hex(e))
    def newtex(self,w,h,raw=None,depth=False,fp=False):
        ident=U()
        self.GenTextures(1,C.byref(ident))
        self.ActiveTexture(33984)
        self.BindTexture(GL_TEXTURE,ident)
        for key in (10240,10241):self.TexParameteri(GL_TEXTURE,key,9728 if depth or raw else 9729)
        for key in (10242,10243):self.TexParameteri(GL_TEXTURE,key,10497 if raw else 33071)
        self.TexImage2D(GL_TEXTURE,0,33190 if depth else (34842 if fp else 32856),w,h,0,6402 if depth else 6408,5126 if depth else 5121,raw)
        return ident.value
    def bindfb(self,name,scale=1,aux=False,depth=False):
        self.Viewport(0,0,self.w//scale,self.h//scale)
        for idx,t in [(36064,self.tex[name]),(36065,self.tex['colortex1'] if aux else 0),(36096,self.tex['depthtex0'] if depth else 0)]:
            self.FramebufferTexture2D(36160,idx,GL_TEXTURE,t,0)
        material=(aux and self.mode=='quality' and self.dim=='world0'
                  and 'colortex6' in self.files.get('shaders/program/resolve.glsl',''))
        self.FramebufferTexture2D(36160,36066,GL_TEXTURE,self.tex['colortex6'] if material else 0,0)
        self.DrawBuffers(3 if material else 2 if aux else 1,(U*3)(36064,36065,36066))
        self.fn('glReadBuffer',None,U)(36064)
        assert self.status(36160)==36053
    def clear(self):
        self.ClearColor(0,0,0,0)
        self.Clear(16384|256)
    @lru_cache(None)
    def blocktex(self,name,usePBR):
        if name=='polished_fixture':
            return [self.newtex(1,1,bytes(rgba)) for rgba in ((90,125,135,255),(127,127,255,255),(254,56,0,255))]
        pname='assets/minecraft/textures/block/'+name
        ore=pname+'.png' in self.ores.namelist()
        out=[]
        for tag,fallback in (('',None),('_n',bytes((127,127,255,255))),('_s',bytes(4))):
            k=pname+tag+'.png'
            if tag and not (ore and usePBR):
                out.append(self.newtex(1,1,fallback));continue
            z=self.ores if ore else self.faith if k in self.faith.NameToInfo else self.main
            a=Image.open(io.BytesIO(z.read(k))).convert('RGBA')
            # Animated textures: sample the first square frame without changing the source.
            out.append(self.newtex(a.width,a.width,a.tobytes()))
        return out
    @lru_cache(None)
    def program(self,dim,key,mode):
        src=lambda ext:variant(self.files,'shaders/'+dim+'/'+key+'.'+ext,mode)
        p=self.compile(src('vsh'),src('fsh'))
        for i,n in enumerate(['mc_Entity','mc_midTexCoord','at_tangent','at_midBlock']):
            self.BindAttribLocation(p,12+i,n.encode())
        self.LinkProgram(p)
        ok=I()
        self.GetProgramiv(p,0x8b82,C.byref(ok))
        assert ok.value,key
        return p
    def matrices(self,a,b):
        for i,m in [(5889,a),(5888,b)]:
            self.MatrixMode(i)
            self.LoadMatrixf(arr(m.T).ctypes.data_as(P))
    def use(self,name):
        p=self.program(self.dim,name,self.mode)
        self.UseProgram(p)
        def loc(s):return self.where(p,s.encode())
        for k,x in self.ints.items():self.Uniform1i(loc(k),x)
        for k,x in self.floats.items():self.Uniform1f(loc(k),x)
        for k,x in self.vecs.items():self.Uniform3f(loc(k),*x)
        self.Uniform2i(loc('eyeBrightnessSmooth'),self.eyeB,self.eyeS)
        for k,x in [('gbufferModelView',self.view),('gbufferProjection',self.proj),('shadowModelView',self.lightView),('shadowProjection',self.lightProj)]:
            prev=self.prevView if k=='gbufferModelView' else x
            for s,m in [(k,x),(k+'Inverse',np.linalg.inv(x)),(k.replace('gbuffer','gbufferPrevious'),prev)]:
                mt=arr(m.T)
                self.UniformMatrix4fv(loc(s),1,0,mt.ctypes.data_as(P))
        for i,k in enumerate(('gtexture','normals','specular','depthtex0','depthtex1','colortex0','colortex1','colortex2','colortex3','colortex4','shadowtex0','colortex5','colortex6','shadowcolor0','colortex7','colortex8')):
            if name.startswith('gbuffers_') and k in ('colortex0','colortex1','colortex2','colortex3'):continue
            l=loc(k)
            if l<0:continue
            self.Uniform1i(l,i)
            if k in self.tex:
                self.ActiveTexture(33984+i)
                self.BindTexture(GL_TEXTURE,self.tex[k])
        self.ActiveTexture(33984)
    def screen(self,key,target,scale=1):
        self.bindfb(target,scale)
        if target=='grid_alt':self.Viewport(0,0,128,128)
        self.Disable(2929)
        self.Disable(3042)
        self.matrices(np.eye(4),np.eye(4))
        self.use(key)
        self.Color4f(.58,.69,.89,1)
        self.Begin(7)
        for x,y in ((-1,-1),(1,-1),(1,1),(-1,1)):
            self.TexCoord2f(x*.5+.5,y*.5+.5)
            self.Vertex3f(x,y,0)
        self.End()
        self.validate(key)
    def draw(self,faces,key,aux):
        if key=='shadow':
            self.Viewport(0,0,self.res,self.res)
            for idx,t in [(36064,0),(36065,0),(36096,self.tex['shadowtex0'])]:
                self.FramebufferTexture2D(36160,idx,GL_TEXTURE,t,0)
            self.DrawBuffers(1,(U*1)(0))
            self.fn('glReadBuffer',None,U)(0)
            assert self.status(36160)==36053
            if self.grid:
                self.FramebufferTexture2D(36160,36064,GL_TEXTURE,self.tex['shadowcolor0'],0)
                self.DrawBuffers(1,(U*1)(36064))
                self.ClearColor(0,0,0,0)
                self.Clear(16384)
            self.Clear(256)
            self.Disable(3042)
            self.matrices(self.lightProj,self.lightView)
        else:
            self.bindfb('colortex0',aux=aux,depth=True)
            if key=='gbuffers_water' and self.mode=='quality' and '//#define GLASS_LIGHT' in self.files['shaders/lib/options.glsl']:
                self.FramebufferTexture2D(36160,36065,GL_TEXTURE,self.tex['colortex6'],0)
                self.DrawBuffers(2,(U*2)(36064,36065))
                self.fn('glDisablei',None,U,U)(3042,1)
            self.matrices(self.proj,self.view)
        self.Enable(2929)
        self.use(key)
        self.VertexAttrib4f(13,.5,.5,0,0)
        last=None
        for tex,verts,nrm,tan,light,ident,color,*center in faces:
            if tex!=last:
                for i,t in enumerate(self.blocktex(tex,self.pbr)):
                    self.ActiveTexture(33984+i);self.BindTexture(GL_TEXTURE,t)
                self.ActiveTexture(33984)
                last=tex
            self.VertexAttrib4f(12,ident,1 if tex.startswith('water_') else -1,0,0)
            self.VertexAttrib4f(14,*tan,1.)
            self.Normal3f(*nrm)
            self.MultiTexCoord2f(33985,(.5+15*light[0])/16,(.5+15*light[1])/16)
            self.Color4f(*color,1)
            self.Begin(7)
            for xyz,uv in zip(verts,((0,1),(1,1),(1,0),(0,0))):
                if center:self.VertexAttrib4f(15,*((center[0]-xyz)*64),0)
                self.TexCoord2f(*uv)
                self.Vertex3f(*xyz)
            self.End()
        self.validate(key)
    def setup(self,dim,eye,aim,mode,sun=(.32,.81,.5),rain=0.,hand=0,light=0,sky=1,under=0,pbr=True,snow=0.,day=2,frame=0):
        self.dim,self.mode,self.pbr=dim,mode,pbr
        self.view=view(eye,aim)
        self.prevView=self.view
        self.eye=arr(eye)
        self.proj=proj(self.w,self.h)
        self.eyeB,self.eyeS=round(16*light),round(sky*240)
        self.ints=dict(worldDay=day,worldTime=6000 if sun[1]>0 else 18000,moonPhase=day%8,isEyeInWater=under,frameCounter=frame,heldItemId=hand,heldBlockLightValue=light)
        self.floats=dict(frameTimeCounter=46.,viewWidth=self.w,viewHeight=self.h,rainStrength=rain,wetness=rain,far=144.,sunAngle=.25 if sun[1]>0 else .75,alphaTestRef=.1,snowBlend=snow,frameTime=.016)
        fog=(.56,.12,.07) if dim=='world-1' else (.035,.24,.34) if under else (.72,.80,.92)
        self.vecs=dict(sunPosition=self.view[:3,:3]@unit(sun),fogColor=fog,cameraPosition=eye,previousCameraPosition=eye)
        self.solid=[];self.transparent=[]
        self.markers=False
        self.glint=False
        self.floats['moonSoft']=.5+.5*math.cos(day%8*math.pi/4)
        self.shadows=dim=='world0' and 'shaders/world0/shadow.vsh' in self.files and mode!='unshadowed'
        self.capture=self.shadows and mode in ('balanced','quality') and 'shaders/world0/shadow_entities.vsh' in self.files
        self.avatar=False
        self.occluders=[]
        self.grid=self.shadows and mode=='quality' and 'shaders/world0/prepare.fsh' in self.files and '//#define WORLD_LAMPS' in self.files['shaders/lib/options.glsl']
        self.lightView=view(sun if sun[1]>0 else -unit(sun),(0,0,0))
        distance,res=(64,1536) if mode=='quality' else (48,1024)
        self.lightProj=arr(np.diag([1/distance,1/distance,-1/128,1]))
        if self.shadows and getattr(self,'res',0)!=res:
            self.res=res
            self.tex['shadowtex0']=self.newtex(res,res,depth=True)
            for k,v in [(34892,34894),(34893,515),(10240,9729),(10241,9729)]:
                self.TexParameteri(GL_TEXTURE,k,v)
            self.tex['shadowcolor0']=self.newtex(res,res)
            self.white=self.newtex(1,1,bytes((255,255,255,255)))

    def capture_model(self):
        # Submit a synthetic, asymmetrical color fixture as entity geometry.
        # No skin or test figure is packaged in the shader.
        self.FramebufferTexture2D(36160,36064,GL_TEXTURE,self.tex['shadowcolor0'],0)
        self.DrawBuffers(1,(U*1)(36064))
        assert self.status(36160)==36053
        self.ClearColor(0.,0.,0.,0.)
        if not self.grid:self.Clear(16384)
        if not self.avatar:return
        self.use('shadow_entities')
        self.BindTexture(GL_TEXTURE,self.white)
        def rect(x,y,w,h,z,c):
            self.Color4f(*c,1.)
            self.Begin(7)
            for u,v in [(0,0),(0,1),(1,1),(1,0)]:
                self.TexCoord2f(u,v)
                self.Vertex3f(x+u*w,y+v*h,z)
            self.End()
        rect(-.25,-.34,.5,.50,-.23,(.87,.68,.46))
        rect(-.27,.01,.54,.16,-.26,(.15,.23,.37))
        for x in (-.17,.085):rect(x,-.13,.08,.055,-.25,(.03,.08,.15))
        rect(-.25,-.98,.5,.64,-.14,(.08,.72,.81))
        rect(-.48,-.9,.23,.56,-.11,(.78,.29,.16))
        rect(.25,-.49,.54,.20,-.15,(.14,.54,.87))
        for x in (-.24,.015):rect(x,-1.62,.22,.64,-.10,(.21,.26,.45))
        self.validate('player capture')

    def frame(self):
        if self.shadows:self.draw(self.occluders,'shadow',False)
        if self.capture:self.capture_model()
        if self.grid:
            for program in ('prepare','prepare1','prepare2','prepare3'):
                self.screen(program,'grid_alt')
                self.tex['colortex8'],self.tex['grid_alt']=self.tex['grid_alt'],self.tex['colortex8']
        self.bindfb('colortex0',aux=True,depth=True)
        self.clear()
        self.screen('gbuffers_skybasic','colortex0')
        self.draw(self.solid,'gbuffers_terrain',True)
        self.ActiveTexture(33984)
        self.BindTexture(GL_TEXTURE,self.tex['depthtex1'])
        self.CopyTexSubImage2D(GL_TEXTURE,0,0,0,0,0,self.w,self.h)
        self.validate('copy')
        if self.mode=='quality':self.screen('deferred','colortex7' if 'RENDERTARGETS: 7' in self.files['shaders/program/quarter.glsl'] else 'colortex2',4)
        if self.mode=='quality' and self.dim=='world0' and 'shaders/world0/deferred1.fsh' in self.files:
            self.screen('deferred1','colortex5',2)
            self.screen('deferred2','resolved')
            self.tex['colortex0'],self.tex['resolved']=self.tex['resolved'],self.tex['colortex0']
        if self.dim in ('world1','world-1') and f'shaders/{self.dim}/deferred3.fsh' in self.files:
            self.screen('deferred3','resolved')
            self.tex['colortex0'],self.tex['resolved']=self.tex['resolved'],self.tex['colortex0']
        if self.transparent:
            self.Enable(3042)
            self.BlendFuncSeparate(770,771,1,771)
            self.draw(self.transparent,'gbuffers_water',False)
        if self.markers:self.overlay()
        if self.glint:self.enchantment()
        self.screen('composite','colortex4',4)
        # Write to the other half-resolution buffer while sampling the previous one.
        if 'colortex4MipmapEnabled = true' in self.files['shaders/program/spill.glsl']:
            self.bindfb('history',2)
            self.ActiveTexture(33984)
            self.BindTexture(GL_TEXTURE,self.tex['colortex4'])
            self.fn('glGenerateMipmap',None,U)(GL_TEXTURE)
            self.TexParameteri(GL_TEXTURE,10241,9987)
        self.screen('composite1','history',2)
        self.tex['colortex3'],self.tex['history']=self.tex['history'],self.tex['colortex3']
        if self.mode in ('quality','lens') and 'shaders/'+self.dim+'/composite2.fsh' in self.files:
            self.screen('composite2','colortex2',4)
        self.screen('final','output')
        pixels=np.empty((self.h,self.w,4),np.float32)
        self.ReadPixels(0,0,self.w,self.h,6408,5126,pixels.ctypes.data_as(P))
        self.validate('read')
        assert np.isfinite(pixels).all()
        return np.uint8(np.clip(pixels*255.+.5,0.,255.))

    def enchantment(self):
        # Identical texture. Alpha simulates Iris 26.2 glint strengths.
        self.bindfb('colortex0',depth=True)
        self.Enable(2929)
        self.Enable(3042)
        dest='blend.gbuffers_armor_glint=ONE_MINUS_DST_COLOR' in self.props
        self.BlendFuncSeparate(775 if dest else 1,1,0,1)
        self.matrices(np.eye(4),np.eye(4))
        self.use('gbuffers_armor_glint')
        # The game's glint overlay is read-only with respect to scene depth.
        # If this writes depth it changes the wall bloom even at zero alpha.
        self.DepthMask(0)
        im=Image.open(io.BytesIO(self.main.read('assets/minecraft/textures/misc/enchanted_glint_item.png'))).convert('RGBA')
        self.newtex(im.width,im.height,im.tobytes())
        for x,a in [(-.6,0.),(0.,.75),(.6,1.)]:
            self.Color4f(1.,1.,1.,a)
            self.Begin(7)
            for u,v in [(0,0),(1,0),(1,1),(0,1)]:
                self.TexCoord2f(.125+u*.27,v*.54)
                self.Vertex3f(x+(u-.5)*.52,(v-.5)*1.28,.1)
            self.End()
        self.DepthMask(1)
        self.validate('glint')

    def overlay(self):
        # Probe visible geometry in clip space. These are simulated mod
        # submissions, not an emulation of the client's draw scheduling.
        self.bindfb('colortex0',depth=True)
        self.Enable(2929)
        self.Enable(3042)
        self.BlendFuncSeparate(770,771,1,771)
        self.matrices(np.eye(4),np.eye(4))
        self.use('gbuffers_basic')
        for x,c in [(-.52,(1.,.18,.15)),(0,(.12,1.,.22)),(.52,(1.,.18,.15))]:
            self.Color4f(*c,.28)
            self.Begin(7)
            for u,v in [(-1,-1),(1,-1),(1,1),(-1,1)]:self.Vertex3f(x+u*.14,v*.24,.1)
            self.End()
        self.Color4f(.15,.74,1.,.08)
        self.Begin(6)
        self.Vertex3f(0,-.57,.08)
        for a in np.linspace(0,math.tau,49):self.Vertex3f(.34*math.cos(a),-.57+.15*math.sin(a),.08)
        self.End()
        self.use('gbuffers_line')
        self.Color4f(1.,.84,.12,.52)
        self.Begin(3)
        for x,y in [(-.8,-.64),(-.51,-.41),(0,-.58),(.71,-.32)]:self.Vertex3f(x,y,.04)
        self.End()
        self.validate('overlay')

    def box(self,tex,x,y,z,w=1,h=1,d=1,sky=1.,block=0.,ident=0,color=(1.,1.,1.),trans=False):
        x,y,z=arr([x,y,z])-self.eye
        for a,b,c,n,t in (
            ((x,y,z+d),(w,0,0),(0,h,0),(0,0,1),(1,0,0)),
            ((x+w,y,z),(-w,0,0),(0,h,0),(0,0,-1),(-1,0,0)),
            ((x+w,y,z+d),(0,0,-d),(0,h,0),(1,0,0),(0,0,-1)),
            ((x,y,z),(0,0,d),(0,h,0),(-1,0,0),(0,0,1)),
            ((x,y+h,z+d),(w,0,0),(0,0,-d),(0,1,0),(1,0,0)),
            ((x,y,z),(w,0,0),(0,0,d),(0,-1,0),(1,0,0))):
            visible=np.dot(a,n)<0
            casts=self.shadows and (not trans or self.grid) and np.dot(n,self.lightView[2,:3])>0
            if not visible and not casts:continue
            if not all((any(b),any(c))):continue
            corners=(arr(a),arr(a)+b,arr(a)+b+c,arr(a)+c)
            face=(tex,corners,n,t,(block,sky),ident,color)
            if visible:(self.transparent if trans else self.solid).append(face)
            if casts:
                center=np.floor(arr([x+w*.5,y+h*.5,z+d*.5])+self.eye)+.5-self.eye
                self.occluders.append(face+(center,))

def mine(g,case):
    row=['coal','iron','copper','gold','redstone','lapis','diamond','emerald']
    light=.98 if case=='ores' else 0.
    for x in range(-5,5):
        for y in range(5):
            tex='stone' if y>1 else 'deepslate'
            if -4<=x<4 and y in (1,2):
                tex=('deepslate_' if y==1 else '')+row[x+4]+'_ore'
            if y==3 and x in (-2,-1,0,1):tex=['nether_gold_ore','nether_quartz_ore','ancient_debris_side','ancient_debris_top'][x+2]
            g.box(tex,x,y,-1,sky=light,ident=1033 if tex.endswith('_ore') else 0)
    for z in range(8):
        for x in range(-5,5):
            g.box('cobbled_deepslate',x,-1,z,sky=light)
            if not light:g.box('stone',x,5,z,sky=0)
        for y in range(5):
            for x in (-6,5):g.box('deepslate_bricks',x,y,z,sky=light)
    for x in (-4,3):
        for y in range(5):g.box('spruce_log',x,y,2,sky=light)
    for x in range(-3,3):
        g.box('spruce_planks',x,4,2,sky=light)
    for i in range(3):g.box('deepslate_tiles',1+i,0,1.1+i*.66,1,.5+i*.5,1,sky=light)
    for i in range(2):g.box('stone_bricks',-3+i,0,1,.95,.5,.95,sky=light)

def bank(g,case):
    snowy=case=='snow'
    for z in range(-14,7):
        for x in range(-10,10):
            coast=x<-5 or x>4 or z<-7
            base=0 if coast else (-1 if z>=1 or x<-3 else (-2 if z>=-2 else -4))
            if coast:
                tex='snow' if snowy else 'moss_block'
                g.box(tex,x,-4,z,1,4.19,1,color=(1.,1.,1.))
            else:
                g.box('sand' if (x-z)%4 else 'gravel',x,-5,z,1,5+base,1)
                if case!='dry':
                    g.box('water_still',x,0,z,1,0,1,ident=1001,color=(.247,.463,.894) if case!='warm' else (.262,.835,.933),trans=True)
    for z in range(-4,6):
        for x in (-4,-3):
            g.box('stone_bricks',x,-4,z,1,4.24 if z<0 else 3.72-.28*z,1)
    for i in range(6):
        g.box('cut_copper',-2,-1.75,2-i,.6,.6,1)
    for x in range(-4,4):
        for y in range(4):
            if x in [-4,3]:tex='spruce_log'
            elif y==0:tex='stone_bricks'
            elif x in (-2,1) and y==2:tex='glowstone'
            else:tex='spruce_planks'
            g.box(tex,x,y+.19,-9,ident=1031 if tex=='glowstone' else 0,block=.68 if y==2 else .13)
    for x in range(-5,5):
        for z in range(-10,-7):g.box('snow' if snowy else 'deepslate_tiles',x,4.19,-10+(z+10),1,.48,1)
    for i in range(8):
        x=(-1 if i%2 else 1)*(6+(i%3))
        z=3-i*2
        g.box('spruce_log',x,0,z,1,4,1)
        for j in range(3):
            g.box('snow' if snowy else 'spruce_leaves',x-1+j*.38,3+j,z-1+j*.38,3-j*.76,1,3-j*.76,color=(1.,1.,1.) if snowy else (.51,.74,.52))

def workshop(g,case):
    for x in range(-7,7):
        for z in range(-4,9):
            g.box('stone_bricks',x,-1,z,sky=.28,block=max(.1,1.-min(abs(x-2),abs(x+3))*.13-max(0,z-1)*.12))
        for y in range(6):
            g.box('deepslate_bricks',x,y,-4,sky=.16,block=.48)
    for x in range(-6,6):
        for j in range(3):g.box('furnace_front' if j==1 else 'chiseled_copper',x,j,-3,sky=.23,block=.66)
        g.box('cut_copper',x,2.38,-2,.99,.46,.46,sky=.18,block=.56)
    for x in (-3,2):
        for j in range(4):
            g.box('polished_andesite',x,j,0,sky=.15,block=.91)
        if case not in ('no_lamps','empty'):
            g.box('soul_lantern' if x==2 else 'lantern',x+.125,1.7,1,.75,.89,.15,sky=.15,block=1.,ident=1015 if x==2 else 1013)
    for x in range(-5,5):
        g.box('piston_side',x,0,2,sky=.25,block=.7)
        g.box('iron_block',x+.16,1,2,.34,.31,.32,sky=.24,block=.65)
    if case=='glass':
        for x in range(-2,2):
            for y in range(3):g.box('light_blue_stained_glass',x,y,1.6,1,1,.09,sky=.33,block=.6,trans=True)

def other(g,case):
    end=case=='end'
    for z in range(-12,9):
        g.box('end_stone' if end else 'polished_blackstone_bricks',-.5,0,z,sky=0,block=0 if end else .41)
        if not end:
            for x in range(-7,7):
                g.box('lava_still',x,-1.2,z,sky=0,block=1.,ident=1022)
            for x in [-5,4]:
                for y in range(6):g.box('netherrack',x,y-1,z,sky=0,block=.69-.075*y)
                if z%4==0:g.box('basalt_side',x*.7,-1,z,1,7,1,sky=0,block=.5)
    for x in range(-5,5):
        for y in range(4):g.box('end_stone' if end else 'nether_bricks',x,-3+y,-11,sky=0,block=.19)
    for j in range(2):
        for y in range(6):
            g.box('purpur_block' if end else 'nether_bricks',j*4-2.5,1+y,-11,sky=0,block=.33)
    for x in range(-2,3):g.box('purpur_block' if end else 'nether_bricks',x-.5,5,-11,sky=0,block=.33)

def courtyard(g):
    for x in range(-11,11):
        for z in range(-10,9):
            light=max(0.,.95-.085*(abs(x+2)+abs(z-2)))
            g.box('smooth_stone' if abs(x)<3 else 'stone_bricks',x,-1,z,block=light)
    for x in (-4,3):
        for y in range(4):g.box('spruce_log',x,y,-3)
    for x in range(-5,5):
        for z in range(-4,-1):g.box('deepslate_tiles',x,4,z,1,.45,1)
    g.box('stone_bricks',-2,0,2,block=.89)
    g.box('lantern',-1.9,1,2.1,.8,.9,.8,block=1.,ident=1013)
    for y in range(3):g.box('spruce_log',4,y,2)
    for j in range(3):
        g.box('spruce_leaves',2.5+.5*j,3+j,.5+.5*j,4-j,1,4-j,color=(.51,.74,.52))

def vault(g,case,mode):
    # Low light, a vertical sheet and a distant source behind or beside it.
    corridor=case in ('vault','vault_dark')
    eye=(0,2.05,5.8) if corridor else (.72,2.35,5.25)
    g.setup('world0',eye,(0,1.96,0),mode,sun=(.38,-.82,.43),sky=0)
    distance={'well_near':5,'well_far':21}.get(case,12)
    back=-distance
    sources=[]
    if corridor:
        if case=='vault':
            sources=[(side*2.92,2.7,z) for z in (1.,-5.) for side in (-1,1)]
    elif case!='well_dark':
        # Align the source with the column, including the 21-block case.
        sources=[(2.7 if case=='well_side' else -.72*(distance-.35)/5.25,1.8,back+.35)]
    def lamp(x,y,z):
        d=min((abs(a-x)+abs(b-y)+abs(c-z) for a,b,c in sources),default=30.)
        return max(0.,1.-d/14.)
    for z in range(back,7):
        for x in range(-5,5):
            g.box('stone_bricks',x,-1,z,block=lamp(x+.5,0.,z+.5),sky=0.)
            g.box('deepslate_tiles',x,6,z,block=lamp(x+.5,6.,z+.5),sky=0.)
        for x in (-5,4):
            for y in range(6):
                g.box('stone_bricks',x,y,z,block=lamp(x+.5,y+.5,z+.5),sky=0.)
        if corridor and z in (1,-5,-10):
            for x in (-4,3):
                for y in range(6):
                    g.box('smooth_stone',x,y,z,block=lamp(x+.5,y+.5,z+.5),sky=0.)
                g.box('stone_bricks',x-.14,0,z-.14,1.28,.47,1.28,sky=0.,block=lamp(x+.5,0,z))
                g.box('stone_bricks',x-.2,5,z-.2,1.4,1,1.4,sky=0.,block=lamp(x+.5,5,z))
    for x in range(-4,4):
        for y in range(6):
            g.box('stone_bricks',x,y,back-1,sky=0.,block=lamp(x+.5,y+.5,back))
        for i in range(3):
            g.box('polished_andesite',x,0,back+2-i,1,.33*(i+1),1,sky=0.,block=lamp(x+.5,1.,back+2-i))
    for x,y,z in sources:
        if corridor:
            g.box('polished_andesite',x-.4,y-.86,z-.06,.8,.36,.94,sky=0.,block=.88)
            g.box('fire_0',x-.42,y-.50,z+.49,.84,.98,0,sky=0.,block=1.,ident=1011)
            g.box('fire_0',x,y-.5,z+.15,0,.98,.68,sky=0.,block=1.,ident=1011)
        else:
            cold=case=='well_cold'
            g.box('sea_lantern' if cold else 'glowstone',x-.45,y-.45,z-.25,.9,.9,.5,sky=0.,block=1.,ident=1030 if cold else 1031)
    if not corridor and case!='well_dry':
        for y in reversed(range(6)):
            ident=-1 if y<2 and case=='well_mixed' else 1001
            g.box('water_flow',-.5,y,-.5,1,1,1,sky=0.,block=lamp(0,y+.5,0),ident=ident,color=(.247,.463,.894),trans=True)
        for x in range(-1,2):
            g.box('water_still',x-.5,.11,.5,1,0,1,sky=0.,ident=1001,color=(.247,.463,.894),trans=True)

def gems(g,case,mode):
    eye=(1.44,1.28,1.65) if 'angle' in case else ((-.55,1.41,1.32) if 'front' in case else (0.,1.28,1.91))
    day='day' in case
    held='dark' not in case and not day
    aim=(-.50,1.45,0.) if 'front' in case else (0.,1.28,0.)
    g.setup('world0',eye,aim,mode,hand=4001 if held else 0,light=14 if held else 0,
            sky=int(day),pbr='plain' not in case,sun=(-.41,.56,.68))
    g.avatar='avatar' in case
    for x in range(-4,4):
        for y in range(4):
            tex='stone'
            if y==1 and -2<=x<=1:tex=('iron_ore','emerald_ore','diamond_ore','gold_ore')[x+2]
            if y==0 and -2<=x<=1:tex='deepslate_'+('iron_ore','emerald_ore','diamond_ore','gold_ore')[x+2]
            if 'mirror' in case and -2<=x<2 and y<=2:tex='polished_fixture'
            g.box(tex,x,y,-1,sky=int(day),block=.07 if held else 0.,ident=1033 if tex.endswith('_ore') else 0)
        for z in range(4):g.box('stone_bricks',x,-1,z,sky=int(day))
    for z in range(4):
        for y in range(4):
            lamp=y==1 and z==1
            g.box('sea_lantern' if lamp else 'stone_bricks',-3,y,z,sky=int(day),block=int(lamp),ident=1030 if lamp else 0)

def canal(g,mode,phase=0.,high=False):
    eye=(.7*math.sin(phase),4.2 if high else .84,5.5+.55*math.cos(phase))
    aim=(1.6*math.sin(phase*1.7),0. if high else .20,eye[2]-5.6)
    g.setup('world0',eye,aim,mode,sun=(.3,-.9,-.2),sky=.25)
    g.floats['frameTimeCounter']+=phase*.16
    for z in range(-8,7):
        for x in range(-3,3):
            lamp=z==2 and x in (-2,1)
            g.box('sea_lantern' if lamp else 'gravel',x,-2,z,sky=.3,block=1. if lamp else .22,ident=1030 if lamp else 0)
            g.box('water_still',x,0,z,1,0,1,sky=.36,block=.34,ident=1001,color=(.247,.463,.894),trans=True)
        for x in (-4,3):
            for y in (-1,0):
                g.box('cobblestone' if z%4==1 else 'stone',x,y,z,block=.45,sky=.5)
    for x in range(-3,3):
        for y in (-1,0,1):g.box('stone_bricks',x,y,-8,block=.18,sky=.12)
        for z in (-2,-1,0):g.box('spruce_planks',x,1,z,1,.6,1,block=.7)
        g.box('oak_planks',x,2,.32,1,.16,.18,block=.77)
    for x in (-2.5,0.,2.5):
        g.box('oak_log',x-.16,1.6,.2,.32,1.,.32,block=.86)
        g.box('glowstone',x-.18,2.6,.2,.36,.44,.36,block=1.,ident=1031)

def lamps(g,case,mode):
    g.setup('world0',(0.,2.,5.),(0.,2.,0.),mode,sun=(.3,-.9,-.2),sky=0)
    for x in range(-7,7):
        for y in range(6):
            light=0. if case=='unlit' else max(0.,.93-.085*(abs(y-2)+abs(abs(x+.5)-2.5)))
            g.box('stone_bricks',x,y,-2,sky=0,block=light)
        for z in range(-1,6):
            g.box('oak_planks',x,-1,z,sky=0,block=0 if case=='unlit' else max(0.,.83-.094*(z+1+abs(abs(x+.5)-2.5))))
    for x,dye in ((-3,'pink'),(2,'cyan')):
        if case!='unlit':
            g.box('sea_lantern',x,2,-1,sky=0,block=1.,ident=1030)
        if case!='openlamps':
            g.box(dye+'_stained_glass' if case!='clear' else 'glass',x,2,0,1,1,.125,sky=0,block=0 if case=='unlit' else .94,ident=0 if case=='clear' else 1034,trans=True)

def backlit(g,case,mode,eye=(0.,1.7,1.35)):
    # Lamps and panes are behind the camera. The floor and the wall ahead
    # keep identical lightmap values for the dye-swap and bare-source controls.
    g.setup('world0',eye,(0.,.65,4.),mode,sun=(.25,-.85,-.25),sky=0.)
    for x in range(-7,7):
        for z in range(1,6):
            power=max(.1,1.-(.6+abs(abs(x+.5)-1.5)+z+1.)/15.)
            g.box('smooth_stone',x,-1,z,sky=0.,block=power)
        for y in range(5):
            power=max(.1,1.-(5.+abs(abs(x+.5)-1.5)+abs(y-1))/15.)
            g.box('stone_bricks',x,y,5,sky=0.,block=power)
    for x,dye in zip((-2,1),('cyan','pink') if case!='back_swap' else ('pink','cyan')):
        if case!='back_empty':g.box('sea_lantern',x,1,-1,sky=0.,block=1.,ident=1030)
        if case!='back_bare':g.box(dye+'_stained_glass',x,1,0,sky=0.,block=.93,ident=1034,trans=True)

def run(g,case,mode):
    if case.startswith('back'):
        backlit(g,case,mode)
    elif case.startswith('bridge'):
        canal(g,mode,high=case=='bridgehigh')
    elif case in ('windows','unlit','clear','openlamps'):
        lamps(g,case,mode)
    elif case.startswith('gem'):
        gems(g,case,mode)
    elif case.startswith(('vault','well')):
        vault(g,case,mode)
    elif case in ('hall','cascade','mixed','overlay'):
        g.setup('world0',(0,2.1,6.9),(0,2.1,-1),mode,sky=0)
        for x in range(-6,6):
            for z in range(-6,8):
                g.box('stone_bricks',x,-1,z,sky=0,block=max(.08,.72-.082*(abs(abs(x+.5)-3)+abs(z-1))))
            for y in range(7):
                level=max(0.,1.-.102*(abs(abs(x+.5)-3.5)+abs(y-2)))
                g.box('stone_bricks',x,y,-6,sky=0,block=level)
        for x in (-4,3):
            g.box('stone_bricks',x,1,-5,sky=0,block=.91)
            g.box('fire_0',x,2,-4.5,1,1,0,sky=0,block=1.,ident=1011)
        if case in ('cascade','mixed'):
            for y in range(7):
                ident=-1 if case=='mixed' and y<3 else 1001
                g.box('water_flow',-.5,y,1,sky=0,block=.21,ident=ident,color=(.247,.463,.894),trans=True)
        g.markers=case=='overlay'
    elif case in ['ores','dark','torch','soul','plain']:
        ident,light={'torch':(4001,14),'soul':(4002,10)}.get(case,(0,0))
        g.setup('world0',(0,2.2,5.76),(0,1.82,0.),mode,hand=ident,light=light,sky=1 if case=='ores' else 0,pbr=case!='plain')
        mine(g,case)
    elif case in ('courtyard','evening'):
        g.setup('world0',(0,3.8,8),(0,1.1,0),mode,sun=(.63,.64,-.45) if case=='courtyard' else (.33,-.91,-.2))
        courtyard(g)
    elif case in ('works','glass','no_lamps','empty','sheen'):
        g.setup('world0',(0,2.76,6.72),(0,1.68,.3),mode,sky=.3)
        workshop(g,case)
        g.glint=case=='sheen'
    elif case in ('nether','end'):
        g.setup('world1' if case=='end' else 'world-1',(0,2.58,5),(0,2.12,-3),mode,sky=0)
        other(g,case)
    else:
        underwater=case=='under'
        g.setup('world0',(0,-.58 if underwater else 2.52,5.7),(0,-1.55 if underwater else .41,-1.6),mode,
                sun=(.33,-.91,-.2) if case=='night' else (.38,.82,.43),rain=1 if case in ['rain','snow'] else 0,
                under=int(underwater),snow=float(case=='snow'))
        bank(g,case)
    if case=='no_lamps':
        # Leave the same lightmap in place but remove the visible emitters.
        # This isolates the history and the local tint at fixed camera position.
        saved,g.solid=g.solid,[]
        workshop(g,'works')
        g.frame()
        g.solid=saved
        g.ints['frameCounter']=10
        g.floats['frameTime']=.05
    return g.frame()

if __name__=='__main__':
    args=argparse.ArgumentParser()
    args.add_argument('--game',type=Path,required=True)
    args.add_argument('--pack',type=Path,required=True)
    args.add_argument('--width',type=int,default=640)
    args.add_argument('--height',type=int,default=360)
    args.add_argument('--mode',default='default',choices=['default','balanced','quality','lens','unshadowed','diagnostic','water_test','pbr_test'])
    args.add_argument('--cases',default='ores,plain,dark,torch,soul,bank,warm,night,rain,snow,under,dry,works,glass,nether,end,no_lamps,empty')
    a=args.parse_args()
    assert 320<=a.width<=3440 and 180<=a.height<=1440 and a.width%4==a.height%4==0
    assert re.fullmatch('[a-z_,]+',a.cases)
    g=Test(a.game,a.pack,a.width,a.height)
    out=ROOT/'reports'/(a.pack.stem+'-'+a.mode+'-'+str(a.width))
    out.mkdir(exist_ok=True,parents=True)
    for case in a.cases.split(','):
        px=run(g,case,a.mode)
        png=encode_png(g.w,g.h,px.tobytes())
        dest=out/(case+'.png')
        if dest.exists() and dest.read_bytes()!=png:dest=out/(case+'-'+hashlib.sha256(png).hexdigest()[:8]+'.png')
        if not dest.exists():
            with dest.open('xb') as f:f.write(png)
        y=px[:,:,:3]@np.array([.2126,.7152,.0722])
        print(dest.name,'p01, p50, p99',np.round(np.percentile(y,[1,50,99]),1),'black%',round(100*np.mean(y<4),2),flush=True)
        time.sleep(.028)
