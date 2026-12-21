"""Export one test schedule and check its hash against the recorded trial."""
import argparse
import csv
import hashlib
import json
from dataclasses import asdict
from environment import ROOT
from environment.dag_generator import instance,scenario
from environment.scheduler_env import WAIT
from .runner import load_model,RAW,setup,TEST,SCENARIOS,HP


def export(method,seed,case,number):
    setup(seed)
    net,state = load_model(method,seed)
    s = instance(number,scenario(case))
    directory = ROOT/'results/traces'/f'{method}_{seed}_{case}_{number}'
    directory.mkdir(exist_ok=True,parents=True)
    payload = dict(cores=[asdict(c) for c in s.cores],jobs=[asdict(j) for j in s._jobs.values()],
                   selected_episode=state['episode'],scenario=case,instance=number)
    (directory/'instance.json').write_text(json.dumps(payload,ensure_ascii=False,indent=2),encoding='utf8')
    decisions = []
    with (directory/'events.csv').open('w',newline='',encoding='utf-8-sig') as f:
        writer = csv.writer(f)
        writer.writerow(['step','t','next_t','action','forced','reward','energy_delta','active_before','busy_before'])
        while not s.done:
            prev,energy,busy,active = s.now,s.energy,len(s._busy),len(s.active)
            forced = s.actions()==[WAIT]
            if forced:
                act = WAIT
            else:
                act = net.choose(s.observe(),False)[0]
                decisions.append(act)
            r = s.step(act)
            writer.writerow([s.steps,prev,s.now,act,forced,r,s.energy-energy,active,busy])
    with (directory/'schedule.csv').open('w',newline='',encoding='utf-8-sig') as f:
        writer = csv.writer(f)
        writer.writerow(['job','kind','task','stage','release','deadline','tier','device','core','reserved',
                         'start','finish','cpu_energy','tx_energy','data_sources_durations_energies'])
        for i,a in s.alloc.items():
            t,c = s.tasks[i],s.cores[a.core]
            j = s._jobs[t.job_id]
            writer.writerow([j.id,j.kind,i,t.stage,j.release,j.deadline,c.tier,c.device,c.id,a.assigned,
                             a.start,a.finish,a.cpu_energy,a.tx_energy,json.dumps(a.transfers)])
    expected = [json.loads(line) for line in (RAW/f'test_{method}_{seed}_{case}.jsonl').read_text().splitlines()]
    ref = next(r for r in expected if r['instance']==number)
    assert ref['trace']==hashlib.sha256(repr(decisions).encode()).hexdigest()[:16]
    assert ref['jobs']==s.results() and ref['steps']==s.steps
    print(directory.name,'verified',s.steps,len(decisions),ref['trace'])


if __name__=='__main__':
    ap = argparse.ArgumentParser()
    ap.add_argument('--method',default='B0')
    ap.add_argument('--seed',type=int,choices=HP['seeds'],default=11)
    ap.add_argument('--case',choices=SCENARIOS,default='E1')
    ap.add_argument('--instance',type=int,choices=TEST,default=TEST[0])
    a = ap.parse_args()
    export(a.method,a.seed,a.case,a.instance)
