/* CPU forward pass of V3.1 Variant("E2") for one V4.1 online state.
 * No environment transitions, rewards, actor modifications or learning logic.
 * Disconnected task graphs are evaluated on their true successor lists.
 * E2 reads exactly the first nine channels of the 17 candidate channels.
 */
#include <stdint.h>
#include <math.h>
#include <string.h>
#ifdef _WIN32
#define API __declspec(dllexport)
#else
#define API
#endif
#define NCORE 34
#define MAXN 24000
#define MX(a,b) ((a)>(b)?(a):(b))
typedef struct {float h[64], left[4],right[4],out[16];} Node;
static Node task[MAXN],core[NCORE];
static int pos[MAXN];
static float yt[34][25],glob[32],actorbase[64];
/* Input:
 base[nall,22], downstream[nall,5], times[nall,2], wire[nall,34,5]
 wire = upload, upload energy, max concurrent input time, dependency+reply energy, compute time
 */
API int pack(int n, int *ids, double t, double *tail, int *count, float *base,
             int *down, double *times, double *release, double *wire, float *resources, int r, float *buf) {
 if(n>MAXN || n<=0 || r<=0)return -1;
 float *graph=buf+n*22,*y=graph+n*6,*p=y+34*9,*ii=p+r*9,*qq=ii+r;
 int actions=0,ready=0;
 for(int k=0;k<n;k++){
  if(ids[k]<0||ids[k]>=MAXN)return -2;
  pos[ids[k]]=k;
 }
 for(int k=0;k<n;k++){
  int id=ids[k];
  float *x=buf+k*22;
  memcpy(x,base+id*22,22*sizeof(float));
  graph[k*6]=k;
  for(int j=0;j<5;j++){
   int z=down[id*5+j];
   graph[k*6+j+1]=z<0?-1:pos[z];
  }
  double a=times[id*2],f=times[id*2+1];
  int live=a>=0 && f<0;
  x[9]=live?-1:1;x[10]=f<0?-1:1;x[11]=f<0?-1:(f-t)/.2;
  x[14]=a<0?-1:a/.2;x[15]=live?(t-a)/.2:-1;
  x[21]=(t-release[id])/.2;
  if(!live)continue;
  ready++;
  for(int q=0;q<34;q++)if(count[q]<2){
   if(actions>=r)return -3;
   double *v=wire+(id*34+q)*5;
   double data=t+v[2],proc=v[4];
   ii[actions]=k;qq[actions]=q;
   float *b=p+9*actions++;
   b[0]=proc/.2;b[1]=proc*(double)resources[q*10+9];
   b[2]=v[0]/.2;b[3]=v[1];b[4]=data/.2;b[5]=v[3];
   double delta=tail[q]-t, u=delta<v[2]?delta:v[2]; b[6]=(float)(u/(.2+fabs(u)));
   b[7]=(t-a+MX(0.,t-tail[q]))/.2;b[8]=MX(0.,tail[q]-data)/.2;
  }
 }
 for(int q=0;q<34;q++){
  float *v=y+q*9;
  memcpy(v,resources+q*10,5*sizeof(float));
  v[5]=tail[q]/.2;v[6]=tail[q]<=t?(t-tail[q])/.2:-1;
  v[7]=count[q]<2?ready:0;v[8]=n;
 }
 return actions;
}
static inline void linear(int ni,int no,const float *restrict x,const float *restrict w,float *restrict y){
 for(int j=0;j<ni;j++){
  float v=x[j];
  for(int k=0;k<no;k++)y[k]+=v*w[j*no+k];
 }
}
static inline float dot(const float *x,const float *w,int n){
 float a=0;
 for(int j=0;j<n;j++)a+=x[j]*w[j];
 return a;
}
static inline float elu(float x){return x>=0?x:expf(x)-1.f;}
static const float *layer(Node *z,int n,int dim,int last,const float *X,
        const float *g,const float *w,int *avail,int nraw,const float *raw){
 int D=last?16:4, width=4*D;
 const float *A=w+dim*width,*B=A+width,*end=B+width;
 float edge[4]={0};
 if(!g){
  for(int i=0;i<nraw;i++)if(raw[i*22+9]<0){
   for(int h=0;h<4;h++)edge[h]+=dot(raw+i*22,end+h*22,22);
  }
  end+=88;
 }
 for(int i=0;i<n;i++){
  float *h=z[i].h;
  memset(h,0,width*sizeof(float));
  linear(dim,width,X?X+i*dim:z[i].out,w,h);
  for(int head=0;head<4;head++){
   z[i].left[head]=dot(h+head*D,A+head*D,D);
   z[i].right[head]=dot(h+head*D,B+head*D,D);
  }
 }
 for(int i=0;i<n;i++){
  int len=g?1:34;
  if(g){while(len<6&&g[i*6+len]>=0)len++;}
  memset(z[i].out,0,16*sizeof(float));
  for(int h=0;h<4;h++){
   float *to=z[i].out+(last?0:h*D);
   if(len==1){
    for(int k=0;k<D;k++)to[k]+=z[i].h[h*D+k];
    continue;
   }
   float sc[34],mx=-INFINITY,den=0,acc[16]={0};
   for(int k=0;k<len;k++){
    int j=g?(int)g[i*6+k]:k;
    float x=z[i].left[h]+z[j].right[h];
    if(!g && avail[i] && avail[j])x+=edge[h];
    x=x>=0?x:.2f*x;
    sc[k]=x;if(x>mx)mx=x;
   }
   for(int k=0;k<len;k++){float a=expf(sc[k]-mx);den+=a;sc[k]=a;}
   for(int k=0;k<len;k++){
    int j=g?(int)g[i*6+k]:k;
    float a=sc[k]/den;
    for(int d=0;d<D;d++)acc[d]+=a*z[j].h[h*D+d];
   }
   for(int d=0;d<D;d++)to[d]+=acc[d];
  }
  for(int k=0;k<16;k++)z[i].out[k]=elu(z[i].out[k]*(last?.25f:1.f));
 }
 return end;
}
API int forward(int n,int r,float *buf,float *w,float *ret){
 if(n<=0||n>MAXN||r<=0)return -1;
 float *g=buf+n*22,*y=g+n*6,*p=y+34*9,*ii=p+r*9,*qq=ii+r;
 const float *W=layer(task,n,22,0,buf,g,w,0,0,0);
 W=layer(task,n,16,1,0,g,W,0,0,0);
 int avail[34],ready=0;
 float avg[16]={0};memset(glob,0,sizeof(glob));
 for(int i=0;i<n;i++){
  int live=buf[22*i+9]<0;ready+=live;
  for(int k=0;k<16;k++){
   glob[k]+=task[i].out[k];
   if(live)avg[k]+=task[i].out[k];
  }
 }
 for(int k=0;k<16;k++){glob[k]/=n;avg[k]/=ready;}
 for(int q=0;q<34;q++){
  avail[q]=y[q*9+7]>0;
  memcpy(yt[q],y+9*q,9*sizeof(float));
  for(int k=0;k<16;k++)yt[q][9+k]=avail[q]?avg[k]:0;
 }
 W=layer(core,34,25,0,yt[0],0,W,avail,n,buf);
 W=layer(core,34,16,1,0,0,W,avail,n,buf);
 for(int q=0;q<34;q++)for(int k=0;k<16;k++)glob[k+16]+=core[q].out[k];
 for(int k=16;k<32;k++)glob[k]/=34;
 for(int a=0;a<r;a++){
  float v[64];
  memcpy(v,W+73*64,sizeof(v));
  linear(16,64,task[(int)ii[a]].out,W,v);
  linear(16,64,core[(int)qq[a]].out,W+16*64,v);
  linear(8,64,p+a*9,W+32*64,v);
  linear(32,64,glob,W+40*64,v);
  linear(1,64,p+a*9+8,W+72*64,v);
  float val=W[73*64+128];
  for(int i=0;i<64;i++)val+=tanhf(v[i])*W[73*64+64+i];
  ret[a]=val;
 }
 W+=73*64+129;
 float v[64];memcpy(v,W+32*64,sizeof(v));
 linear(32,64,glob,W,v);
 float val=W[32*64+128];
 for(int i=0;i<64;i++)val+=tanhf(v[i])*W[32*64+64+i];
 ret[r]=val;
 return W+32*64+129-w;
}
