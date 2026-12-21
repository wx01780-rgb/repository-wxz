"""Fresh local clone. Always keep the reference v40/runs directory in the original intact."""
from pathlib import Path
import argparse,subprocess,sys,os

def main():
    ap=argparse.ArgumentParser()
    ap.add_argument('bundle',type=Path)
    ap.add_argument('new_directory',type=Path)
    ap.add_argument('--execute',action='store_true',help='Also execute the complete study')
    args=ap.parse_args()
    dst=args.new_directory.resolve()
    assert __debug__ and not dst.exists() and args.bundle.is_file()
    env=dict(os.environ,PYTHONDONTWRITEBYTECODE='1',PYTHONUTF8='1',PYTHONHASHSEED='42')
    subprocess.run(['git','clone','-q','--no-checkout','-c','core.autocrlf=false',str(args.bundle.resolve()),str(dst)],check=True)
    def git(*cmd):
        subprocess.run(['git','-c','user.name=Repeat','-c','user.email=repeat@localhost',*cmd],cwd=dst,env=env,check=True)
    git('switch','-q','-c','local-repeat','b647127')
    git('restore','--source=aircraft-compute-v4.0','--staged','--worktree','--',
        ':(glob)v40/*.py','v40/template.html','v40/render.cjs','v40/requirements.txt')
    git('commit','-qm','Prepare isolated aircraft-compute repeat')
    assert not (dst/'v40/runs').exists()
    if not args.execute:
        print('New checkout prepared. No simulation run.');return
    for name in ('verify','fit','lock','evaluate','analyze','split','report'):
        subprocess.run([sys.executable,'-u','v40/'+name+'.py'],cwd=dst,env=env,check=True)
        git('add','--','v40')
        git('commit','-qm','Repeat '+name)
if __name__=='__main__':main()
