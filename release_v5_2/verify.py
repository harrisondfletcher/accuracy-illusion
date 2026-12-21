"""Check file integrity and rerun the reporting steps in a private temporary directory."""
import argparse,csv,hashlib,json,os,shutil,subprocess,sys,tempfile
from pathlib import Path
from zipfile import ZipFile
ROOT=Path(__file__).resolve().parent
ARCHIVES=ROOT/'scientific_archives'
if not ARCHIVES.is_dir():
    ARCHIVES=ROOT.parent/'release_v4_1'/'scientific_archives'
def check(ok,what):
    if not ok: raise ValueError(what)
def main():
    ap=argparse.ArgumentParser()
    ap.add_argument('--full',action='store_true',help='also regenerate 8,000 agents and refit Table S9')
    ap.add_argument('--workers',type=int,default=4)
    ap.add_argument('--hashes-only',action='store_true')
    args=ap.parse_args()
    lines=(ROOT/'SHA256SUMS.txt').read_text().splitlines()
    for line in lines:
        wanted,name=line.split('  ',1)
        check(hashlib.sha256(((ARCHIVES/Path(name).name) if name.startswith("scientific_archives/") else (ROOT/name)).read_bytes()).hexdigest()==wanted,name)
    print(f'{len(lines)} file hashes verified.',flush=True)
    for archive in ARCHIVES.glob('*.zip'):
        with ZipFile(archive) as z:check(z.testzip() is None,archive.name)
    if args.hashes_only:return
    import numpy as np
    with tempfile.TemporaryDirectory() as tmp:
        d=Path(tmp)/'replication'
        shutil.copytree(ROOT,d,ignore=shutil.ignore_patterns('rerun','__pycache__'))
        if not (d/'scientific_archives').exists():
            shutil.copytree(ARCHIVES,d/'scientific_archives')
        def run(*cmd):
            subprocess.run([sys.executable,'-B',*cmd],cwd=d,check=True)
        run('scripts/recover_reporting.py')
        run('source_inputs/bci/executed_code/validate_bci_output.py','--mode','final',
            'source_inputs/bci/bci_real_application_v4.json','--source-manifest','source_inputs/bci/source_inventory.json','--report','check.json')
        validation=json.loads((d/'check.json').read_text())
        check(validation['n_checks']==713 and not validation['n_failures'],'BCI')
        for source in ['source_inputs/bci/predictions','scientific_archives/bci_20260909T031855Z.zip']:
            pooled=subprocess.check_output([sys.executable,'pooled_sensitivity.py',source],cwd=d,text=True)
            check(pooled.splitlines()==(ROOT/'results/S8e_pooled.csv').read_text().splitlines(),'pooled vocabulary')
        data=np.load(ROOT/'results/S9_draws.npy')
        check(data.shape==(4,2000,5,5) and np.isfinite(data).all(),'S9 draws')
        rows=list(csv.DictReader((ROOT/'results/S9.csv').open()))
        check(len(rows)==20,'S9 row count')
        import s9_grouped as g
        old=json.loads((ROOT/'results/coupling_sweep.json').read_text())
        for l,level in enumerate(g.LEVEL):
            pts=g.evaluate((l,0))
            for j,metric in enumerate(g.NAMES):
                row=rows[5*l+j]
                check(row['measure']==metric and float(row['r'])==level,'row identity')
                m=old['levels'][str(level)]['metrics'][metric]
                check(abs(float(row['best_R2'])-m['r2_best'])<1e-8 and abs(float(row['reliability'])-m['reliability'])<1e-8,'point estimate')
                check(bool(int(row['below_10']))==m['redundant'],'original classifications')
                for k,col in enumerate(['reliability','linear_R2','spline_R2','gap','cross_R2']):
                    check(abs(float(row[col])-pts[j,k])<1e-8,col)
                for k,col in [(0,'rel'),(3,'gap'),(4,'cross')]:
                    lo,hi=np.percentile(data[l,:,j,k],[2.5,97.5])
                    check(abs(float(row[col+'_low'])-lo)<1e-10 and abs(float(row[col+'_high'])-hi)<1e-10,col)
                for label in ['05','10','15']:
                    check(int(row['below_'+label])==int(float(row['gap_high'])<int(label)/100),'cutoff')
        print('Table S8e and all 20 Table S9 rows verified.',flush=True)
        if args.full:
            run('export_agents.py')
            def agents(folder):return np.array(json.loads((folder/'results/coupling_sweep_agents.json').read_text()))
            delta=np.max(abs(agents(d)-agents(ROOT)))
            check(delta<1e-10,'agent replication')
            print('Maximum simulated-agent difference',delta,flush=True)
            # Hold source rows exactly fixed so tiny platform arithmetic differences do not break tied model choices.
            shutil.copyfile(ROOT/'results/coupling_sweep_agents.json',d/'results/coupling_sweep_agents.json')
            run('s9_grouped.py','--workers',str(args.workers))
            replay=np.load(d/'rerun/S9_draws.npy')
            check(np.allclose(replay,data,rtol=0,atol=1e-7),'S9 bootstrap reproduction')
            print('All 8,000 bootstrap draws reproduced. Maximum difference',np.max(abs(replay-data)))
    print('PASS')
if __name__=='__main__':main()
