"""Run LabPBR boundaries, hand light and shadow-floor probes on the local GL driver."""
from check import *
import math

def test():
    files=pack()
    fn=context()
    F=C.c_float
    w=20
    tex,fb=U(),U()
    fn('glGenTextures',None,I,P)(1,C.byref(tex))
    fn('glBindTexture',None,U,U)(3553,tex)
    fn('glTexImage2D',None,U,I,I,I,I,I,U,U,P)(3553,0,34836,w,1,0,6408,5126,None)
    fn('glGenFramebuffers',None,I,P)(1,C.byref(fb))
    fn('glBindFramebuffer',None,U,U)(36160,fb)
    fn('glFramebufferTexture2D',None,U,U,U,U,I)(36160,36064,3553,tex,0)
    assert fn('glCheckFramebufferStatus',U,U)(36160)==36053
    vs='#version 330 compatibility\nvoid main(){gl_Position=gl_Vertex;}'
    fs='#version 330 compatibility\n'+''.join(load(files,'shaders/lib/'+x+'.glsl') for x in ('base','light','material'))+"""
out vec4 color;
void main(){
    int i=int(gl_FragCoord.x);
    int g=i<10?229+i:255;
    vec4 s=vec4(127.,float(g),i==0?64.:65.,i==0?254.:255.)/255.;
    Material m=materialFromSpecularMap(vec3(.7),s);
    color=vec4(float(m.metalID),m.porosity,m.sss,m.emission);
    if(i==11) color=vec4(typeColor(4001),CAVE_LIGHT);
    if(i==12) color=vec4(typeColor(4002),1.);
    if(i==13) color=vec4(typeColor(4003),1.);
    if(i==14) color=vec4(heldLamp(2.),1.);
    if(i==15) color=vec4(heldLamp(30.),1.);
    if(i>=16){
        vec3 energy=glintEnergy(vec3(1.)*float(i-16)*.5);
        color=vec4(energy,.92+.08*energy.b);
    }
}
"""
    prog=gl_api(fn)(vs,fs)
    fn('glUseProgram',None,U)(prog)
    loc=fn('glGetUniformLocation',I,U,S)
    for name,x in ((b'heldItemId',4002),(b'heldBlockLightValue',10)):
        fn('glUniform1i',None,I,I)(loc(prog,name),x)
    fn('glViewport',None,I,I,I,I)(0,0,w,1)
    begin,vertex,end=fn('glBegin',None,U),fn('glVertex2f',None,F,F),fn('glEnd',None)
    begin(7)
    for x,y in ((-1,-1),(1,-1),(1,1),(-1,1)):vertex(x,y)
    end()
    v=(F*(w*4))()
    fn('glReadPixels',None,I,I,I,I,U,U,P)(0,0,w,1,6408,5126,v)
    assert fn('glGetError',U)()==0
    assert all(map(math.isfinite,v))
    p=[v[i*4:i*4+4] for i in range(w)]
    assert [q[0] for q in p[:11]]==list(range(10))+[26],p[:11]
    assert all(abs(a-b)<1e-5 for a,b in zip(p[0],[0.,1.,0.,1.]))
    assert 0.<p[1][2]<.01 and p[1][3]==0.
    assert p[11][0]>p[11][1]>p[11][2] and p[11][3]>.15
    assert p[12][0]<p[13][0]<p[13][2] and p[12][2]>p[12][1]
    assert p[14][2]>p[14][0]>0. and sum(p[15][:3])==0.
    assert p[16][2]==0. and abs(p[17][2]*4.-p[18][2])<.0001
    assert .40<p[18][2]<.43 and p[19][2]==p[18][2] and p[19][3]<.96
    print('PASS: 20 GPU probes. LabPBR, hand light, glint strength and peak bound.')
if __name__=='__main__': test()
