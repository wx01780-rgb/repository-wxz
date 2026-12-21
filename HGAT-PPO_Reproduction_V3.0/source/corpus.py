"""Rebuild the frozen adjacency bank from daggen 0.0.5 [49] on Windows."""
import hashlib
import json
from pathlib import Path
import subprocess
import sys
import tarfile
import numpy as np

ROOT = Path(__file__).resolve().parents[1]
CFG = json.loads((ROOT/'configs/paper.json').read_text())
SHA = 'd689fe1a4b8d9ad401fb2888ec171ed356dcea77414b541ceffb11b366ef9b23'

# The original CLI seeds from PID and wall time. Substitute only its driver.
MAIN = r"""
int main(void) {
  FILE *out=fopen("graphs.bin","wb");
  if(!out) return 1;
  int total;
  srand(42);
  config.n=16;config.ccr=0;config.jump=1;
  config.mindata=2048;config.maxdata=11264;
  config.minalpha=0;config.maxalpha=0.2;
  while(scanf("%d %lf %lf %lf",&total,&config.fat,&config.regular,&config.density)==4) {
    while(total-->0) {
      DAG g=generateDAG();
      unsigned char bits[16][16]={0};
      int tag=0;
      for(int l=0;l<g->nb_levels;l++)
        for(int j=0;j<g->nb_tasks_per_level[l];j++) g->levels[l][j]->tag=tag++;
      if(tag!=16) return 2;
      for(int l=0;l<g->nb_levels;l++) for(int j=0;j<g->nb_tasks_per_level[l];j++) {
        Task p=g->levels[l][j];
        for(int k=0;k<p->nb_children;k++) bits[p->tag][p->children[k]->tag]=1;
      }
      fwrite(bits,1,256,out);
      freeDAG(g);
    }
  }
  return fclose(out);
}
"""


def build(archive,compiler,work):
    archive,compiler,work=map(lambda a:Path(a).resolve(),(archive,compiler,work))
    assert hashlib.sha256(archive.read_bytes()).hexdigest()==SHA
    work.mkdir(exist_ok=True,parents=True)
    with tarfile.open(archive) as z:
        def read(name):
            return z.extractfile(next(f for f in z.getmembers() if f.name.endswith('/'+name))).read().decode()
        (work/'daggen_commons.h').write_text(read('daggen_commons.h'))
        gen=read('daggen.c')
        util=read('daggen_commons.c')
        src=(gen[:gen.index('int main(')] + gen[gen.index('static DAG generateDAG(void)\n{'):]
             +util[util.index('int getIntRandomNumberAround(int x, double perc) {'):]+MAIN)
        (work/'driver.c').write_text(src)
    subprocess.run([compiler,'cc','-O2','driver.c','-o','generate.exe'],cwd=work,check=True)
    options=''.join(f"{n} {f} {r} {d}\n" for n,(f,r,d) in zip([40800,600,600,600],CFG['topologies']))
    subprocess.run([work/'generate.exe'],input=options,text=True,cwd=work,check=True)
    graphs=np.fromfile(work/'graphs.bin',np.uint8).reshape(42600,16,16)
    assert np.all(graphs==np.triu(graphs,1)) and np.isin(graphs,[0,1]).all()
    target=ROOT/'configs/daggen.bits'
    target.write_bytes(np.packbits(graphs).tobytes())
    print(graphs.shape,hashlib.sha256(target.read_bytes()).hexdigest())


if __name__=='__main__':
    build(*sys.argv[1:])
