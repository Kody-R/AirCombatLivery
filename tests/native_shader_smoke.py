"""Optional Linux Mesa EGL / OpenGL ES shader smoke test. Run from source root:
python tests/native_shader_smoke.py app/src/main/assets/web/viewer.js
Requires libEGL and a working software or hardware ES3 context; no Android claim.
"""
import ctypes as c,os,re,sys
os.environ['EGL_PLATFORM']='surfaceless';os.environ['LIBGL_ALWAYS_SOFTWARE']='1'
e=c.CDLL('libEGL.so.1'); P=c.c_void_p; I=c.c_int; U=c.c_uint
def call(n,r,*a):
 f=getattr(e,n);f.restype=r;f.argtypes=a;return f
get=call('eglGetDisplay',P,P);d=get(None);major=I();minor=I();print('init',call('eglInitialize',U,P,c.POINTER(I),c.POINTER(I))(d,c.byref(major),c.byref(minor)),major.value,minor.value)
assert call('eglBindAPI',U,U)(0x30A0)
attrs=(I*9)(0x3033,1,0x3040,0x40,0x3024,8,0x3025,16,0x3038);config=P();n=I();assert call('eglChooseConfig',U,P,c.POINTER(I),c.POINTER(P),I,c.POINTER(I))(d,attrs,c.byref(config),1,c.byref(n)) and n.value
ctx=call('eglCreateContext',P,P,P,P,c.POINTER(I))(d,config,None,(I*3)(0x3098,3,0x3038));surf=call('eglCreatePbufferSurface',P,P,P,c.POINTER(I))(d,config,(I*5)(0x3057,16,0x3056,16,0x3038));assert ctx and surf
assert call('eglMakeCurrent',U,P,P,P,P)(d,surf,surf,ctx)
proc=call('eglGetProcAddress',P,c.c_char_p)
def gl(n,r,*a):return c.CFUNCTYPE(r,*a)(proc(n.encode()))
print(gl('glGetString',c.c_char_p,U)(0x1F02))
s=open(sys.argv[1]).read(); src={k:re.search(r'const '+k+r'=`(.*?)`;',s,re.S)[1] for k in ('vs','fs','postVS','postFS')};create=gl('glCreateShader',U,U);ss=gl('glShaderSource',None,U,I,c.POINTER(c.c_char_p),c.POINTER(I));compile=gl('glCompileShader',None,U);geti=gl('glGetShaderiv',None,U,U,c.POINTER(I));log=gl('glGetShaderInfoLog',None,U,I,c.POINTER(I),c.c_char_p)
for vs,fs in [('vs','fs'),('postVS','postFS')]:
 pr=gl('glCreateProgram',U)()
 for name,kind in [(vs,0x8B31),(fs,0x8B30)]:
  sh=create(kind);v=c.c_char_p(src[name].encode());ss(sh,1,c.byref(v),None);compile(sh);status=I();geti(sh,0x8B81,c.byref(status));buf=c.create_string_buffer(8192);log(sh,8192,None,buf);print(name,status.value,buf.value.decode());assert status.value;gl('glAttachShader',None,U,U)(pr,sh)
 gl('glLinkProgram',None,U)(pr);status=I();gl('glGetProgramiv',None,U,U,c.POINTER(I))(pr,0x8B82,c.byref(status));print('link',status.value);assert status.value
# Execute composite shader on known HDR values. This validates actual ES output,
# but not WebGL's JS API / driver-specific framebuffer path.
import math
G=lambda n,r,*a:gl(n,r,*a)
G('glUseProgram',None,U)(pr)
vao=U();G('glGenVertexArrays',None,I,c.POINTER(U))(1,c.byref(vao));G('glBindVertexArray',None,U)(vao)
loc=G('glGetUniformLocation',I,U,c.c_char_p)
ui=G('glUniform1i',None,I,I);uf=G('glUniform1f',None,I,c.c_float)
textures=(U*2)();G('glGenTextures',None,I,c.POINTER(U))(2,textures)
for i,rgba in enumerate([(2.,.1,.02,1.),(.4,.1,0.,1.)]):
    G('glActiveTexture',None,U)(0x84C0+i);G('glBindTexture',None,U,U)(0x0DE1,textures[i]);px=(c.c_float*4)(*rgba);G('glTexImage2D',None,U,I,I,I,I,I,U,U,P)(0x0DE1,0,0x881A,1,1,0,0x1908,0x1406,px)
    for k in (0x2800,0x2801):G('glTexParameteri',None,U,U,I)(0x0DE1,k,0x2600)
    ui(loc(pr,(b'source',b'glow')[i]),i)
ui(loc(pr,b'pass'),2);uf(loc(pr,b'exposure'),1.);uf(loc(pr,b'threshold'),1.);G('glViewport',None,I,I,I,I)(0,0,16,16)
def read(strength):
    uf(loc(pr,b'strength'),strength);G('glDrawArrays',None,U,I,I)(4,0,3);p=(c.c_ubyte*4)();G('glReadPixels',None,I,I,I,I,U,U,P)(8,8,1,1,0x1908,0x1401,p);assert G('glGetError',U)()==0;return list(p)
a=read(0.);b=read(1.);print('Native composite sample:',a,'->',b);assert b[0]>a[0] and b[1]>a[1] and b[3]==255
